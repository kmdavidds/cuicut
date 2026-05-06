from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QImage, QPixmap
from PyQt6.QtWidgets import QWidget, QScrollArea, QScrollBar, QMenu
from cuicut.models import Clip
from typing import List, Dict, Optional, Callable
from collections import OrderedDict
import math


class TimelineWidget(QWidget):
    clip_selected = None
    clip_double_clicked = None
    playhead_moved = None
    clip_trimmed = None
    clip_moved = None
    clip_split = None

    MIN_ZOOM = 10
    MAX_ZOOM = 500
    DEFAULT_ZOOM = 100
    TRACK_HEIGHT = 60
    THUMBNAIL_INTERVAL = 2.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.clips: List[Clip] = []
        self.selected_clip_id: Optional[str] = None
        self.pixels_per_second = self.DEFAULT_ZOOM
        self.playhead_position = 0.0
        self.thumbnail_cache: OrderedDict = OrderedDict()
        self.max_thumbnails = 200
        
        self._dragging_playhead = False
        self._dragging_clip = False
        self._dragging_trim = None
        self._drag_start_x = 0
        self._drag_clip_start_time = 0.0
        self._drag_original_value = 0.0
        
        self.setMinimumHeight(self.TRACK_HEIGHT + 20)
        self.setMouseTracking(True)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def set_clips(self, clips: List[Clip]):
        self.clips = clips
        self._update_minimum_width()
        self.update()

    def set_playhead(self, position: float):
        self.playhead_position = position
        self.update()

    def set_zoom(self, pixels_per_second: float):
        self.pixels_per_second = max(self.MIN_ZOOM, min(self.MAX_ZOOM, pixels_per_second))
        self._update_minimum_width()
        self.update()

    def zoom_in(self):
        self.set_zoom(self.pixels_per_second * 1.2)

    def zoom_out(self):
        self.set_zoom(self.pixels_per_second / 1.2)

    def _update_minimum_width(self):
        total_duration = sum(c.timeline_duration for c in self.clips) if self.clips else 60
        self.setMinimumWidth(int(total_duration * self.pixels_per_second + 100))

    def time_to_x(self, time: float) -> int:
        return int(time * self.pixels_per_second)

    def x_to_time(self, x: int) -> float:
        return x / self.pixels_per_second

    def get_total_duration(self) -> float:
        if not self.clips:
            return 0.0
        return sum(c.timeline_duration for c in self.clips)

    def get_clip_at_time(self, time: float) -> Optional[Clip]:
        for clip in self.clips:
            if clip.timeline_start <= time < clip.timeline_start + clip.timeline_duration:
                return clip
        return None

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        self._draw_background(painter)
        self._draw_time_ruler(painter)
        self._draw_clips(painter)
        self._draw_playhead(painter)

    def _draw_background(self, painter: QPainter):
        painter.fillRect(self.rect(), QColor(40, 40, 40))
        
        pen = QPen(QColor(60, 60, 60))
        pen.setWidth(1)
        painter.setPen(pen)
        
        major_interval = self._get_major_interval()
        duration = self.get_total_duration()
        
        for i in range(0, int(duration) + int(major_interval), int(major_interval)):
            x = self.time_to_x(i)
            painter.drawLine(x, 0, x, self.height())

    def _get_major_interval(self) -> float:
        if self.pixels_per_second < 20:
            return 60
        elif self.pixels_per_second < 50:
            return 30
        elif self.pixels_per_second < 100:
            return 10
        elif self.pixels_per_second < 200:
            return 5
        else:
            return 1

    def _draw_time_ruler(self, painter: QPainter):
        painter.setPen(QPen(QColor(200, 200, 200)))
        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)
        
        major_interval = self._get_major_interval()
        duration = self.get_total_duration()
        
        for i in range(0, int(duration) + int(major_interval), int(major_interval)):
            x = self.time_to_x(i)
            painter.drawLine(x, 0, x, 15)
            time_str = self._format_time(i)
            painter.drawText(x + 3, 12, time_str)

    def _format_time(self, seconds: float) -> str:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}:{secs:02d}"

    def _draw_clips(self, painter: QPainter):
        for clip in self.clips:
            self._draw_clip(painter, clip)

    def _draw_clip(self, painter: QPainter, clip: Clip):
        x = self.time_to_x(clip.timeline_start)
        width = self.time_to_x(clip.timeline_duration)
        y = 20
        height = self.TRACK_HEIGHT
        
        color = QColor(70, 130, 180) if clip.id != self.selected_clip_id else QColor(100, 160, 210)
        
        painter.setBrush(QBrush(color))
        painter.setPen(QPen(QColor(200, 200, 200), 1))
        painter.drawRoundedRect(x, y, width, height, 5, 5)
        
        pen = QPen(QColor(255, 255, 255))
        painter.setPen(pen)
        font = QFont()
        font.setPointSize(9)
        painter.setFont(font)
        
        import os
        filename = os.path.basename(clip.source_path)
        if len(filename) > 20:
            filename = filename[:17] + "..."
        painter.drawText(x + 5, y + 15, filename)
        
        duration_str = f"{clip.timeline_duration:.1f}s"
        painter.drawText(x + 5, y + height - 8, duration_str)
        
        if clip.effects.get("crop"):
            painter.drawText(x + width - 30, y + 15, "[C]")
        if clip.speed != 1.0:
            painter.drawText(x + width - 45, y + 30, f"{clip.speed}x")
        if clip.effects.get("rotate", 0) != 0:
            painter.drawText(x + width - 30, y + 30, f"R{clip.effects['rotate']}")

    def _draw_playhead(self, painter: QPainter):
        x = self.time_to_x(self.playhead_position)
        
        pen = QPen(QColor(255, 200, 0), 2)
        painter.setPen(pen)
        painter.drawLine(x, 0, x, self.height())
        
        painter.setBrush(QBrush(QColor(255, 200, 0)))
        points = [
            QPointF(x - 8, 0),
            QPointF(x + 8, 0),
            QPointF(x, 12)
        ]
        painter.drawPolygon(*[QPointF(p.x(), p.y()) for p in points])

    def mousePressEvent(self, event):
        x = event.position().x()
        y = event.position().y()
        time = self.x_to_time(x)
        
        if y < 20:
            self._dragging_playhead = True
            self._update_playhead(x)
            return
        
        clicked_clip = self._get_clip_at_position(x, y)
        if clicked_clip:
            if event.button() == Qt.MouseButton.LeftButton:
                trim_edge = self._get_trim_edge(clicked_clip, x)
                if trim_edge:
                    self._dragging_trim = trim_edge
                    self._drag_clip_start_time = time
                    if trim_edge == "start":
                        self._drag_original_value = clicked_clip.source_start
                    else:
                        self._drag_original_value = clicked_clip.source_end
                else:
                    self._dragging_clip = True
                    self._drag_start_x = x
                    self._drag_clip_start_time = clicked_clip.timeline_start
                
                self.selected_clip_id = clicked_clip.id
                if hasattr(self, 'clip_selected') and self.clip_selected:
                    self.clip_selected(clicked_clip)
                self.update()
        else:
            self.selected_clip_id = None
            self.update()

    def mouseMoveEvent(self, event):
        x = event.position().x()
        
        if self._dragging_playhead:
            self._update_playhead(x)
        elif self._dragging_trim and self.selected_clip_id:
            clip = self._get_clip_by_id(self.selected_clip_id)
            if clip:
                time = self.x_to_time(x)
                if hasattr(self, 'clip_trimmed') and self.clip_trimmed:
                    self.clip_trimmed(clip, self._dragging_trim, time)
        elif self._dragging_clip and self.selected_clip_id:
            clip = self._get_clip_by_id(self.selected_clip_id)
            if clip:
                delta_x = x - self._drag_start_x
                delta_time = delta_x / self.pixels_per_second
                new_start = max(0, self._drag_clip_start_time + delta_time)
                if hasattr(self, 'clip_moved') and self.clip_moved:
                    self.clip_moved(clip, new_start)

    def mouseReleaseEvent(self, event):
        self._dragging_playhead = False
        self._dragging_clip = False
        self._dragging_trim = None

    def mouseDoubleClickEvent(self, event):
        x = event.position().x()
        time = self.x_to_time(x)
        
        clip = self._get_clip_at_position(x, event.position().y())
        if clip and hasattr(self, 'clip_double_clicked') and self.clip_double_clicked:
            self.clip_double_clicked(clip)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self.zoom_in()
            else:
                self.zoom_out()
        else:
            super().wheelEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete:
            if self.selected_clip_id:
                clip = self._get_clip_by_id(self.selected_clip_id)
                if clip and hasattr(self, 'clip_deleted') and self.clip_deleted:
                    self.clip_deleted(clip)
        elif event.key() == Qt.Key.Key_S:
            if self.selected_clip_id:
                clip = self._get_clip_by_id(self.selected_clip_id)
                if clip and hasattr(self, 'clip_split') and self.clip_split:
                    self.clip_split(clip, self.playhead_position)

    def _update_playhead(self, x: int):
        self.playhead_position = max(0, self.x_to_time(x))
        self.update()
        if hasattr(self, 'playhead_moved') and self.playhead_moved:
            self.playhead_moved(self.playhead_position)

    def _get_clip_at_position(self, x: int, y: int) -> Optional[Clip]:
        time = self.x_to_time(x)
        return self.get_clip_at_time(time)

    def _get_clip_by_id(self, clip_id: str) -> Optional[Clip]:
        for clip in self.clips:
            if clip.id == clip_id:
                return clip
        return None

    def _get_trim_edge(self, clip: Clip, x: int) -> Optional[str]:
        clip_x = self.time_to_x(clip.timeline_start)
        clip_width = self.time_to_x(clip.timeline_duration)
        
        edge_threshold = 10
        if abs(x - clip_x) < edge_threshold:
            return "start"
        elif abs(x - (clip_x + clip_width)) < edge_threshold:
            return "end"
        return None

    def _show_context_menu(self, pos):
        clip = self._get_clip_at_position(pos.x(), pos.y())
        if clip:
            menu = QMenu(self)
            delete_action = menu.addAction("Delete")
            delete_action.triggered.connect(lambda: self._delete_clip(clip))
            split_action = menu.addAction("Split at Playhead")
            split_action.triggered.connect(lambda: self._split_clip(clip))
            menu.exec(self.mapToGlobal(pos))

    def _delete_clip(self, clip: Clip):
        if hasattr(self, 'clip_deleted') and self.clip_deleted:
            self.clip_deleted(clip)

    def _split_clip(self, clip: Clip):
        if hasattr(self, 'clip_split') and self.clip_split:
            self.clip_split(clip, self.playhead_position)

    def cache_thumbnail(self, clip_id: str, time: float, image: QImage):
        key = f"{clip_id}_{time}"
        if len(self.thumbnail_cache) >= self.max_thumbnails:
            self.thumbnail_cache.popitem(last=False)
        self.thumbnail_cache[key] = image
