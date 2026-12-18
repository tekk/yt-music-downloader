"""Comprehensive dual progress indicator widget for YouTube Music Downloader."""

from __future__ import annotations

from typing import Optional

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Label, ProgressBar

SPINNER_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")


def format_bytes(b: int | float) -> str:
    """Format bytes into human-readable string."""
    if not b or b <= 0:
        return "0 B"
    for unit in ["B", "KB", "MB", "GB"]:
        if b < 1024.0:
            return f"{b:.1f} {unit}"
        b /= 1024.0
    return f"{b:.1f} TB"


def format_time(seconds: int | float) -> str:
    """Format seconds into MM:SS."""
    if not seconds or seconds < 0:
        return "--:--"
    m, s = divmod(int(seconds), 60)
    return f"{m:02d}:{s:02d}"


class ProgressPanel(Widget):
    """Widget containing current track and overall playlist progress bars."""

    DEFAULT_CSS = """
    ProgressPanel {
        height: auto;
        padding: 0 1;
        background: $surface;
        border: solid $primary;
    }
    #progress-inner {
        height: auto;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._is_busy: bool = False
        self._spinner_idx: int = 0
        self._status_text: str = "Ready"
        self._spinner_timer = None

    def compose(self) -> ComposeResult:
        with Vertical(id="progress-inner"):
            # Current Track Progress
            with Horizontal(classes="progress-row"):
                yield Label("Current Track:", classes="progress-label")
                yield Label("0.0% • 0 B / 0 B", id="current-stat", classes="progress-stat")

            yield ProgressBar(id="current-progress-bar", total=100, show_eta=False)

            # Overall Playlist Progress
            with Horizontal(classes="progress-row"):
                yield Label("Overall:", classes="progress-label")
                yield Label("0 / 0 tracks (0%)", id="overall-stat", classes="progress-stat")

            yield ProgressBar(id="overall-progress-bar", total=100, show_eta=False)

            # Status ticker
            yield Label("Status: Ready", id="status-ticker")

    def on_mount(self) -> None:
        self._spinner_timer = self.set_interval(0.1, self._tick_spinner, pause=True)

    @property
    def is_busy(self) -> bool:
        """Return True when the progress panel loading spinner is active."""
        return self._is_busy

    def _tick_spinner(self) -> None:
        if not self._is_busy:
            if self._spinner_timer is not None:
                self._spinner_timer.pause()
            return
        self._spinner_idx = (self._spinner_idx + 1) % len(SPINNER_FRAMES)
        self._refresh_ticker()

    def _refresh_ticker(self) -> None:
        ticker = self.query_one("#status-ticker", Label)
        if self._is_busy:
            glyph = SPINNER_FRAMES[self._spinner_idx]
            ticker.update(f"Status: {glyph} {self._status_text}")
        else:
            ticker.update(f"Status: {self._status_text}")

    def set_track_indeterminate(self, indeterminate: bool) -> None:
        """Toggle indeterminate pulsing animation on the current track progress bar."""
        bar = self.query_one("#current-progress-bar", ProgressBar)
        if indeterminate:
            if bar.total is not None:
                bar.update(total=None)
        else:
            if bar.total is None:
                bar.update(total=100, progress=0)

    def set_busy(
        self,
        busy: bool,
        status_text: str = "",
        indeterminate: bool = False,
    ) -> None:
        """Start or stop the status spinner and optional indeterminate bar animation."""
        self._is_busy = busy
        if status_text:
            self._status_text = status_text
        if self._spinner_timer is not None:
            if busy:
                self._spinner_timer.resume()
            else:
                self._spinner_timer.pause()
        self.set_track_indeterminate(busy and indeterminate)
        self._refresh_ticker()

    def update_track(
        self,
        percent: float,
        downloaded: int,
        total: int,
        speed: float,
        eta: int,
        status_text: str = "",
        indeterminate: Optional[bool] = None,
    ) -> None:
        """Update single track progress."""
        bar = self.query_one("#current-progress-bar", ProgressBar)
        clamped = min(100.0, max(0.0, percent))
        if indeterminate is True:
            self.set_track_indeterminate(True)
        else:
            if bar.total is None:
                bar.update(total=100, progress=clamped)
            else:
                bar.progress = clamped

        stat_label = self.query_one("#current-stat", Label)
        dl_str = format_bytes(downloaded)
        tot_str = format_bytes(total) if total > 0 else "--"
        speed_str = f"{format_bytes(speed)}/s" if speed > 0 else "--"
        eta_str = f"ETA {format_time(eta)}" if eta > 0 else ""

        stat_parts = [f"{percent:.1f}%", f"{dl_str} / {tot_str}"]
        if speed_str != "--":
            stat_parts.append(speed_str)
        if eta_str:
            stat_parts.append(eta_str)

        stat_label.update(" • ".join(stat_parts))

        if status_text:
            self.set_status(status_text)

    def update_overall(self, completed: int, total: int, percent: float) -> None:
        """Update overall playlist progress."""
        bar = self.query_one("#overall-progress-bar", ProgressBar)
        bar.progress = min(100.0, max(0.0, percent))

        stat_label = self.query_one("#overall-stat", Label)
        stat_label.update(f"{completed} / {total} tracks ({percent:.1f}%)")

    def set_status(self, text: str) -> None:
        """Set the status ticker text."""
        self._status_text = text
        self._refresh_ticker()

    def reset(self) -> None:
        """Reset progress bars and loading spinners to idle state."""
        self.set_busy(False)
        self.set_track_indeterminate(False)
        self.query_one("#current-progress-bar", ProgressBar).progress = 0
        self.query_one("#overall-progress-bar", ProgressBar).progress = 0
        self.query_one("#current-stat", Label).update("0.0% • 0 B / 0 B")
        self.query_one("#overall-stat", Label).update("0 / 0 tracks (0%)")
        self.set_status("Ready")
