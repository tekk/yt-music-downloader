"""Interactive playlist tracks data table widget."""

from __future__ import annotations

from typing import Dict, List
from rich.text import Text
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import DataTable

from ...downloader import TrackInfo

SPINNER_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")


class TrackTable(Widget):
    """DataTable wrapper displaying playlist items and download progress."""

    DEFAULT_CSS = """
    TrackTable {
        height: 1fr;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._row_keys: Dict[int, str] = {}  # track_index -> row_key
        self._tracks_by_index: Dict[int, TrackInfo] = {}
        self._spinner_idx: int = 0
        self._spinner_timer = None

    def compose(self) -> ComposeResult:
        table = DataTable(id="tracks-table", cursor_type="row", zebra_stripes=True)
        yield table

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("#", key="index")
        table.add_column("Title", key="title")
        table.add_column("Artist", key="artist")
        table.add_column("Duration", key="duration")
        table.add_column("Status", key="status")
        table.add_column("Progress", key="progress")
        self._spinner_timer = self.set_interval(0.12, self._tick_active_rows, pause=True)

    def set_loading(self, loading: bool) -> None:
        """Show or hide Textual's animated LoadingIndicator over the track table."""
        table = self.query_one(DataTable)
        table.loading = loading

    def _has_active_tracks(self) -> bool:
        return any(
            t.status in ("Downloading", "Converting")
            for t in self._tracks_by_index.values()
        )

    def _sync_spinner_timer(self) -> None:
        if self._spinner_timer is None:
            return
        if self._has_active_tracks():
            self._spinner_timer.resume()
        else:
            self._spinner_timer.pause()

    def _tick_active_rows(self) -> None:
        if not self._has_active_tracks():
            if self._spinner_timer is not None:
                self._spinner_timer.pause()
            return
        self._spinner_idx = (self._spinner_idx + 1) % len(SPINNER_FRAMES)
        table = self.query_one(DataTable)
        if table.loading:
            return
        for idx, track in self._tracks_by_index.items():
            if track.status in ("Downloading", "Converting"):
                row_key = self._row_keys.get(idx)
                if row_key:
                    table.update_cell(row_key, "status", self._render_status(track.status, track.percent))
                    table.update_cell(row_key, "progress", self._render_progress(track.percent, track.status))

    def _render_status(self, status: str, percent: float = 0.0) -> Text:
        t = Text()
        glyph = SPINNER_FRAMES[self._spinner_idx]
        if status == "Pending":
            t.append("⏳ Pending", style="dim")
        elif status == "Downloading":
            if percent <= 0:
                t.append(f"{glyph} Starting", style="bold cyan")
            else:
                t.append(f"{glyph} Downloading", style="bold cyan")
        elif status == "Converting":
            t.append(f"{glyph} Transcoding", style="bold yellow")
        elif status == "Done":
            t.append("✓ Done", style="bold green")
        elif status == "Error":
            t.append("✗ Error", style="bold red")
        elif status == "Skipped":
            t.append("⏭ Skipped", style="dim yellow")
        else:
            t.append(status)
        return t

    def _render_progress(self, percent: float, status: str) -> Text:
        if status == "Done":
            return Text("100%", style="bold green")
        if status == "Pending":
            return Text("0%", style="dim")
        if status == "Converting":
            glyph = SPINNER_FRAMES[self._spinner_idx]
            return Text(f"{glyph} FFmpeg", style="bold yellow")
        return Text(f"{percent:.0f}%", style="bold cyan")

    def populate(self, tracks: List[TrackInfo]) -> None:
        """Populate table with tracks list."""
        table = self.query_one(DataTable)
        table.clear()
        self._row_keys.clear()
        self._tracks_by_index.clear()

        for track in tracks:
            self._tracks_by_index[track.index] = track
            status_text = self._render_status(track.status, track.percent)
            progress_text = self._render_progress(track.percent, track.status)
            row_key = f"track-{track.index}"
            table.add_row(
                str(track.index),
                track.title,
                track.artist,
                track.duration_formatted,
                status_text,
                progress_text,
                key=row_key,
            )
            self._row_keys[track.index] = row_key

        self._sync_spinner_timer()

    def update_track(self, track: TrackInfo) -> None:
        """Update single row in the table."""
        table = self.query_one(DataTable)
        row_key = self._row_keys.get(track.index)
        if not row_key:
            return

        self._tracks_by_index[track.index] = track
        if track.title:
            table.update_cell(row_key, "title", track.title)
        if track.artist:
            table.update_cell(row_key, "artist", track.artist)
        table.update_cell(row_key, "status", self._render_status(track.status, track.percent))
        table.update_cell(row_key, "progress", self._render_progress(track.percent, track.status))
        self._sync_spinner_timer()

    def clear(self) -> None:
        """Clear all rows."""
        if self._spinner_timer is not None:
            self._spinner_timer.pause()
        table = self.query_one(DataTable)
        table.clear()
        self._row_keys.clear()
        self._tracks_by_index.clear()
