"""Automated tests for Desktop PyQt6 GUI components in offscreen mode."""

import os
import pytest

# Ensure Qt runs headlessly in offscreen mode during tests
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtWidgets import QApplication
from yt_music_downloader.config import AppConfig
from yt_music_downloader.downloader import PlaylistInfo, TrackInfo, UserPlaylistSummary
from yt_music_downloader.gui.app import MainWindow
from yt_music_downloader.gui.dialogs.auth_dialog import AuthDialog
from yt_music_downloader.gui.dialogs.playlists_dialog import PlaylistsDialog
from yt_music_downloader.gui.dialogs.settings_dialog import SettingsDialog
from yt_music_downloader.gui.styles import DARK_THEME_QSS, load_application_fonts
from yt_music_downloader.gui.widgets.progress_card import ProgressCardWidget
from yt_music_downloader.gui.widgets.track_table import TrackTableWidget


@pytest.fixture(scope="session")
def qapp():
    """Session-scoped QApplication instance for Qt tests."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    load_application_fonts()
    app.setStyleSheet(DARK_THEME_QSS)
    return app


def test_custom_fonts_registered(qapp):
    """Verify Montserrat, Roboto, and JetBrains Mono fonts are loaded."""
    families = load_application_fonts()
    assert families["title"] == "Montserrat"
    assert families["body"] == "Roboto"
    assert families["mono"] == "JetBrains Mono"


def test_main_window_mount_and_widgets(qapp, tmp_path):
    """Test MainWindow initialization, layout, and child widgets."""
    cfg = AppConfig(download_dir=str(tmp_path), audio_format="mp3")
    win = MainWindow(config=cfg)

    assert win.input_url is not None
    assert win.btn_inspect is not None
    assert win.btn_liked is not None
    assert win.btn_playlists is not None
    assert win.cb_format is not None
    assert win.cb_quality is not None
    assert win.track_table is not None
    assert win.progress_card is not None
    assert win.btn_download is not None
    assert win.btn_cancel is not None
    win.close()


def test_liked_songs_action(qapp, tmp_path, monkeypatch):
    """Test clicking Liked Songs button populates LM playlist URL."""
    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2147483647\tSID\tsome_value\n")
    cfg = AppConfig(cookies_path=str(cookie_file), download_dir=str(tmp_path))
    win = MainWindow(config=cfg)

    monkeypatch.setattr(win, "inspect_url", lambda: None)
    win.load_liked_songs()

    assert win.input_url.text() == "https://music.youtube.com/playlist?list=LM"
    win.close()


def test_track_table_widget(qapp):
    """Test TrackTableWidget populating and updating rows."""
    table = TrackTableWidget()
    tracks = [
        TrackInfo(index=1, title="Song 1", artist="Artist 1", duration=180),
        TrackInfo(index=2, title="Song 2", artist="Artist 2", duration=240),
    ]
    table.populate(tracks)
    assert table.rowCount() == 2
    assert table.item(0, 1).text() == "Song 1"
    assert table.item(1, 2).text() == "Artist 2"

    tracks[0].status = "Downloading"
    tracks[0].percent = 50.0
    table.update_track(tracks[0])
    assert "50%" in table.item(0, 4).text()

    tracks[0].status = "Done"
    table.update_track(tracks[0])
    assert "Done" in table.item(0, 4).text()


def test_progress_card_widget(qapp):
    """Test ProgressCardWidget updating track and overall stats."""
    card = ProgressCardWidget()
    card.update_track(percent=75.0, downloaded=1500000, total=2000000, speed=500000, eta=1)
    assert card.track_bar.value() == 75
    assert "ETA: 00:01" in card.lbl_stats.text()

    card.update_overall(completed=3, total=10, percent=30.0)
    assert card.overall_bar.value() == 30
    assert "3 / 10 tracks" in card.lbl_overall_stats.text()

    card.reset()
    assert card.track_bar.value() == 0
    assert card.overall_bar.value() == 0
    assert card.track_bar.objectName() == "track-bar"
    assert card.overall_bar.objectName() == "overall-bar"
    assert "#00E676" in DARK_THEME_QSS


def test_settings_dialog_save(qapp, tmp_path):
    """Test SettingsDialog updates and saves configuration."""
    cfg = AppConfig(download_dir=str(tmp_path), audio_format="mp3", mp3_quality="320")
    dialog = SettingsDialog(cfg)

    # Change format to m4a
    idx = dialog.cb_format.findData("m4a")
    dialog.cb_format.setCurrentIndex(idx)
    dialog._save_and_close()

    assert cfg.audio_format == "m4a"


def test_playlists_dialog_filter(qapp, tmp_path, monkeypatch):
    """Test PlaylistsDialog filtering and selection."""
    cfg = AppConfig(download_dir=str(tmp_path))
    dialog = PlaylistsDialog(cfg, auto_fetch=False)

    mock_playlists = [
        UserPlaylistSummary(id="LM", title="Liked Music", url="https://music.youtube.com/playlist?list=LM", track_count=50),
        UserPlaylistSummary(id="PL_EDM", title="EDM Party", url="https://music.youtube.com/playlist?list=PL_EDM", track_count=20),
        UserPlaylistSummary(id="PL_ROCK", title="Rock Classics", url="https://music.youtube.com/playlist?list=PL_ROCK", track_count=35),
    ]

    dialog._on_playlists_loaded(mock_playlists)
    assert dialog.table.rowCount() == 3

    # Filter for 'Party'
    dialog.input_search.setText("Party")
    assert dialog.table.rowCount() == 1
    assert dialog.table.item(0, 1).text() == "EDM Party"

    # Select the item
    dialog.table.selectRow(0)
    assert dialog.selected_playlist is not None
    assert dialog.selected_playlist.id == "PL_EDM"
    dialog.close()


def test_auth_dialog_rendering(qapp, tmp_path):
    """Test AuthDialog initializes tabs and status properly."""
    cfg = AppConfig(download_dir=str(tmp_path), cookies_path=str(tmp_path / "nonexistent.txt"))
    dialog = AuthDialog(cfg)
    assert dialog.tabs.count() == 4
    assert "Not Authenticated" in dialog.lbl_status_summary.text()
    dialog.close()


def test_main_window_shortcuts(qapp, tmp_path):
    """Test registered keyboard shortcuts on MainWindow."""
    cfg = AppConfig(download_dir=str(tmp_path))
    win = MainWindow(config=cfg)

    shortcuts = [a.shortcut().toString() for a in win.actions() if not a.shortcut().isEmpty()]
    assert "Ctrl+D" in shortcuts
    assert "Ctrl+L" in shortcuts
    assert "Ctrl+P" in shortcuts
    assert "Ctrl+," in shortcuts
    assert "Ctrl+Q" in shortcuts
    assert "Esc" in shortcuts

    # Test escape handling
    win._is_downloading = False
    win._handle_escape()  # should not crash

    win.close()


def test_main_window_dependencies_button_and_banner(qapp, tmp_path):
    """Test MainWindow dependencies button and missing banner visibility."""
    from unittest.mock import patch
    cfg = AppConfig(download_dir=str(tmp_path))

    # 1. When ffmpeg is available
    with patch("shutil.which", return_value="/usr/bin/ffmpeg"):
        win = MainWindow(config=cfg)
        assert hasattr(win, "btn_deps")
        assert win.banner_ffmpeg.isHidden() is True
        win.close()

    # 2. When ffmpeg is missing
    with patch("shutil.which", return_value=None):
        win_missing = MainWindow(config=cfg)
        assert win_missing.banner_ffmpeg.isHidden() is False
        win_missing.close()


def test_progress_card_widget_reset(qapp):
    card = ProgressCardWidget()
    card.update_track(percent=50.0, downloaded=1000, total=2000, speed=500, eta=2)
    card.update_overall(completed=1, total=2, percent=50.0)
    assert card.track_bar.value() == 50

    card.reset()
    assert card.track_bar.value() == 0
    assert card.overall_bar.value() == 0
    assert "Ready" in card.lbl_status.text()


def test_track_table_widget_clear(qapp):
    table = TrackTableWidget()
    tracks = [
        TrackInfo(index=1, title="Song 1", artist="Artist 1", duration=180),
    ]
    table.populate(tracks)
    assert table.rowCount() == 1

    table.clear_tracks()
    assert table.rowCount() == 0


def test_main_window_log_and_ui_states(qapp, tmp_path):
    cfg = AppConfig(download_dir=str(tmp_path))
    win = MainWindow(config=cfg)

    # Test log appending
    win.log_message("Test log entry")
    assert "Test log entry" in win.log_console.toPlainText()

    # Test inspect success UI updates
    info = PlaylistInfo(
        title="My Playlist",
        author="Artist",
        url="https://music.youtube.com/playlist?list=123",
        is_playlist=True,
        track_count=1,
        tracks=[TrackInfo(index=1, title="Song 1", artist="Artist 1", duration=100)],
    )
    win._on_inspect_success(info)
    assert win.current_playlist == info
    assert win.track_table.rowCount() == 1
    assert "Loaded 'My Playlist'" in win.progress_card.lbl_status.text()

    # Test inspect error UI updates
    win._on_inspect_error("Failed to connect")
    assert "Failed to connect" in win.progress_card.lbl_status.text()

    win.close()


def test_app_icon_loading(qapp):
    """Verify get_app_icon loads a valid, non-null QIcon and icon path exists."""
    from yt_music_downloader.gui.styles import get_app_icon, get_app_icon_path

    icon_path = get_app_icon_path()
    assert icon_path.exists()

    icon = get_app_icon()
    assert not icon.isNull()
    sizes = icon.availableSizes()
    assert len(sizes) > 0


def test_main_window_window_icon(qapp, tmp_path):
    """Verify MainWindow has a valid window icon set upon initialization."""
    cfg = AppConfig(download_dir=str(tmp_path))
    win = MainWindow(config=cfg)
    assert not win.windowIcon().isNull()
    win.close()


def test_main_window_start_download_all_done(qapp, tmp_path, monkeypatch):
    """Verify clicking download when all tracks are Done shows notification and does not start worker."""
    from unittest.mock import MagicMock
    from yt_music_downloader.downloader import PlaylistInfo, TrackInfo

    cfg = AppConfig(download_dir=str(tmp_path))
    win = MainWindow(config=cfg)

    t1 = TrackInfo(index=1, artist="A", title="B", status="Done", percent=100.0)
    win.current_playlist = PlaylistInfo(
        title="All Done",
        author="Artist",
        url="https://music.youtube.com/playlist?list=1",
        is_playlist=True,
        track_count=1,
        tracks=[t1],
    )

    # Mock QMessageBox.information so it doesn't block
    mock_box = MagicMock()
    monkeypatch.setattr("PyQt6.QtWidgets.QMessageBox.information", mock_box)

    win.start_download()

    assert win._is_downloading is False
    assert mock_box.called
    assert "already downloaded" in win.log_console.toPlainText()
    win.close()


def test_main_window_start_download_partially_done(qapp, tmp_path, monkeypatch):
    """Verify clicking download with partially completed tracks starts with correct progress offset."""
    from yt_music_downloader.downloader import PlaylistInfo, TrackInfo

    cfg = AppConfig(download_dir=str(tmp_path))
    win = MainWindow(config=cfg)

    t1 = TrackInfo(index=1, artist="Artist 1", title="Song 1", status="Done", percent=100.0)
    t2 = TrackInfo(index=2, artist="Artist 2", title="Song 2", status="Pending", percent=0.0)
    win.current_playlist = PlaylistInfo(
        title="Half Done",
        author="Artist",
        url="https://music.youtube.com/playlist?list=2",
        is_playlist=True,
        track_count=2,
        tracks=[t1, t2],
    )

    monkeypatch.setattr("shutil.which", lambda cmd: "/usr/bin/ffmpeg")

    # Mock worker start so it doesn't run thread
    monkeypatch.setattr("yt_music_downloader.gui.app.DownloadWorker.start", lambda self: None)

    win.start_download()

    assert win._is_downloading is True
    assert win._download_spinner.is_active is True
    assert win.progress_card.spinner.is_spinning is True
    # Overall bar should show 1 / 2 (50%)
    assert "1 / 2 tracks (50%)" in win.progress_card.lbl_overall_stats.text()
    assert "Starting download of 1 undownloaded tracks (1/2 already completed)" in win.log_console.toPlainText()
    win._on_download_finished(True, "Done")
    assert win._download_spinner.is_active is False
    assert win.progress_card.spinner.is_spinning is False
    win.close()


def test_loading_spinner_overlay_and_button_controller(qapp):
    """Test LoadingSpinnerWidget, LoadingOverlayWidget, and ButtonSpinnerController."""
    from PyQt6.QtWidgets import QPushButton, QWidget
    from yt_music_downloader.gui.widgets.loading_spinner import (
        ButtonSpinnerController,
        LoadingOverlayWidget,
        LoadingSpinnerWidget,
    )

    # 1. LoadingSpinnerWidget
    spinner = LoadingSpinnerWidget(size=24)
    assert spinner.is_spinning is False
    assert spinner.isHidden() is True

    spinner.start()
    assert spinner.is_spinning is True
    assert spinner.isHidden() is False
    initial_angle = spinner._angle
    spinner._advance_frame()
    assert spinner._angle != initial_angle
    # Ensure paintEvent executes cleanly in offscreen mode
    pixmap = spinner.grab()
    assert not pixmap.isNull()

    spinner.stop()
    assert spinner.is_spinning is False
    assert spinner.isHidden() is True

    # 2. LoadingOverlayWidget
    host = QWidget()
    host.resize(400, 240)
    overlay = LoadingOverlayWidget(host, message="Loading items...")
    assert overlay.is_active is False

    overlay.start("Fetching playlists")
    assert overlay.is_active is True
    assert overlay.spinner.is_spinning is True
    assert "Fetching playlists" in overlay.lbl_message.text()
    overlay._tick_dots()
    assert "Fetching playlists." in overlay.lbl_message.text()
    overlay_pix = overlay.grab()
    assert not overlay_pix.isNull()

    overlay.stop()
    assert overlay.is_active is False
    assert overlay.spinner.is_spinning is False

    # 3. ButtonSpinnerController
    btn = QPushButton("🔍 Inspect")
    ctrl = ButtonSpinnerController(btn)
    assert ctrl.is_active is False

    ctrl.start("Fetching...")
    assert ctrl.is_active is True
    assert btn.isEnabled() is False
    first_label = btn.text()
    assert "Fetching..." in first_label
    ctrl._tick()
    assert btn.text() != first_label

    ctrl.stop()
    assert ctrl.is_active is False
    assert btn.isEnabled() is True
    assert btn.text() == "🔍 Inspect"


def test_progress_card_busy_and_indeterminate_modes(qapp):
    """Test ProgressCardWidget spinner and indeterminate progress bar transitions."""
    card = ProgressCardWidget()
    assert card.spinner.is_spinning is False
    assert card.track_bar.maximum() == 100

    # Start busy indeterminate state (e.g. URL inspection)
    card.set_busy(True, status_text="Inspecting URL...", indeterminate_track=True)
    assert card.spinner.is_spinning is True
    assert card.track_bar.minimum() == 0
    assert card.track_bar.maximum() == 0
    assert "Inspecting URL" in card.lbl_status.text()

    # Determinate byte progress arrives
    card.update_track(percent=42.0, downloaded=420000, total=1000000, speed=200000, eta=3, indeterminate=False)
    assert card.track_bar.maximum() == 100
    assert card.track_bar.value() == 42
    assert card.spinner.is_spinning is True

    # FFmpeg post-processing switches track bar back to indeterminate pulse
    card.update_track(percent=95.0, status_text="Re-encoding to MP3...", indeterminate=True)
    assert card.track_bar.maximum() == 0

    # Reset clears everything
    card.reset()
    assert card.spinner.is_spinning is False
    assert card.track_bar.maximum() == 100
    assert card.track_bar.value() == 0


def test_track_table_overlay_and_row_spinner_animation(qapp):
    """Test TrackTableWidget loading overlay and per-row active spinner timer."""
    table = TrackTableWidget()
    table.resize(600, 300)

    table.show_loading("Loading playlist tracks")
    assert table.loading_overlay.is_active is True
    table.hide_loading()
    assert table.loading_overlay.is_active is False

    t1 = TrackInfo(index=1, title="Song A", artist="Artist A", duration=200, status="Downloading", percent=0.0)
    t2 = TrackInfo(index=2, title="Song B", artist="Artist B", duration=180, status="Converting", percent=95.0)
    table.populate([t1, t2])

    assert table._anim_timer.isActive() is True
    before_t1 = table.item(0, 4).text()
    before_t2 = table.item(1, 4).text()
    assert "Starting" in before_t1
    assert "Transcoding" in before_t2

    table._tick_active_rows()
    assert table.item(0, 4).text() != before_t1
    assert table.item(1, 4).text() != before_t2

    # Mark both Done -> timer must automatically stop
    t1.status = "Done"
    t2.status = "Done"
    table.update_track(t1)
    table.update_track(t2)
    assert table._anim_timer.isActive() is False


def test_main_window_and_dialogs_loading_animations(qapp, tmp_path, monkeypatch):
    """Verify loading animations activate and deactivate across MainWindow and dialogs."""
    from yt_music_downloader.browser_auth import CookieStatus
    from yt_music_downloader.dependencies import DependencyReport, DependencyStatus
    from yt_music_downloader.gui.dialogs.dependencies_dialog import DependenciesDialog

    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2147483647\tLOGIN_INFO\tok\n")
    cfg = AppConfig(download_dir=str(tmp_path), cookies_path=str(cookie_file))
    win = MainWindow(config=cfg)

    # 1. MainWindow Liked Songs / Inspect loading states
    monkeypatch.setattr("yt_music_downloader.gui.app.InspectWorker.start", lambda self: None)
    win.load_liked_songs()
    assert win._inspect_spinner.is_active is True
    assert win._liked_spinner.is_active is True
    assert win.track_table.loading_overlay.is_active is True
    assert win.progress_card.spinner.is_spinning is True
    assert win.progress_card.track_bar.maximum() == 0

    win._on_inspect_error("Network timeout")
    assert win._inspect_spinner.is_active is False
    assert win._liked_spinner.is_active is False
    assert win.track_table.loading_overlay.is_active is False
    assert win.progress_card.spinner.is_spinning is False
    win.close()

    # 2. PlaylistsDialog loading state
    monkeypatch.setattr("yt_music_downloader.gui.dialogs.playlists_dialog.FetchPlaylistsWorker.start", lambda self: None)
    pl_dlg = PlaylistsDialog(cfg, auto_fetch=False)
    pl_dlg.refresh_playlists()
    assert pl_dlg.status_spinner.is_spinning is True
    assert pl_dlg.loading_overlay.is_active is True
    assert pl_dlg._refresh_spinner.is_active is True

    pl_dlg._on_playlists_loaded([])
    assert pl_dlg.status_spinner.is_spinning is False
    assert pl_dlg.loading_overlay.is_active is False
    assert pl_dlg._refresh_spinner.is_active is False
    pl_dlg.close()

    # 3. AuthDialog async sync & import loading states
    monkeypatch.setattr("yt_music_downloader.gui.dialogs.auth_dialog.CookieSyncWorker.start", lambda self: None)
    monkeypatch.setattr("yt_music_downloader.gui.dialogs.auth_dialog.CookieImportWorker.start", lambda self: None)
    auth_dlg = AuthDialog(cfg)
    auth_dlg._sync_browser_cookies()
    assert auth_dlg.sync_spinner.is_spinning is True
    assert auth_dlg._sync_btn_spinner.is_active is True
    assert auth_dlg.cb_browser.isEnabled() is False

    fake_status = CookieStatus(
        exists=True,
        count=3,
        has_youtube=True,
        is_authenticated=True,
        auth_cookies=["LOGIN_INFO"],
        file_path=str(cookie_file),
        discarded=12,
    )
    auth_dlg._on_sync_finished(fake_status, "chrome")
    assert auth_dlg.sync_spinner.is_spinning is False
    assert auth_dlg._sync_btn_spinner.is_active is False
    assert auth_dlg.cb_browser.isEnabled() is True
    assert "Synced" in auth_dlg.lbl_sync_feedback.text() or "synced" in auth_dlg.lbl_sync_feedback.text()

    auth_dlg._start_cookie_import(str(cookie_file))
    assert auth_dlg.import_spinner.is_spinning is True
    assert auth_dlg._import_btn_spinner.is_active is True
    auth_dlg._on_import_finished(fake_status, 5, str(cookie_file))
    assert auth_dlg.import_spinner.is_spinning is False
    assert auth_dlg._import_btn_spinner.is_active is False
    auth_dlg.close()

    # 4. DependenciesDialog async scan loading state
    monkeypatch.setattr(
        "yt_music_downloader.gui.dialogs.dependencies_dialog.DependenciesCheckWorker.start",
        lambda self: None,
    )
    dep_dlg = DependenciesDialog(async_init=True)
    assert dep_dlg.scan_spinner.is_spinning is True
    assert dep_dlg.loading_overlay.is_active is True
    assert dep_dlg._refresh_spinner.is_active is True

    rep = DependencyReport(items=[DependencyStatus(name="FFmpeg", required=True, available=True, version="v7")])
    dep_dlg._on_scan_finished(rep)
    assert dep_dlg.scan_spinner.is_spinning is False
    assert dep_dlg.loading_overlay.is_active is False
    assert dep_dlg._refresh_spinner.is_active is False
    assert dep_dlg.table.rowCount() == 1
    dep_dlg.close()



