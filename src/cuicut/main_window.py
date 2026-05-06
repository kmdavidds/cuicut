from PyQt6.QtCore import Qt, QSettings, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QCloseEvent
from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QDockWidget, QFileDialog, QMessageBox, QMenu, QMenuBar, QToolBar, QLabel, QScrollArea, QApplication
from cuicut.models import Project, Clip
from cuicut.widgets import MediaBin, KeyboardShortcuts
from cuicut.preview import PreviewWidget
from cuicut.timeline import TimelineWidget
from cuicut.properties import PropertiesPanel
from cuicut.export_dialog import ExportDialog
from cuicut.commands import AddClipCommand, DeleteClipCommand, TrimClipCommand, MoveClipCommand, SplitClipCommand, ChangeSpeedCommand, ChangeCropCommand, ChangeEffectCommand
from cuicut.workers import FileInfoWorker
from PyQt6.QtGui import QUndoStack
from PyQt6.QtCore import QThread
import os


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.project = Project()
        self.undo_stack = QUndoStack(self)
        self.current_project_path = ""
        self.selected_clip: Clip = None
        self.ffmpeg_path = self._find_ffmpeg()
        
        self._setup_ui()
        self._setup_menus()
        self._setup_toolbar()
        self._setup_shortcuts()
        self._setup_autosave()
        self._load_settings()
        
        self.setWindowTitle("CuiCut - Video Editor")
        self.setMinimumSize(1200, 700)

    def _find_ffmpeg(self) -> str:
        import shutil
        for path in ["ffmpeg", "ffmpeg.exe"]:
            if shutil.which(path):
                return path
        return "ffmpeg"

    def _setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        self.preview_widget = PreviewWidget()
        self.preview_widget.frame_changed = self._on_frame_changed
        self.preview_widget.in_point_set = self._on_in_point_set
        self.preview_widget.out_point_set = self._on_out_point_set
        left_layout.addWidget(self.preview_widget)
        
        self.mediabin = MediaBin()
        self.mediabin.file_dropped = self._import_file
        self.mediabin.file_added = self._import_file
        left_layout.addWidget(self.mediabin)
        
        splitter.addWidget(left_widget)
        
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        timeline_container = QScrollArea()
        timeline_container.setWidgetResizable(True)
        timeline_container.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        timeline_container.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        self.timeline_widget = TimelineWidget()
        self.timeline_widget.clip_selected = self._on_clip_selected
        self.timeline_widget.clip_deleted = self._on_clip_deleted
        self.timeline_widget.clip_split = self._on_clip_split
        self.timeline_widget.playhead_moved = self._on_playhead_moved
        self.timeline_widget.clip_trimmed = self._on_clip_trimmed
        timeline_container.setWidget(self.timeline_widget)
        
        right_layout.addWidget(timeline_container)
        splitter.addWidget(right_widget)
        
        splitter.setSizes([400, 800])
        main_layout.addWidget(splitter)
        
        self.properties_dock = QDockWidget("Properties", self)
        self.properties_panel = PropertiesPanel()
        self.properties_panel.crop_changed = self._on_crop_changed
        self.properties_panel.speed_changed = self._on_speed_changed
        self.properties_panel.rotate_changed = self._on_rotate_changed
        self.properties_panel.flip_h_changed = self._on_flip_h_changed
        self.properties_panel.flip_v_changed = self._on_flip_v_changed
        self.properties_dock.setWidget(self.properties_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.properties_dock)
        
        self.status_label = QLabel("Ready")
        self.statusBar().addWidget(self.status_label)

    def _setup_menus(self):
        menubar = self.menuBar()
        
        file_menu = menubar.addMenu("File")
        
        new_action = QAction("New Project", self)
        new_action.setShortcut(QKeySequence.StandardKey.New)
        new_action.triggered.connect(self._new_project)
        file_menu.addAction(new_action)
        
        open_action = QAction("Open Project...", self)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        open_action.triggered.connect(self._open_project)
        file_menu.addAction(open_action)
        
        save_action = QAction("Save Project", self)
        save_action.setShortcut(QKeySequence.StandardKey.Save)
        save_action.triggered.connect(self._save_project)
        file_menu.addAction(save_action)
        
        save_as_action = QAction("Save Project As...", self)
        save_as_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        save_as_action.triggered.connect(self._save_project_as)
        file_menu.addAction(save_as_action)
        
        file_menu.addSeparator()
        
        export_action = QAction("Export Video...", self)
        export_action.setShortcut(QKeySequence("Ctrl+E"))
        export_action.triggered.connect(self._export_video)
        file_menu.addAction(export_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("Exit", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        edit_menu = menubar.addMenu("Edit")
        
        undo_action = self.undo_stack.createUndoAction(self, "Undo")
        undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        edit_menu.addAction(undo_action)
        
        redo_action = self.undo_stack.createRedoAction(self, "Redo")
        redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        edit_menu.addAction(redo_action)
        
        edit_menu.addSeparator()
        
        delete_action = QAction("Delete Selected", self)
        delete_action.setShortcut(QKeySequence.StandardKey.Delete)
        delete_action.triggered.connect(self._delete_selected_clip)
        edit_menu.addAction(delete_action)
        
        split_action = QAction("Split at Playhead", self)
        split_action.setShortcut(QKeySequence("S"))
        split_action.triggered.connect(self._split_at_playhead)
        edit_menu.addAction(split_action)
        
        edit_menu.addSeparator()
        
        mark_in_action = QAction("Mark In", self)
        mark_in_action.setShortcut(QKeySequence("I"))
        mark_in_action.triggered.connect(self._mark_in)
        edit_menu.addAction(mark_in_action)
        
        mark_out_action = QAction("Mark Out", self)
        mark_out_action.setShortcut(QKeySequence("O"))
        mark_out_action.triggered.connect(self._mark_out)
        edit_menu.addAction(mark_out_action)
        
        view_menu = menubar.addMenu("View")
        
        toggle_media_bin = QAction("Media Bin", self)
        toggle_media_bin.setCheckable(True)
        toggle_media_bin.setChecked(True)
        toggle_media_bin.triggered.connect(lambda: self.mediabin.setVisible(toggle_media_bin.isChecked()))
        view_menu.addAction(toggle_media_bin)
        
        toggle_properties = QAction("Properties", self)
        toggle_properties.setCheckable(True)
        toggle_properties.setChecked(True)
        toggle_properties.triggered.connect(lambda: self.properties_dock.setVisible(toggle_properties.isChecked()))
        view_menu.addAction(toggle_properties)
        
        view_menu.addSeparator()
        
        zoom_in_action = QAction("Zoom In Timeline", self)
        zoom_in_action.setShortcut(QKeySequence.StandardKey.ZoomIn)
        zoom_in_action.triggered.connect(self.timeline_widget.zoom_in)
        view_menu.addAction(zoom_in_action)
        
        zoom_out_action = QAction("Zoom Out Timeline", self)
        zoom_out_action.setShortcut(QKeySequence.StandardKey.ZoomOut)
        zoom_out_action.triggered.connect(self.timeline_widget.zoom_out)
        view_menu.addAction(zoom_out_action)
        
        help_menu = menubar.addMenu("Help")
        
        shortcuts_action = QAction("Keyboard Shortcuts", self)
        shortcuts_action.setShortcut(QKeySequence("?"))
        shortcuts_action.triggered.connect(self._show_shortcuts)
        help_menu.addAction(shortcuts_action)
        
        about_action = QAction("About CuiCut", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _setup_toolbar(self):
        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)
        
        toolbar.addAction("Import", self._import_files)
        toolbar.addSeparator()
        toolbar.addAction("Play/Pause", self._toggle_playback)
        toolbar.addAction("Split", self._split_at_playhead)
        toolbar.addSeparator()
        toolbar.addAction("Undo", self.undo_stack.undo)
        toolbar.addAction("Redo", self.undo_stack.redo)
        toolbar.addSeparator()
        toolbar.addAction("Export", self._export_video)

    def _setup_shortcuts(self):
        self.shortcuts = KeyboardShortcuts(self)
        
        self.shortcuts.set_callback("space", self._toggle_playback)
        self.shortcuts.set_callback("i", self._mark_in)
        self.shortcuts.set_callback("o", self._mark_out)
        self.shortcuts.set_callback("s", self._split_at_playhead)
        self.shortcuts.set_callback("delete", self._delete_selected_clip)
        self.shortcuts.set_callback("left", self._step_backward)
        self.shortcuts.set_callback("right", self._step_forward)
        self.shortcuts.set_callback("ctrl+s", self._save_project)
        self.shortcuts.set_callback("ctrl+o", self._open_project)
        self.shortcuts.set_callback("ctrl+shift+s", self._save_project_as)

    def _setup_autosave(self):
        self.autosave_timer = QTimer(self)
        self.autosave_timer.timeout.connect(self._autosave)
        self.autosave_timer.start(30000)
        
        self.autosave_path = os.path.join(os.path.expanduser("~"), ".cuicut", "autosave.qcp")
        os.makedirs(os.path.dirname(self.autosave_path), exist_ok=True)

    def _load_settings(self):
        settings = QSettings("CuiCut", "CuiCut")
        geometry = settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        state = settings.value("windowState")
        if state:
            self.restoreState(state)

    def _save_settings(self):
        settings = QSettings("CuiCut", "CuiCut")
        settings.setValue("geometry", self.saveGeometry())
        settings.setValue("windowState", self.saveState())

    def _import_file(self, file_path: str):
        self.status_label.setText(f"Importing {os.path.basename(file_path)}...")
        
        self.file_info_worker = FileInfoWorker(file_path, self.ffmpeg_path)
        self.file_info_thread = QThread()
        self.file_info_worker.moveToThread(self.file_info_thread)
        self.file_info_thread.started.connect(self.file_info_worker.run)
        self.file_info_worker.finished.connect(self._on_file_info_ready)
        self.file_info_worker.finished.connect(self.file_info_thread.quit)
        self.file_info_thread.start()
        
        self.mediabin.add_file(file_path)

    def _on_file_info_ready(self, info: dict):
        sender = self.sender()
        file_path = sender.file_path
        
        clip = Clip(
            source_path=file_path,
            source_start=0.0,
            source_end=info["duration"],
            timeline_start=self.project.get_total_duration() if hasattr(self.project, 'get_total_duration') else 0.0,
            track=0,
            duration=info["duration"],
            width=info["width"],
            height=info["height"],
            fps=info["fps"],
            has_audio=info["has_audio"]
        )
        
        if hasattr(self.project, 'clips') and self.project.clips:
            last_clip = self.project.clips[-1]
            clip.timeline_start = last_clip.timeline_start + last_clip.timeline_duration
        else:
            clip.timeline_start = 0.0
        
        command = AddClipCommand(self.project, clip)
        self.undo_stack.push(command)
        
        self.timeline_widget.set_clips(self.project.clips)
        self.status_label.setText(f"Added {os.path.basename(file_path)}")

    def _import_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Import Media Files",
            "",
            "Video Files (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.wmv *.flv);;All Files (*)"
        )
        for file_path in files:
            self._import_file(file_path)

    def _on_clip_selected(self, clip: Clip):
        self.selected_clip = clip
        self.properties_panel.set_clip(clip)
        self.preview_widget.set_clip(clip)
        self.status_label.setText(f"Selected: {os.path.basename(clip.source_path)}")

    def _on_clip_deleted(self, clip: Clip):
        command = DeleteClipCommand(self.project, clip.id)
        self.undo_stack.push(command)
        self.timeline_widget.set_clips(self.project.clips)
        if self.selected_clip and self.selected_clip.id == clip.id:
            self.selected_clip = None
            self.properties_panel.set_clip(None)
        self.status_label.setText(f"Deleted clip")

    def _on_clip_split(self, clip: Clip, time: float):
        relative_time = time - clip.timeline_start + clip.source_start
        if clip.source_start < relative_time < clip.source_end:
            command = SplitClipCommand(self.project, clip.id, relative_time)
            self.undo_stack.push(command)
            self.timeline_widget.set_clips(self.project.clips)
            self.status_label.setText("Clip split")

    def _on_clip_trimmed(self, clip: Clip, edge: str, time: float):
        if edge == "start":
            new_start = max(0, time - clip.timeline_start + clip.source_start)
            command = TrimClipCommand(clip, new_start, clip.source_end)
        else:
            new_end = min(clip.duration, time - clip.timeline_start + clip.source_start)
            command = TrimClipCommand(clip, clip.source_start, new_end)
        self.undo_stack.push(command)
        self.timeline_widget.update()

    def _on_playhead_moved(self, time: float):
        self.preview_widget.seek(time)

    def _on_frame_changed(self, time: float):
        pass

    def _on_in_point_set(self, clip: Clip, time: float):
        if self.selected_clip and self.selected_clip.id == clip.id:
            relative_time = time
            if 0 <= relative_time < clip.source_end:
                command = TrimClipCommand(clip, relative_time, clip.source_end)
                self.undo_stack.push(command)
                self.timeline_widget.update()
                self.status_label.setText(f"In point set at {time:.2f}s")

    def _on_out_point_set(self, clip: Clip, time: float):
        if self.selected_clip and self.selected_clip.id == clip.id:
            relative_time = time
            if relative_time > clip.source_start:
                command = TrimClipCommand(clip, clip.source_start, relative_time)
                self.undo_stack.push(command)
                self.timeline_widget.update()
                self.status_label.setText(f"Out point set at {time:.2f}s")

    def _on_crop_changed(self, clip: Clip, crop):
        command = ChangeCropCommand(clip, crop)
        self.undo_stack.push(command)

    def _on_speed_changed(self, clip: Clip, speed: float):
        command = ChangeSpeedCommand(clip, speed)
        self.undo_stack.push(command)
        self.timeline_widget.update()

    def _on_rotate_changed(self, clip: Clip, degrees: int):
        command = ChangeEffectCommand(clip, "rotate", degrees)
        self.undo_stack.push(command)

    def _on_flip_h_changed(self, clip: Clip, flip: bool):
        command = ChangeEffectCommand(clip, "flip_h", flip)
        self.undo_stack.push(command)

    def _on_flip_v_changed(self, clip: Clip, flip: bool):
        command = ChangeEffectCommand(clip, "flip_v", flip)
        self.undo_stack.push(command)

    def _toggle_playback(self):
        self.preview_widget._toggle_play()

    def _step_forward(self):
        self.preview_widget._step_forward()

    def _step_backward(self):
        self.preview_widget._step_backward()

    def _mark_in(self):
        if self.selected_clip:
            time = self.preview_widget.get_position()
            command = TrimClipCommand(self.selected_clip, time, self.selected_clip.source_end)
            self.undo_stack.push(command)
            self.timeline_widget.update()
            self.status_label.setText(f"Mark in at {time:.2f}s")

    def _mark_out(self):
        if self.selected_clip:
            time = self.preview_widget.get_position()
            command = TrimClipCommand(self.selected_clip, self.selected_clip.source_start, time)
            self.undo_stack.push(command)
            self.timeline_widget.update()
            self.status_label.setText(f"Mark out at {time:.2f}s")

    def _delete_selected_clip(self):
        if self.selected_clip:
            self._on_clip_deleted(self.selected_clip)

    def _split_at_playhead(self):
        if self.selected_clip:
            time = self.timeline_widget.playhead_position
            self._on_clip_split(self.selected_clip, time)

    def _new_project(self):
        reply = QMessageBox.question(
            self,
            "New Project",
            "Create a new project? Unsaved changes will be lost.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.project = Project()
            self.undo_stack.clear()
            self.current_project_path = ""
            self.timeline_widget.set_clips([])
            self.mediabin.clear()
            self.properties_panel.set_clip(None)
            self.selected_clip = None
            self.setWindowTitle("CuiCut - Video Editor")
            self.status_label.setText("New project created")

    def _open_project(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Project",
            "",
            "CuiCut Project (*.qcp);;All Files (*)"
        )
        if file_path:
            try:
                self.project = Project.from_json(file_path)
                self.current_project_path = file_path
                self.undo_stack.clear()
                self.timeline_widget.set_clips(self.project.clips)
                self.mediabin.clear()
                for clip in self.project.clips:
                    self.mediabin.add_file(clip.source_path)
                self.setWindowTitle(f"CuiCut - {os.path.basename(file_path)}")
                self.status_label.setText(f"Opened {os.path.basename(file_path)}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to open project:\n{str(e)}")

    def _save_project(self):
        if self.current_project_path:
            self.project.to_json(self.current_project_path)
            self.status_label.setText(f"Saved to {os.path.basename(self.current_project_path)}")
        else:
            self._save_project_as()

    def _save_project_as(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Project",
            self.project.name,
            "CuiCut Project (*.qcp)"
        )
        if file_path:
            if not file_path.endswith(".qcp"):
                file_path += ".qcp"
            self.current_project_path = file_path
            self.project.name = os.path.basename(file_path)
            self.project.to_json(file_path)
            self.setWindowTitle(f"CuiCut - {os.path.basename(file_path)}")
            self.status_label.setText(f"Saved to {os.path.basename(file_path)}")

    def _autosave(self):
        if self.project.clips:
            try:
                self.project.to_json(self.autosave_path)
            except Exception:
                pass

    def _export_video(self):
        if not self.project.clips:
            QMessageBox.warning(self, "Export", "No clips to export")
            return
        dialog = ExportDialog(self.project, self.ffmpeg_path, self)
        dialog.exec()

    def _show_shortcuts(self):
        shortcuts = self.shortcuts.get_all_shortcuts()
        msg = "Keyboard Shortcuts:\n\n"
        for key, desc in shortcuts.items():
            msg += f"{key.upper()}: {desc}\n"
        QMessageBox.information(self, "Keyboard Shortcuts", msg)

    def _show_about(self):
        QMessageBox.about(
            self,
            "About CuiCut",
            "CuiCut v0.1.0\n\nA minimal, fast-to-use desktop video editor.\n\nFeatures:\n- Non-destructive editing\n- Cut, trim, crop, speed change\n- Lossless export when possible\n- Simple, functional UI"
        )

    def closeEvent(self, event: QCloseEvent):
        reply = QMessageBox.question(
            self,
            "Quit",
            "Save changes before quitting?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel
        )
        
        if reply == QMessageBox.StandardButton.Save:
            self._save_project()
            self._save_settings()
            event.accept()
        elif reply == QMessageBox.StandardButton.Discard:
            self._save_settings()
            event.accept()
        else:
            event.ignore()
