"""Reusable loading animation widgets and controllers for PyQt6 Desktop GUI."""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QEvent, QObject, QRectF, QTimer, Qt
from PyQt6.QtGui import QColor, QConicalGradient, QFont, QPainter, QPen
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

BRAILLE_SPINNER_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")


class LoadingSpinnerWidget(QWidget):
    """Smooth high-DPI vector rotating arc spinner widget."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        size: int = 18,
        line_width: float = 2.4,
        color: str = "#00E5FF",
        hide_when_stopped: bool = True,
    ):
        super().__init__(parent)
        self._size = size
        self._line_width = line_width
        self._color = QColor(color)
        self._hide_when_stopped = hide_when_stopped
        self._angle = 0
        self._is_spinning = False

        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._timer = QTimer(self)
        self._timer.setInterval(33)  # ~30 FPS smooth rotation
        self._timer.timeout.connect(self._advance_frame)

        if self._hide_when_stopped:
            self.setVisible(False)

    @property
    def is_spinning(self) -> bool:
        """Return True if the spinner animation is currently active."""
        return self._is_spinning

    def set_color(self, color: str) -> None:
        """Update the primary arc color."""
        self._color = QColor(color)
        self.update()

    def start(self) -> None:
        """Start the rotating animation and make widget visible."""
        if not self._is_spinning:
            self._is_spinning = True
            self._angle = 0
            self.setVisible(True)
            self._timer.start()
            self.update()

    def stop(self) -> None:
        """Stop the rotating animation and optionally hide widget."""
        self._is_spinning = False
        self._timer.stop()
        if self._hide_when_stopped:
            self.setVisible(False)
        self.update()

    def _advance_frame(self) -> None:
        self._angle = (self._angle + 18) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._is_spinning and self._hide_when_stopped:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        margin = self._line_width + 1.0
        rect = QRectF(
            margin,
            margin,
            self.width() - 2 * margin,
            self.height() - 2 * margin,
        )

        # Subtle background track circle
        track_color = QColor(self._color)
        track_color.setAlpha(40)
        track_pen = QPen(track_color, self._line_width)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawEllipse(rect)

        # Conical gradient foreground arc for sleek comet tail effect
        gradient = QConicalGradient(rect.center(), float(-self._angle))
        head_color = QColor(self._color)
        head_color.setAlpha(255)
        mid_color = QColor(self._color)
        mid_color.setAlpha(140)
        tail_color = QColor(self._color)
        tail_color.setAlpha(0)

        gradient.setColorAt(0.0, head_color)
        gradient.setColorAt(0.45, mid_color)
        gradient.setColorAt(0.75, tail_color)
        gradient.setColorAt(1.0, tail_color)

        arc_pen = QPen()
        arc_pen.setBrush(gradient)
        arc_pen.setWidthF(self._line_width)
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arc_pen)

        # Qt drawArc angles are in 1/16th of a degree, counter-clockwise
        start_angle = int(-self._angle * 16)
        span_angle = int(250 * 16)
        painter.drawArc(rect, start_angle, span_angle)
        painter.end()


class LoadingOverlayWidget(QWidget):
    """Translucent dark overlay displaying a large centered spinner and animated message."""

    def __init__(
        self,
        parent: QWidget,
        message: str = "Loading...",
        color: str = "#00E5FF",
    ):
        super().__init__(parent)
        self._base_message = message
        self._dot_step = 0
        self._is_active = False

        self.setObjectName("loading-overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)

        spinner_row = QVBoxLayout()
        spinner_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spinner = LoadingSpinnerWidget(
            self,
            size=44,
            line_width=3.6,
            color=color,
            hide_when_stopped=False,
        )
        spinner_row.addWidget(self.spinner, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addLayout(spinner_row)

        self.lbl_message = QLabel(message, self)
        self.lbl_message.setFont(QFont("Montserrat", 12, QFont.Weight.Bold))
        self.lbl_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_message.setStyleSheet("color: #00E5FF; background: transparent;")
        layout.addWidget(self.lbl_message, alignment=Qt.AlignmentFlag.AlignCenter)

        self._dots_timer = QTimer(self)
        self._dots_timer.setInterval(350)
        self._dots_timer.timeout.connect(self._tick_dots)

        parent.installEventFilter(self)
        self.setVisible(False)

    @property
    def is_active(self) -> bool:
        """Return True when the loading overlay is displayed and animating."""
        return self._is_active

    def set_message(self, message: str) -> None:
        """Update the base loading message shown below the spinner."""
        self._base_message = message.rstrip(".")
        self._update_label_text()

    def start(self, message: Optional[str] = None) -> None:
        """Show overlay synced to parent geometry and start animations."""
        if message is not None:
            self._base_message = message.rstrip(".")
        self._is_active = True
        self._dot_step = 0
        self._sync_geometry()
        self._update_label_text()
        self.raise_()
        self.setVisible(True)
        self.spinner.start()
        self._dots_timer.start()

    def stop(self) -> None:
        """Stop animations and hide overlay."""
        self._is_active = False
        self._dots_timer.stop()
        self.spinner.stop()
        self.setVisible(False)

    def _tick_dots(self) -> None:
        self._dot_step = (self._dot_step + 1) % 4
        self._update_label_text()

    def _update_label_text(self) -> None:
        dots = "." * self._dot_step
        self.lbl_message.setText(f"{self._base_message}{dots}")

    def _sync_geometry(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        if watched is self.parentWidget() and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.Move,
            QEvent.Type.Show,
        ):
            self._sync_geometry()
        return super().eventFilter(watched, event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(14, 14, 14, 210))
        painter.end()


class ButtonSpinnerController(QObject):
    """Animates a QPushButton's label with a rotating spinner while an operation runs."""

    def __init__(
        self,
        button: QPushButton,
        interval_ms: int = 90,
        disable_while_active: bool = True,
    ):
        super().__init__(button)
        self.button = button
        self._disable_while_active = disable_while_active
        self._resting_text = button.text()
        self._loading_label = "Loading..."
        self._frame_idx = 0
        self._active = False

        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)

    @property
    def is_active(self) -> bool:
        """Return True if button loading animation is running."""
        return self._active

    def start(self, loading_label: str = "Loading...") -> None:
        """Begin animating the button text with a spinner prefix."""
        if not self._active:
            self._resting_text = self.button.text()
        self._loading_label = loading_label
        self._frame_idx = 0
        self._active = True
        if self._disable_while_active:
            self.button.setEnabled(False)
        self._apply_frame()
        self._timer.start()

    def stop(self, restore_text: Optional[str] = None, enable: bool = True) -> None:
        """Stop animation and restore button text and enabled state."""
        self._timer.stop()
        if restore_text is not None:
            self._resting_text = restore_text
        if self._active or restore_text is not None:
            self.button.setText(self._resting_text)
        self._active = False
        if self._disable_while_active and enable:
            self.button.setEnabled(True)

    def _tick(self) -> None:
        self._frame_idx = (self._frame_idx + 1) % len(BRAILLE_SPINNER_FRAMES)
        self._apply_frame()

    def _apply_frame(self) -> None:
        glyph = BRAILLE_SPINNER_FRAMES[self._frame_idx]
        self.button.setText(f"{glyph} {self._loading_label}")
