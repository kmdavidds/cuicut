from PyQt6.QtCore import Qt, QSettings
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QDoubleSpinBox, QPushButton, QProgressBar, QGroupBox, QFormLayout, QCheckBox, QFileDialog, QMessageBox
from cuicut.models import Project
from cuicut.ffmpeg_builder import FFmpegCommandBuilder
from cuicut.workers import ExportWorker
import os
import tempfile


class ExportDialog(QDialog):
    def __init__(self, project: Project, ffmpeg_path: str = "ffmpeg", parent=None):
        super().__init__(parent)
        self.project = project
        self.ffmpeg_path = ffmpeg_path
        self.builder = FFmpegCommandBuilder(ffmpeg_path)
        self.worker = None
        self.output_path = ""
        
        self.setWindowTitle("Export Video")
        self.setMinimumWidth(400)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        self._setup_format_group(layout)
        self._setup_options_group(layout)
        self._setup_progress_group(layout)
        
        btn_layout = QHBoxLayout()
        self.export_btn = QPushButton("Export")
        self.export_btn.clicked.connect(self._start_export)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.export_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

    def _setup_format_group(self, layout: QVBoxLayout):
        format_group = QGroupBox("Output")
        format_layout = QFormLayout()
        
        self.output_btn = QPushButton("Choose Output File...")
        self.output_btn.clicked.connect(self._choose_output)
        format_layout.addRow("File:", self.output_btn)
        
        self.format_combo = QComboBox()
        self.format_combo.addItems(["MP4 (H.264)", "WebM (VP9)", "MOV (H.264)", "AVI"])
        format_layout.addRow("Format:", self.format_combo)
        
        format_group.setLayout(format_layout)
        layout.addWidget(format_group)

    def _setup_options_group(self, layout: QVBoxLayout):
        options_group = QGroupBox("Options")
        options_layout = QFormLayout()
        
        self.lossless_check = QCheckBox("Lossless (stream copy)")
        self.lossless_check.setToolTip("Fast export without re-encoding. Only works with simple cuts, no effects.")
        self.lossless_check.stateChanged.connect(self._update_lossless_option)
        options_layout.addRow(self.lossless_check)
        
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["High", "Medium", "Low"])
        self.quality_combo.setCurrentIndex(0)
        options_layout.addRow("Quality:", self.quality_combo)
        
        options_group.setLayout(options_layout)
        layout.addWidget(options_group)
        
        self._check_lossless_possible()

    def _setup_progress_group(self, layout: QVBoxLayout):
        progress_group = QGroupBox("Progress")
        progress_layout = QVBoxLayout()
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("Ready")
        progress_layout.addWidget(self.status_label)
        
        progress_group.setLayout(progress_layout)
        layout.addWidget(progress_group)

    def _choose_output(self):
        default_name = self.project.name if self.project.name else "output"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Video",
            default_name,
            "MP4 Files (*.mp4);;WebM Files (*.webm);;MOV Files (*.mov);;AVI Files (*.avi)"
        )
        if file_path:
            self.output_path = file_path
            self.output_btn.setText(os.path.basename(file_path))

    def _check_lossless_possible(self):
        can_lossless = self.builder.can_export_lossless(self.project)
        self.lossless_check.setEnabled(can_lossless)
        if not can_lossless:
            self.lossless_check.setChecked(False)
            self.lossless_check.setToolTip("Lossless export not available: clips have effects or different codecs")

    def _update_lossless_option(self, state: int):
        is_lossless = state == Qt.CheckState.Checked.value
        self.quality_combo.setEnabled(not is_lossless)
        self.format_combo.setEnabled(not is_lossless)

    def _start_export(self):
        if not self.output_path:
            QMessageBox.warning(self, "Error", "Please choose an output file")
            return
        
        if not self.project.clips:
            QMessageBox.warning(self, "Error", "No clips to export")
            return
        
        self.export_btn.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("Starting export...")
        
        self.worker = ExportWorker(self.ffmpeg_path)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        
        if self.lossless_check.isChecked():
            concat_file, _ = self.builder.build_concat_file(self.project)
            self.worker.run_lossless(concat_file, self.output_path)
        else:
            filter_complex, inputs, total_duration = self.builder.build_filter_complex(self.project)
            self.worker.run_reencode(filter_complex, inputs, self.output_path, total_duration)

    def _on_progress(self, percent: float, status: str):
        self.progress_bar.setValue(int(percent))
        self.status_label.setText(status)

    def _on_finished(self, success: bool, message: str):
        self.export_btn.setEnabled(True)
        if success:
            self.status_label.setText("Export completed!")
            QMessageBox.information(self, "Export", f"Video exported successfully to:\n{self.output_path}")
            self.accept()
        else:
            self.status_label.setText("Export failed")
            QMessageBox.critical(self, "Export Error", f"Export failed:\n{message}")
