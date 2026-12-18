"""Modern 4-tab Authentication and Cookie Manager modal dialog for PyQt6."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ...browser_auth import (
    BrowserLoginSession,
    CookieStatus,
    check_cookie_file,
    detect_system_chromium,
    extract_from_installed_browser,
    import_and_filter_cookie_file,
)
from ...config import AppConfig
from ..widgets.loading_spinner import ButtonSpinnerController, LoadingSpinnerWidget


class BrowserLoginWorker(QThread):
    """Background worker for browser login and CDP cookie detection."""

    status_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool)

    def __init__(self, cookies_path: str):
        super().__init__()
        self.cookies_path = cookies_path
        self.session: Optional[BrowserLoginSession] = None

    def run(self):
        self.session = BrowserLoginSession(
            target_cookie_path=self.cookies_path,
            on_status=lambda msg: self.status_signal.emit(msg),
        )
        if not self.session.launch_browser():
            self.finished_signal.emit(False)
            return

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            status = loop.run_until_complete(self.session.wait_for_login(timeout=300))
            self.finished_signal.emit(bool(status and status.is_authenticated))
        except Exception as e:
            self.status_signal.emit(f"Error: {e}")
            self.finished_signal.emit(False)
        finally:
            loop.close()

    def stop(self):
        if self.session:
            self.session.stop()


class CookieSyncWorker(QThread):
    """Background worker extracting cookies from an installed desktop browser."""

    success_signal = pyqtSignal(object, str)
    error_signal = pyqtSignal(str)

    def __init__(self, browser: str, cookies_path: str):
        super().__init__()
        self.browser = browser
        self.cookies_path = cookies_path

    def run(self):
        try:
            status = extract_from_installed_browser(self.browser, self.cookies_path)
            self.success_signal.emit(status, self.browser)
        except Exception as e:
            self.error_signal.emit(str(e))


class CookieImportWorker(QThread):
    """Background worker importing and filtering a Netscape cookies.txt file."""

    success_signal = pyqtSignal(object, int, str)
    error_signal = pyqtSignal(str)

    def __init__(self, source_path: str, target_path: str):
        super().__init__()
        self.source_path = source_path
        self.target_path = target_path

    def run(self):
        try:
            status, discarded = import_and_filter_cookie_file(
                self.source_path, self.target_path
            )
            self.success_signal.emit(status, discarded, self.source_path)
        except Exception as e:
            self.error_signal.emit(str(e))


class AuthDialog(QDialog):
    """Modern modal dialog managing YouTube Music authentication and cookies."""

    def __init__(self, config: AppConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("YouTube Music Authentication & Cookies")
        self.setMinimumSize(700, 520)
        self.login_worker: Optional[BrowserLoginWorker] = None
        self.sync_worker: Optional[CookieSyncWorker] = None
        self.import_worker: Optional[CookieImportWorker] = None

        self._build_ui()
        self.refresh_status()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        # Header Title
        lbl_title = QLabel("🔐 YouTube Music Authentication")
        lbl_title.setObjectName("app-title")
        lbl_title.setFont(QFont("Montserrat", 16, QFont.Weight.Bold))
        main_layout.addWidget(lbl_title)

        # Tabs
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        # Tab 1: Browser Login
        self.tabs.addTab(self._create_tab_browser_login(), "🌐 Browser Login")

        # Tab 2: 1-Click Sync
        self.tabs.addTab(self._create_tab_sync(), "⚡ 1-Click Sync")

        # Tab 3: Import File
        self.tabs.addTab(self._create_tab_import(), "📂 Import File")

        # Tab 4: Cookie Status
        self.tabs.addTab(self._create_tab_status(), "ℹ Cookie Status")

        # Bottom Buttons
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch()
        self.btn_close = QPushButton("Done / Close")
        self.btn_close.clicked.connect(self.accept)
        bottom_layout.addWidget(self.btn_close)
        main_layout.addLayout(bottom_layout)

    def _create_tab_browser_login(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        lbl_desc = QLabel(
            "Launches an isolated browser window directed to YouTube Music.\n"
            "Log in to your Google Account. Cookies will be captured automatically!"
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #CCCCCC; font-size: 13px;")
        layout.addWidget(lbl_desc)

        btn_row = QHBoxLayout()
        self.btn_start_login = QPushButton("🚀 Open Browser & Log In")
        self.btn_start_login.setObjectName("btn-inspect")
        self.btn_start_login.clicked.connect(self._start_browser_login)
        btn_row.addWidget(self.btn_start_login)

        self.btn_stop_login = QPushButton("⏹ Stop")
        self.btn_stop_login.setEnabled(False)
        self.btn_stop_login.clicked.connect(self._stop_browser_login)
        btn_row.addWidget(self.btn_stop_login)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        login_status_row = QHBoxLayout()
        login_status_row.setContentsMargins(0, 0, 0, 0)
        login_status_row.setSpacing(8)
        self.login_spinner = LoadingSpinnerWidget(widget, size=18, line_width=2.2, color="#00E5FF")
        login_status_row.addWidget(self.login_spinner)
        self.lbl_login_live = QLabel("")
        self.lbl_login_live.setFont(QFont("Roboto", 12))
        self.lbl_login_live.setStyleSheet("color: #00E5FF;")
        login_status_row.addWidget(self.lbl_login_live, stretch=1)
        layout.addLayout(login_status_row)

        self._login_btn_spinner = ButtonSpinnerController(self.btn_start_login)

        self.log_browser = QPlainTextEdit()
        self.log_browser.setObjectName("log-console")
        self.log_browser.setReadOnly(True)
        layout.addWidget(self.log_browser)

        return widget

    def _create_tab_sync(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        lbl_desc = QLabel(
            "If you are already logged into YouTube Music in your standard desktop browser,\n"
            "you can extract your cookies with one click without opening a new login window."
        )
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("color: #CCCCCC; font-size: 13px;")
        layout.addWidget(lbl_desc)

        sync_row = QHBoxLayout()
        lbl_choose = QLabel("Select Browser:")
        lbl_choose.setStyleSheet("font-weight: bold;")
        sync_row.addWidget(lbl_choose)

        self.cb_browser = QComboBox()
        self.cb_browser.addItems(["chrome", "firefox", "edge", "brave", "opera"])
        sync_row.addWidget(self.cb_browser)

        self.btn_sync = QPushButton("📥 Sync Cookies")
        self.btn_sync.setObjectName("btn-my-playlists")
        self.btn_sync.clicked.connect(self._sync_browser_cookies)
        sync_row.addWidget(self.btn_sync)
        sync_row.addStretch()
        layout.addLayout(sync_row)

        sync_feedback_row = QHBoxLayout()
        sync_feedback_row.setContentsMargins(0, 0, 0, 0)
        sync_feedback_row.setSpacing(8)
        self.sync_spinner = LoadingSpinnerWidget(widget, size=18, line_width=2.2, color="#00E5FF")
        sync_feedback_row.addWidget(self.sync_spinner)

        self.lbl_sync_feedback = QLabel("")
        self.lbl_sync_feedback.setFont(QFont("Roboto", 13))
        self.lbl_sync_feedback.setWordWrap(True)
        sync_feedback_row.addWidget(self.lbl_sync_feedback, stretch=1)
        layout.addLayout(sync_feedback_row)

        self._sync_btn_spinner = ButtonSpinnerController(self.btn_sync)
        layout.addStretch()
        return widget

    def _create_tab_import(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        lbl_desc = QLabel(
            "Load a custom Netscape-format 'cookies.txt' file exported via browser extension."
        )
        lbl_desc.setStyleSheet("color: #CCCCCC; font-size: 13px;")
        layout.addWidget(lbl_desc)

        row = QHBoxLayout()
        self.btn_browse_cookie = QPushButton("📁 Browse cookies.txt...")
        self.btn_browse_cookie.clicked.connect(self._browse_cookie_file)
        row.addWidget(self.btn_browse_cookie)
        row.addStretch()
        layout.addLayout(row)

        import_feedback_row = QHBoxLayout()
        import_feedback_row.setContentsMargins(0, 0, 0, 0)
        import_feedback_row.setSpacing(8)
        self.import_spinner = LoadingSpinnerWidget(widget, size=18, line_width=2.2, color="#00E5FF")
        import_feedback_row.addWidget(self.import_spinner)

        self.lbl_import_feedback = QLabel("")
        self.lbl_import_feedback.setFont(QFont("Roboto", 13))
        self.lbl_import_feedback.setWordWrap(True)
        import_feedback_row.addWidget(self.lbl_import_feedback, stretch=1)
        layout.addLayout(import_feedback_row)

        self._import_btn_spinner = ButtonSpinnerController(self.btn_browse_cookie)
        layout.addStretch()
        return widget

    def _create_tab_status(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.lbl_status_summary = QLabel("Checking cookie file...")
        self.lbl_status_summary.setFont(QFont("Roboto", 14, QFont.Weight.Bold))
        layout.addWidget(self.lbl_status_summary)

        self.lbl_status_details = QLabel("")
        self.lbl_status_details.setStyleSheet("color: #AAAAAA; font-family: 'JetBrains Mono';")
        layout.addWidget(self.lbl_status_details)

        btn_row = QHBoxLayout()
        self.btn_clear_cookies = QPushButton("🗑 Clear Stored Cookies")
        self.btn_clear_cookies.setObjectName("btn-cancel")
        self.btn_clear_cookies.clicked.connect(self._clear_cookies)
        btn_row.addWidget(self.btn_clear_cookies)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        layout.addStretch()
        return widget

    # Logic
    def refresh_status(self):
        status = check_cookie_file(self.config.cookies_path)
        if status.is_authenticated:
            self.lbl_status_summary.setText("🔒 Status: Authenticated (Logged In)")
            self.lbl_status_summary.setStyleSheet("color: #00E676; font-weight: bold;")
            details = (
                f"File: {self.config.cookies_path}\n"
                f"Total Cookies: {status.count}\n"
                f"Auth Tokens: {', '.join(status.auth_cookies)}"
            )
            self.lbl_status_details.setText(details)
        elif status.exists:
            self.lbl_status_summary.setText("⚠ Status: Guest Cookies (No Active Login)")
            self.lbl_status_summary.setStyleSheet("color: #FFB300; font-weight: bold;")
            self.lbl_status_details.setText(f"File: {self.config.cookies_path}\nTotal Cookies: {status.count}")
        else:
            self.lbl_status_summary.setText("🔓 Status: Not Authenticated (No Cookies)")
            self.lbl_status_summary.setStyleSheet("color: #FF5252; font-weight: bold;")
            self.lbl_status_details.setText(f"No cookies file found at:\n{self.config.cookies_path}")

    def _start_browser_login(self):
        self._login_btn_spinner.start("Waiting for Login...")
        self.btn_stop_login.setEnabled(True)
        self.login_spinner.start()
        self.lbl_login_live.setText("Launching browser & waiting for YouTube Music sign-in...")
        self.lbl_login_live.setStyleSheet("color: #00E5FF;")
        self.log_browser.appendPlainText("Starting browser login...")

        self.login_worker = BrowserLoginWorker(self.config.cookies_path)
        self.login_worker.status_signal.connect(self._on_login_status_update)
        self.login_worker.finished_signal.connect(self._on_login_finished)
        self.login_worker.start()

    def _on_login_status_update(self, msg: str):
        self.log_browser.appendPlainText(msg)
        self.lbl_login_live.setText(msg)

    def _stop_browser_login(self):
        if self.login_worker:
            self.login_worker.stop()
        self._login_btn_spinner.stop("🚀 Open Browser & Log In")
        self.btn_stop_login.setEnabled(False)
        self.login_spinner.stop()
        if self.lbl_login_live.text():
            self.lbl_login_live.setText("Browser login session stopped.")
            self.lbl_login_live.setStyleSheet("color: #FFB300;")
        self.log_browser.appendPlainText("Stopped browser session.")

    def _on_login_finished(self, success: bool):
        self._login_btn_spinner.stop("🚀 Open Browser & Log In")
        self.btn_stop_login.setEnabled(False)
        self.login_spinner.stop()
        if success:
            self.lbl_login_live.setText("✓ Login successful! Session cookies stored.")
            self.lbl_login_live.setStyleSheet("color: #00E676; font-weight: bold;")
            self.log_browser.appendPlainText("✓ Login successful! Stored session cookies.")
            self.refresh_status()
        else:
            self.lbl_login_live.setText("Browser session closed.")
            self.lbl_login_live.setStyleSheet("color: #B0B0B0;")
            self.log_browser.appendPlainText("Browser session closed.")

    def _sync_browser_cookies(self):
        if self.sync_worker and self.sync_worker.isRunning():
            return

        browser = self.cb_browser.currentText()
        self.cb_browser.setEnabled(False)
        self._sync_btn_spinner.start("Syncing...")
        self.sync_spinner.start()
        self.lbl_sync_feedback.setText(f"Extracting & filtering cookies from {browser}...")
        self.lbl_sync_feedback.setStyleSheet("color: #00E5FF;")

        self.sync_worker = CookieSyncWorker(browser, self.config.cookies_path)
        self.sync_worker.success_signal.connect(self._on_sync_finished)
        self.sync_worker.error_signal.connect(self._on_sync_error)
        self.sync_worker.start()

    def _on_sync_finished(self, status: CookieStatus, browser: str):
        self.cb_browser.setEnabled(True)
        self._sync_btn_spinner.stop("📥 Sync Cookies")
        self.sync_spinner.stop()

        if status.is_authenticated:
            msg = f"✓ Successfully synced {status.count} YouTube cookies from {browser}!"
            if status.discarded > 0:
                msg += f"\n(Filtered out {status.discarded} unrelated browser cookies)"
            self.lbl_sync_feedback.setText(msg)
            self.lbl_sync_feedback.setStyleSheet("color: #00E676; font-weight: bold;")
            self.config.save()
            self.refresh_status()
        elif status.exists and status.count > 0:
            msg = f"Found {status.count} YouTube cookies from {browser}, but no active login tokens."
            if status.discarded > 0:
                msg += f"\n(Filtered out {status.discarded} unrelated browser cookies)"
            self.lbl_sync_feedback.setText(msg)
            self.lbl_sync_feedback.setStyleSheet("color: #FFB300;")
            self.refresh_status()
        else:
            msg = f"No YouTube cookies found in {browser}."
            if status.discarded > 0:
                msg += f"\n({status.discarded} unrelated browser cookies skipped)"
            self.lbl_sync_feedback.setText(msg)
            self.lbl_sync_feedback.setStyleSheet("color: #FF5252;")

    def _on_sync_error(self, err: str):
        self.cb_browser.setEnabled(True)
        self._sync_btn_spinner.stop("📥 Sync Cookies")
        self.sync_spinner.stop()
        self.lbl_sync_feedback.setText(f"Sync error: {err}")
        self.lbl_sync_feedback.setStyleSheet("color: #FF5252;")

    def _browse_cookie_file(self):
        if self.import_worker and self.import_worker.isRunning():
            return

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Netscape cookies.txt",
            str(Path.home()),
            "Text Files (*.txt);;All Files (*)",
        )
        if path:
            self._start_cookie_import(path)

    def _start_cookie_import(self, path: str):
        self._import_btn_spinner.start("Importing...")
        self.import_spinner.start()
        self.lbl_import_feedback.setText(f"Importing and filtering {Path(path).name}...")
        self.lbl_import_feedback.setStyleSheet("color: #00E5FF;")

        self.import_worker = CookieImportWorker(path, self.config.cookies_path)
        self.import_worker.success_signal.connect(self._on_import_finished)
        self.import_worker.error_signal.connect(self._on_import_error)
        self.import_worker.start()

    def _on_import_finished(self, status: CookieStatus, discarded: int, path: str):
        self._import_btn_spinner.stop("📁 Browse cookies.txt...")
        self.import_spinner.stop()

        if status.is_authenticated:
            msg = f"✓ Imported {status.count} YouTube cookies from {Path(path).name}!"
            if discarded > 0:
                msg += f"\n(Filtered out {discarded} unrelated cookies)"
            self.lbl_import_feedback.setText(msg)
            self.lbl_import_feedback.setStyleSheet("color: #00E676; font-weight: bold;")
            self.config.save()
            self.refresh_status()
        elif status.exists and status.count > 0:
            msg = f"⚠ Imported {status.count} cookies, but no active YouTube login found."
            if discarded > 0:
                msg += f"\n(Filtered out {discarded} unrelated cookies)"
            self.lbl_import_feedback.setText(msg)
            self.lbl_import_feedback.setStyleSheet("color: #FFB300;")
            self.config.save()
            self.refresh_status()
        else:
            self.lbl_import_feedback.setText(f"No valid YouTube/YouTube Music cookies found in {Path(path).name}.")
            self.lbl_import_feedback.setStyleSheet("color: #FF5252;")

    def _on_import_error(self, err: str):
        self._import_btn_spinner.stop("📁 Browse cookies.txt...")
        self.import_spinner.stop()
        self.lbl_import_feedback.setText(f"Import error: {err}")
        self.lbl_import_feedback.setStyleSheet("color: #FF5252;")

    def _clear_cookies(self):
        p = Path(self.config.cookies_path)
        if p.exists():
            p.unlink()
        self.refresh_status()

    def _cleanup_workers(self):
        self._stop_browser_login()
        for worker in (self.login_worker, self.sync_worker, self.import_worker):
            if worker and worker.isRunning():
                worker.quit()
                worker.wait(1000)

    def reject(self):
        self._cleanup_workers()
        super().reject()

    def closeEvent(self, event):
        self._cleanup_workers()
        super().closeEvent(event)

    def done(self, r):
        self._cleanup_workers()
        super().done(r)
