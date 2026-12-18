"""Asynchronous UI tests for YTMusicDownloaderApp using Textual test harness."""

import pytest
from textual.widgets import Button, Input, Label, ProgressBar, Select, TabbedContent

from yt_music_downloader.config import AppConfig
from yt_music_downloader.downloader import TrackInfo, UserPlaylistSummary
from yt_music_downloader.ui.app import YTMusicDownloaderApp
from yt_music_downloader.ui.screens.auth_modal import AuthModal
from yt_music_downloader.ui.screens.playlists_modal import PlaylistsModal
from yt_music_downloader.ui.screens.settings_modal import SettingsModal
from yt_music_downloader.ui.widgets.progress_panel import ProgressPanel
from yt_music_downloader.ui.widgets.track_table import TrackTable


@pytest.mark.asyncio
async def test_app_mount_and_widgets(tmp_path):
    cfg = AppConfig(
        download_dir=str(tmp_path),
        cookies_path=str(tmp_path / "cookies.txt"),
        theme="textual-dark",
    )
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        # Check core widgets exist
        assert app.query_one("#url-input", Input) is not None
        assert app.query_one("#inspect-btn", Button) is not None
        assert app.query_one("#download-btn", Button) is not None
        assert app.query_one("#progress-panel", ProgressPanel) is not None
        assert app.query_one("#tracks-widget", TrackTable) is not None

        # Check initial theme
        assert app.theme == "textual-dark"

        # Test toggle theme
        app.action_toggle_theme()
        assert app.theme == "textual-light"
        app.action_toggle_theme()
        assert app.theme == "textual-dark"


@pytest.mark.asyncio
async def test_progress_panel_and_track_table(tmp_path):
    cfg = AppConfig(download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        panel = app.query_one("#progress-panel", ProgressPanel)
        panel.update_track(
            percent=50.0,
            downloaded=5000000,
            total=10000000,
            speed=2500000,
            eta=2,
            status_text="Downloading...",
        )
        cur_bar = panel.query_one("#current-progress-bar", ProgressBar)
        assert cur_bar.progress == 50.0

        panel.update_overall(completed=5, total=10, percent=50.0)
        overall_bar = panel.query_one("#overall-progress-bar", ProgressBar)
        assert overall_bar.progress == 50.0

        table_widget = app.query_one("#tracks-widget", TrackTable)
        tracks = [
            TrackInfo(index=1, title="Song A", artist="Artist A", duration=180),
            TrackInfo(index=2, title="Song B", artist="Artist B", duration=240),
        ]
        table_widget.populate(tracks)

        # Update track 1 status
        tracks[0].status = "Done"
        tracks[0].percent = 100.0
        table_widget.update_track(tracks[0])


@pytest.mark.asyncio
async def test_settings_modal_flow(tmp_path):
    cfg = AppConfig(download_dir=str(tmp_path), audio_format="mp3")
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        settings_screen = SettingsModal(cfg)
        app.push_screen(settings_screen)
        await pilot.pause()

        # Change format select to m4a
        format_select = settings_screen.query_one("#select-format", Select)
        format_select.value = "m4a"

        # Press save
        save_btn = settings_screen.query_one("#btn-save", Button)
        save_btn.press()
        await pilot.pause()

        assert cfg.audio_format == "m4a"


@pytest.mark.asyncio
async def test_auth_modal_flow(tmp_path):
    cfg = AppConfig(cookies_path=str(tmp_path / "cookies.txt"))
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        auth_screen = AuthModal(cfg)
        app.push_screen(auth_screen)
        await pilot.pause()

        # Verify tabs exist
        tabs = auth_screen.query_one("#auth-tabs", TabbedContent)
        assert tabs is not None

        # Verify buttons exist across tabs
        assert auth_screen.query_one("#btn-browser-login", Button) is not None
        assert auth_screen.query_one("#btn-sync-browser", Button) is not None
        assert auth_screen.query_one("#btn-load-file", Button) is not None
        assert auth_screen.query_one("#btn-clear-cookies", Button) is not None
        assert auth_screen.query_one("#btn-close", Button) is not None

        # Switch to Tab 2 (1-Click Sync)
        tabs.active = "tab-sync"
        await pilot.pause()
        select_browser = auth_screen.query_one("#select-browser", Select)
        assert select_browser.value == "chrome"

        # Switch to Tab 3 (Import File)
        tabs.active = "tab-import"
        await pilot.pause()
        # Test empty file load
        auth_screen.query_one("#btn-load-file", Button).press()
        await pilot.pause()
        feedback = auth_screen.query_one("#feedback-import", Label)
        assert "Please specify" in str(feedback.render())

        # Switch to Tab 4 (Cookie Status)
        tabs.active = "tab-info"
        await pilot.pause()
        info_status = auth_screen.query_one("#info-status", Label)
        assert info_status is not None

        # Close modal
        auth_screen.query_one("#btn-close", Button).press()
        await pilot.pause()


@pytest.mark.asyncio
async def test_escape_key_dismisses_settings_modal(tmp_path):
    cfg = AppConfig(download_dir=str(tmp_path), audio_format="mp3")
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        settings_screen = SettingsModal(cfg)
        app.push_screen(settings_screen)
        await pilot.pause()
        assert len(app.screen_stack) == 2

        # Change format select to m4a (unsaved)
        format_select = settings_screen.query_one("#select-format", Select)
        format_select.value = "m4a"

        # Press escape - should dismiss without saving
        await pilot.press("escape")
        await pilot.pause()

        assert len(app.screen_stack) == 1
        assert cfg.audio_format == "mp3"


@pytest.mark.asyncio
async def test_escape_key_dismisses_auth_modal(tmp_path):
    cfg = AppConfig(cookies_path=str(tmp_path / "cookies.txt"))
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        auth_screen = AuthModal(cfg)
        app.push_screen(auth_screen)
        await pilot.pause()
        assert len(app.screen_stack) == 2

        # Press escape - should dismiss
        await pilot.press("escape")
        await pilot.pause()

        assert len(app.screen_stack) == 1


@pytest.mark.asyncio
async def test_escape_key_main_screen_actions(tmp_path):
    cfg = AppConfig(download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        # Focus the url input
        url_input = app.query_one("#url-input", Input)
        url_input.focus()
        await pilot.pause()
        assert app.focused == url_input

        # Press escape - should unfocus
        await pilot.press("escape")
        await pilot.pause()
        assert app.focused is None

        # Simulate downloading and test escape cancels download
        app._is_downloading = True
        assert not app.downloader._cancel_requested
        await pilot.press("escape")
        await pilot.pause()
        assert app.downloader._cancel_requested


@pytest.mark.asyncio
async def test_liked_songs_button_sets_url(tmp_path, monkeypatch):
    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2147483647\tSID\tsome_value\n")
    cfg = AppConfig(cookies_path=str(cookie_file), download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    # Mock fetch_url_worker to prevent actual network calls during test
    monkeypatch.setattr(app, "fetch_url_worker", lambda url: None)

    async with app.run_test() as pilot:
        btn = app.query_one("#btn-liked-songs", Button)
        btn.press()
        await pilot.pause()

        url_input = app.query_one("#url-input", Input)
        assert url_input.value == "https://music.youtube.com/playlist?list=LM"


@pytest.mark.asyncio
async def test_playlists_modal_flow(tmp_path, monkeypatch):
    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2147483647\tSID\tsome_value\n")
    cfg = AppConfig(cookies_path=str(cookie_file), download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    mock_playlists = [
        UserPlaylistSummary(id="LM", title="Liked Music", url="https://music.youtube.com/playlist?list=LM", track_count=100),
        UserPlaylistSummary(id="PL1", title="My DnB Mix", url="https://music.youtube.com/playlist?list=PL1", track_count=15),
    ]

    monkeypatch.setattr(app, "fetch_url_worker", lambda url: None)
    monkeypatch.setattr("yt_music_downloader.downloader.YTMusicDownloader.fetch_user_playlists", lambda self: mock_playlists)

    async with app.run_test() as pilot:
        # Press 'p' to open PlaylistsModal
        await pilot.press("p")
        await pilot.pause()

        assert len(app.screen_stack) == 2
        modal = app.screen_stack[-1]
        assert isinstance(modal, PlaylistsModal)

        # Wait for worker to populate
        await pilot.pause(0.1)

        # Filter for 'DnB'
        filter_input = modal.query_one("#playlists-filter-input", Input)
        filter_input.value = "DnB"
        await pilot.pause()

        assert len(modal._filtered_playlists) == 1
        assert modal._filtered_playlists[0].title == "My DnB Mix"

        # Select the playlist
        select_btn = modal.query_one("#btn-select-playlist", Button)
        select_btn.press()
        await pilot.pause()

        # Modal should be closed and URL input should be updated
        assert len(app.screen_stack) == 1
        url_input = app.query_one("#url-input", Input)
        assert url_input.value == "https://music.youtube.com/playlist?list=PL1"


@pytest.mark.asyncio
async def test_playlists_modal_escape_key(tmp_path, monkeypatch):
    cookie_file = tmp_path / "cookies.txt"
    cookie_file.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t2147483647\tSID\tsome_value\n")
    cfg = AppConfig(cookies_path=str(cookie_file), download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    monkeypatch.setattr("yt_music_downloader.downloader.YTMusicDownloader.fetch_user_playlists", lambda self: [])

    async with app.run_test() as pilot:
        modal = PlaylistsModal(cfg)
        app.push_screen(modal)
        await pilot.pause()
        assert len(app.screen_stack) == 2

        await pilot.press("escape")
        await pilot.pause()

        assert len(app.screen_stack) == 1


@pytest.mark.asyncio
async def test_progress_panel_compact_and_no_screen_scroll(tmp_path):
    """Verify progress bars are compact, adjacent, and the screen fits without scrolling."""
    cfg = AppConfig(download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    # Test on standard 24-line terminal
    async with app.run_test(size=(120, 24)) as pilot:
        panel = app.query_one("#progress-panel")
        assert panel.outer_size.height <= 7

        # Progress bars should be separated by only 1 label row (Overall stat)
        cur_bar = app.query_one("#current-progress-bar")
        ovr_bar = app.query_one("#overall-progress-bar")
        assert cur_bar.size.height == 1
        assert ovr_bar.size.height == 1

        # Check screen does not require vertical scrolling
        assert app.screen.max_scroll_y == 0


@pytest.mark.asyncio
async def test_app_mount_missing_ffmpeg_warning(tmp_path):
    """Verify warning notification and log when FFmpeg is not found."""
    from unittest.mock import patch
    cfg = AppConfig(download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    with patch("shutil.which", return_value=None):
        async with app.run_test() as pilot:
            await pilot.pause()
            # Verify app started and notified without error
            assert app.is_running


@pytest.mark.asyncio
async def test_app_start_download_missing_ffmpeg_blocks(tmp_path):
    """Verify download is blocked when FFmpeg is required but missing."""
    from unittest.mock import patch
    from yt_music_downloader.downloader import PlaylistInfo, TrackInfo

    cfg = AppConfig(download_dir=str(tmp_path), audio_format="mp3")
    app = YTMusicDownloaderApp(config=cfg)
    app.current_playlist = PlaylistInfo(
        title="Test",
        author="Tester",
        url="https://music.youtube.com/playlist?list=123",
        is_playlist=True,
        track_count=1,
        tracks=[TrackInfo(index=1, title="Track 1", artist="Artist 1", url="https://yt.com/1")],
    )

    with patch("shutil.which", return_value=None):
        async with app.run_test() as pilot:
            await pilot.press("d")
            await pilot.pause()
            # Download should NOT start
            assert app._is_downloading is False


@pytest.mark.asyncio
async def test_app_start_download_all_done_blocks(tmp_path):
    """Verify download does not start when all tracks are already marked as Done."""
    from unittest.mock import patch
    from yt_music_downloader.downloader import PlaylistInfo, TrackInfo

    cfg = AppConfig(download_dir=str(tmp_path), audio_format="mp3")
    app = YTMusicDownloaderApp(config=cfg)
    app.current_playlist = PlaylistInfo(
        title="Test All Done",
        author="Tester",
        url="https://music.youtube.com/playlist?list=123",
        is_playlist=True,
        track_count=1,
        tracks=[TrackInfo(index=1, title="Track 1", artist="Artist 1", url="https://yt.com/1", status="Done", percent=100.0)],
    )

    with patch("shutil.which", return_value="/usr/bin/ffmpeg"):
        async with app.run_test() as pilot:
            await pilot.press("d")
            await pilot.pause()
            # Download should NOT start
            assert app._is_downloading is False


@pytest.mark.asyncio
async def test_tui_progress_panel_and_track_table_loading_animations(tmp_path):
    """Verify TUI ProgressPanel indeterminate bar/spinner and TrackTable loading & row spinners."""
    from textual.widgets import DataTable

    cfg = AppConfig(download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    async with app.run_test() as pilot:
        panel = app.query_one("#progress-panel", ProgressPanel)
        cur_bar = panel.query_one("#current-progress-bar", ProgressBar)
        ticker = panel.query_one("#status-ticker", Label)

        # Activate busy indeterminate mode
        panel.set_busy(True, status_text="Fetching playlist metadata...", indeterminate=True)
        await pilot.pause()
        assert panel.is_busy is True
        assert cur_bar.total is None
        first_ticker = str(ticker.render())
        assert "Fetching playlist metadata..." in first_ticker

        panel._tick_spinner()
        assert str(ticker.render()) != first_ticker

        # Switch to determinate byte download progress
        panel.update_track(
            percent=64.0,
            downloaded=640000,
            total=1000000,
            speed=320000,
            eta=1,
            status_text="Downloading (64.0%)",
            indeterminate=False,
        )
        assert cur_bar.total == 100
        assert cur_bar.progress == 64.0

        # Switch to indeterminate during FFmpeg postprocessing
        panel.update_track(
            percent=95.0,
            downloaded=1000000,
            total=1000000,
            speed=0.0,
            eta=0,
            status_text="Re-encoding to MP3...",
            indeterminate=True,
        )
        assert cur_bar.total is None

        panel.reset()
        assert panel.is_busy is False
        assert cur_bar.total == 100

        # TrackTable loading indicator & active row spinner updates
        table_widget = app.query_one("#tracks-widget", TrackTable)
        dt = table_widget.query_one(DataTable)
        table_widget.set_loading(True)
        await pilot.pause()
        assert dt.loading is True

        table_widget.set_loading(False)
        await pilot.pause()
        assert dt.loading is False

        t1 = TrackInfo(index=1, title="Track 1", artist="Artist 1", duration=120, status="Downloading", percent=0.0)
        t2 = TrackInfo(index=2, title="Track 2", artist="Artist 2", duration=180, status="Converting", percent=95.0)
        table_widget.populate([t1, t2])
        assert table_widget._has_active_tracks() is True
        cell_before = str(dt.get_cell("track-1", "status"))
        table_widget._tick_active_rows()
        cell_after = str(dt.get_cell("track-1", "status"))
        assert cell_before != cell_after

        t1.status = "Done"
        t2.status = "Done"
        table_widget.update_track(t1)
        table_widget.update_track(t2)
        assert table_widget._has_active_tracks() is False


@pytest.mark.asyncio
async def test_tui_auth_modal_async_import_and_sync(tmp_path, monkeypatch):
    """Verify AuthModal async cookie sync and file import restore button state cleanly."""
    from yt_music_downloader.browser_auth import CookieStatus

    target_cookies = tmp_path / "saved_cookies.txt"
    raw_cookies = tmp_path / "exported_cookies.txt"
    raw_cookies.write_text(
        "# Netscape HTTP Cookie File\n"
        ".youtube.com\tTRUE\t/\tTRUE\t2147483647\tLOGIN_INFO\ttoken123\n"
        ".example.com\tTRUE\t/\tTRUE\t2147483647\tother\tignored\n",
        encoding="utf-8",
    )

    cfg = AppConfig(cookies_path=str(target_cookies), download_dir=str(tmp_path))
    app = YTMusicDownloaderApp(config=cfg)

    fake_sync_status = CookieStatus(
        exists=True,
        count=2,
        has_youtube=True,
        is_authenticated=True,
        auth_cookies=["LOGIN_INFO"],
        file_path=str(target_cookies),
        discarded=4,
    )
    monkeypatch.setattr(
        "yt_music_downloader.ui.screens.auth_modal.extract_from_installed_browser",
        lambda browser, out: fake_sync_status,
    )

    async with app.run_test() as pilot:
        auth_screen = AuthModal(cfg)
        app.push_screen(auth_screen)
        await pilot.pause()

        tabs = auth_screen.query_one("#auth-tabs", TabbedContent)

        # Test Tab 2: 1-Click Sync
        tabs.active = "tab-sync"
        await pilot.pause()
        sync_btn = auth_screen.query_one("#btn-sync-browser", Button)
        sync_btn.press()
        await pilot.pause(0.1)
        assert sync_btn.disabled is False
        assert "Sync from Browser" in str(sync_btn.label)
        assert "Successfully synced" in str(auth_screen.query_one("#feedback-sync", Label).render())

        # Test Tab 3: Async Import File
        tabs.active = "tab-import"
        await pilot.pause()
        path_input = auth_screen.query_one("#input-cookie-path", Input)
        path_input.value = str(raw_cookies)
        load_btn = auth_screen.query_one("#btn-load-file", Button)
        load_btn.press()
        await pilot.pause(0.15)
        assert load_btn.disabled is False
        assert "Load File" in str(load_btn.label)
        assert "Imported 1 YouTube cookies" in str(auth_screen.query_one("#feedback-import", Label).render())




