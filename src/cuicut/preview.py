from PyQt6.QtCore import Qt, QUrl, QTimer
from PyQt6.QtGui import QImage, QPen, QColor, QPainter, QMouseEvent, QPen, QPixmap
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QStyle
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QVideoWidget
from cuicut.models import Clip
from typing import Optional, Callable
import os


class PreviewWidget(QWidget):
    frame_changed = None
    in_point_set = None
    out_point_set = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_clip: Optional[Clip] = None
        self.in_point: Optional[float] = None
        self.out_point: Optional[float] = None
        self.is_drawing_crop = False
        self.crop_rect = None
        self.crop_start = None
        
        self._setup_ui()
        self._setup_player()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.video_container = QWidget()
        video_layout = QVBoxLayout(self.video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        
        self.video_widget = QVideoWidget()
        self.video_widget.setMinimumSize(320, 180)
        self.video_widget.setStyleSheet("background-color: black;")
        video_layout.addWidget(self.video_widget)
        
        self.frame_overlay = QLabel(self.video_widget)
        self.frame_overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.frame_overlay.setStyleSheet("background-color: transparent;")
        self.frame_overlay.hide()
        
        self.crop_overlay = CropOverlayWidget(self.video_widget)
        self.crop_overlay.crop_changed = self._on_crop_changed
        self.crop_overlay.hide()
        
        layout.addWidget(self.video_container)
        
        self._setup_controls(layout)

    def _setup_controls(self, layout: QVBoxLayout):
        controls_layout = QHBoxLayout()
        
        self.play_btn = QPushButton()
        self.play_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.play_btn.clicked.connect(self._toggle_play)
        controls_layout.addWidget(self.play_btn)
        
        self.step_back_btn = QPushButton("⏮")
        self.step_back_btn.clicked.connect(self._step_backward)
        controls_layout.addWidget(self.step_back_btn)
        
        self.step_forward_btn = QPushButton("⏭")
        self.step_forward_btn.clicked.connect(self._step_forward)
        controls_layout.addWidget(self.step_forward_btn)
        
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 0)
        self.position_slider.sliderMoved.connect(self._seek)
        controls_layout.addWidget(self.position_slider)
        
        self.time_label = QLabel("00:00 / 00:00")
        controls_layout.addWidget(self.time_label)
        
        layout.addLayout(controls_layout)
        
        btn_layout = QHBoxLayout()
        
        self.mark_in_btn = QPushButton("Mark In [I]")
        self.mark_in_btn.clicked.connect(self._set_in_point)
        btn_layout.addWidget(self.mark_in_btn)
        
        self.mark_out_btn = QPushButton("Mark Out [O]")
        self.mark_out_btn.clicked.connect(self._set_out_point)
        btn_layout.addWidget(self.mark_out_btn)
        
        layout.addLayout(btn_layout)

    def _setup_player(self):
        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setVideoOutput(self.video_widget)
        self.player.setAudioOutput(self.audio_output)
        
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.playbackStateChanged.connect(self._on_state_changed)

    def set_clip(self, clip: Clip):
        self.current_clip = clip
        if clip:
            self.player.setSource(QUrl.fromLocalFile(clip.source_path))
            self.player.pause()
        else:
            self.player.setSource(QUrl())

    def play(self):
        if self.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            self.player.play()

    def pause(self):
        self.player.pause()

    def stop(self):
        self.player.stop()

    def seek(self, position: float):
        self.player.setPosition(int(position * 1000))

    def get_position(self) -> float:
        return self.player.position() / 1000.0

    def _toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _step_forward(self):
        if self.current_clip:
            fps = self.current_clip.fps
            current = self.player.position()
            self.player.setPosition(current + int(1000 / fps))

    def _step_backward(self):
        if self.current_clip:
            fps = self.current_clip.fps
            current = self.player.position()
            self.player.setPosition(max(0, current - int(1000 / fps)))

    def _seek(self, position: int):
        self.player.setPosition(position)

    def _on_position_changed(self, position: int):
        self.position_slider.blockSignals(True)
        self.position_slider.setValue(position)
        self.position_slider.blockSignals(False)
        
        duration = self.player.duration()
        current_time = self._format_time(position / 1000.0)
        total_time = self._format_time(duration / 1000.0)
        self.time_label.setText(f"{current_time} / {total_time}")
        
        if hasattr(self, 'frame_changed') and self.frame_changed:
            self.frame_changed(position / 1000.0)

    def _on_duration_changed(self, duration: int):
        self.position_slider.setRange(0, duration)

    def _on_state_changed(self, state: QMediaPlayer.PlaybackState):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPause))
        else:
            self.play_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))

    def _format_time(self, seconds: float) -> str:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        frames = int((seconds % 1) * 30)
        return f"{mins:02d}:{secs:02d}:{frames:02d}"

    def _set_in_point(self):
        self.in_point = self.player.position() / 1000.0
        if hasattr(self, 'in_point_set') and self.in_point_set and self.current_clip:
            self.in_point_set(self.current_clip, self.in_point)

    def _set_out_point(self):
        self.out_point = self.player.position() / 1000.0
        if hasattr(self, 'out_point_set') and self.out_point_set and self.current_clip:
            self.out_point_set(self.current_clip, self.out_point)

    def show_crop_overlay(self, show: bool = True):
        self.crop_overlay.setVisible(show)
        if show:
            self.crop_overlay.setGeometry(self.video_widget.rect())

    def _on_crop_changed(self, rect):
        self.crop_rect = rect

    def set_frame_image(self, image: QImage):
        self.frame_overlay.setPixmap(QPixmap.fromImage(image))
        self.frame_overlay.setGeometry(self.video_widget.rect())
        self.frame_overlay.show()


class CropOverlayWidget(QWidget):
    crop_changed = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.drawing = False
        self.start_pos = None
        self.current_rect = None
        self.setStyleSheet("background-color: transparent;")

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drawing = True
            self.start_pos = event.position()
            self.current_rect = None

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.drawing and self.start_pos:
            end_pos = event.position()
            x = min(self.start_pos.x(), end_pos.x())
            y = min(self.start_pos.y(), end_pos.y())
            w = abs(end_pos.x() - self.start_pos.x())
            h = abs(end_pos.y() - self.start_pos.y())
            self.current_rect = (x, y, w, h)
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self.drawing:
            self.drawing = False
            if self.current_rect and hasattr(self, 'crop_changed') and self.crop_changed:
                self.crop_changed(self.current_rect)
            self.update()

    def paintEvent(self, event):
        if self.current_rect:
            painter = QPainter(self)
            painter.setPen(QPen(QColor(255, 0, 0), 2))
            painter.drawRect(*[int(v) for v in self.current_rect])

    def clear_crop(self):
        self.current_rect = None
        self.update()
