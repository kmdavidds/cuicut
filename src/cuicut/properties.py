from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDoubleSpinBox, QSpinBox, QCheckBox, QComboBox, QGroupBox, QFormLayout
from cuicut.models import Clip, CropRect
from typing import Optional, Callable


class PropertiesPanel(QWidget):
    crop_changed = None
    speed_changed = None
    rotate_changed = None
    flip_h_changed = None
    flip_v_changed = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_clip: Optional[Clip] = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        
        self.clip_label = QLabel("No clip selected")
        self.clip_label.setStyleSheet("font-weight: bold; padding: 5px;")
        layout.addWidget(self.clip_label)
        
        self._setup_crop_group(layout)
        self._setup_speed_group(layout)
        self._setup_transform_group(layout)
        self._setup_info_group(layout)
        
        layout.addStretch()

    def _setup_crop_group(self, layout: QVBoxLayout):
        crop_group = QGroupBox("Crop")
        crop_layout = QFormLayout()
        
        self.crop_x = QSpinBox()
        self.crop_x.setRange(0, 100)
        self.crop_x.setSuffix("%")
        self.crop_x.setValue(0)
        self.crop_x.valueChanged.connect(self._on_crop_changed)
        crop_layout.addRow("X:", self.crop_x)
        
        self.crop_y = QSpinBox()
        self.crop_y.setRange(0, 100)
        self.crop_y.setSuffix("%")
        self.crop_y.setValue(0)
        self.crop_y.valueChanged.connect(self._on_crop_changed)
        crop_layout.addRow("Y:", self.crop_y)
        
        self.crop_w = QSpinBox()
        self.crop_w.setRange(1, 100)
        self.crop_w.setSuffix("%")
        self.crop_w.setValue(100)
        self.crop_w.valueChanged.connect(self._on_crop_changed)
        crop_layout.addRow("Width:", self.crop_w)
        
        self.crop_h = QSpinBox()
        self.crop_h.setRange(1, 100)
        self.crop_h.setSuffix("%")
        self.crop_h.setValue(100)
        self.crop_h.valueChanged.connect(self._on_crop_changed)
        crop_layout.addRow("Height:", self.crop_h)
        
        self.clear_crop_btn = QPushButton("Clear Crop")
        self.clear_crop_btn.clicked.connect(self._clear_crop)
        crop_layout.addRow(self.clear_crop_btn)
        
        crop_group.setLayout(crop_layout)
        layout.addWidget(crop_group)

    def _setup_speed_group(self, layout: QVBoxLayout):
        speed_group = QGroupBox("Speed")
        speed_layout = QFormLayout()
        
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.25, 4.0)
        self.speed_spin.setSingleStep(0.25)
        self.speed_spin.setValue(1.0)
        self.speed_spin.setSuffix("x")
        self.speed_spin.valueChanged.connect(self._on_speed_changed)
        speed_layout.addRow("Speed:", self.speed_spin)
        
        speed_group.setLayout(speed_layout)
        layout.addWidget(speed_group)

    def _setup_transform_group(self, layout: QVBoxLayout):
        transform_group = QGroupBox("Transform")
        transform_layout = QFormLayout()
        
        self.rotate_combo = QComboBox()
        self.rotate_combo.addItems(["0°", "90° CW", "180°", "90° CCW"])
        self.rotate_combo.currentIndexChanged.connect(self._on_rotate_changed)
        transform_layout.addRow("Rotate:", self.rotate_combo)
        
        self.flip_h_check = QCheckBox("Horizontal")
        self.flip_h_check.stateChanged.connect(self._on_flip_h_changed)
        transform_layout.addRow("Flip:", self.flip_h_check)
        
        self.flip_v_check = QCheckBox("Vertical")
        self.flip_v_check.stateChanged.connect(self._on_flip_v_changed)
        transform_layout.addRow("", self.flip_v_check)
        
        transform_group.setLayout(transform_layout)
        layout.addWidget(transform_group)

    def _setup_info_group(self, layout: QVBoxLayout):
        info_group = QGroupBox("Clip Info")
        info_layout = QFormLayout()
        
        self.duration_label = QLabel("--")
        info_layout.addRow("Duration:", self.duration_label)
        
        self.resolution_label = QLabel("--")
        info_layout.addRow("Resolution:", self.resolution_label)
        
        self.fps_label = QLabel("--")
        info_layout.addRow("FPS:", self.fps_label)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)

    def set_clip(self, clip: Optional[Clip]):
        self.current_clip = clip
        self._update_ui()
        
        if clip:
            import os
            self.clip_label.setText(os.path.basename(clip.source_path))
        else:
            self.clip_label.setText("No clip selected")

    def _update_ui(self):
        if not self.current_clip:
            self.crop_x.setValue(0)
            self.crop_y.setValue(0)
            self.crop_w.setValue(100)
            self.crop_h.setValue(100)
            self.speed_spin.setValue(1.0)
            self.rotate_combo.setCurrentIndex(0)
            self.flip_h_check.setChecked(False)
            self.flip_v_check.setChecked(False)
            self.duration_label.setText("--")
            self.resolution_label.setText("--")
            self.fps_label.setText("--")
            return
        
        clip = self.current_clip
        
        crop = clip.effects.get("crop")
        if crop:
            self.crop_x.setValue(crop.x)
            self.crop_y.setValue(crop.y)
            self.crop_w.setValue(crop.w)
            self.crop_h.setValue(crop.h)
        else:
            self.crop_x.setValue(0)
            self.crop_y.setValue(0)
            self.crop_w.setValue(100)
            self.crop_h.setValue(100)
        
        self.speed_spin.setValue(clip.speed)
        
        rotate = clip.effects.get("rotate", 0)
        index = {0: 0, 90: 1, 180: 2, 270: 3}.get(rotate, 0)
        self.rotate_combo.setCurrentIndex(index)
        
        self.flip_h_check.setChecked(clip.effects.get("flip_h", False))
        self.flip_v_check.setChecked(clip.effects.get("flip_v", False))
        
        self.duration_label.setText(f"{clip.timeline_duration:.2f}s")
        self.resolution_label.setText(f"{clip.width}x{clip.height}")
        self.fps_label.setText(f"{clip.fps:.2f}")

    def _on_crop_changed(self):
        if not self.current_clip:
            return
        
        crop = CropRect(
            x=self.crop_x.value(),
            y=self.crop_y.value(),
            w=self.crop_w.value(),
            h=self.crop_h.value()
        )
        
        if crop.x == 0 and crop.y == 0 and crop.w == 100 and crop.h == 100:
            crop = None
        
        if hasattr(self, 'crop_changed') and self.crop_changed:
            self.crop_changed(self.current_clip, crop)

    def _clear_crop(self):
        self.crop_x.setValue(0)
        self.crop_y.setValue(0)
        self.crop_w.setValue(100)
        self.crop_h.setValue(100)
        self._on_crop_changed()

    def _on_speed_changed(self, value: float):
        if not self.current_clip:
            return
        if hasattr(self, 'speed_changed') and self.speed_changed:
            self.speed_changed(self.current_clip, value)

    def _on_rotate_changed(self, index: int):
        if not self.current_clip:
            return
        degrees = [0, 90, 180, 270][index]
        if hasattr(self, 'rotate_changed') and self.rotate_changed:
            self.rotate_changed(self.current_clip, degrees)

    def _on_flip_h_changed(self, state: int):
        if not self.current_clip:
            return
        if hasattr(self, 'flip_h_changed') and self.flip_h_changed:
            self.flip_h_changed(self.current_clip, state == Qt.CheckState.Checked.value)

    def _on_flip_v_changed(self, state: int):
        if not self.current_clip:
            return
        if hasattr(self, 'flip_v_changed') and self.flip_v_changed:
            self.flip_v_changed(self.current_clip, state == Qt.CheckState.Checked.value)
