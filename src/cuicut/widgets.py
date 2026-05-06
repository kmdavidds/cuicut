from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QLabel, QPushButton, QFileDialog, QMessageBox
from cuicut.models import Clip, Project
from typing import Callable, Dict
import os


class KeyboardShortcuts:
    def __init__(self, parent: QWidget):
        self.parent = parent
        self.shortcuts: Dict[str, QShortcut] = {}
        self._setup_shortcuts()

    def _setup_shortcuts(self):
        shortcuts_config = {
            "space": ("Play/Pause", self._nop),
            "i": ("Mark In", self._nop),
            "o": ("Mark Out", self._nop),
            "e": ("Export Selection", self._nop),
            "s": ("Split Clip", self._nop),
            "delete": ("Delete Selected", self._nop),
            "ctrl+z": ("Undo", self._nop),
            "ctrl+y": ("Redo", self._nop),
            "ctrl+s": ("Save Project", self._nop),
            "ctrl+o": ("Open Project", self._nop),
            "left": ("Frame Step Back", self._nop),
            "right": ("Frame Step Forward", self._nop),
            "ctrl+shift+s": ("Save Project As", self._nop),
        }

        for key, (description, callback) in shortcuts_config.items():
            shortcut = QShortcut(QKeySequence(key), self.parent)
            shortcut.activated.connect(callback)
            self.shortcuts[key] = (shortcut, description, callback)

    def _nop(self):
        pass

    def set_callback(self, key: str, callback: Callable):
        if key in self.shortcuts:
            shortcut, description, _ = self.shortcuts[key]
            shortcut.activated.disconnect()
            shortcut.activated.connect(callback)
            self.shortcuts[key] = (shortcut, description, callback)

    def get_all_shortcuts(self) -> Dict[str, str]:
        return {key: desc for key, (_, desc, _) in self.shortcuts.items()}


class MediaBin(QWidget):
    file_dropped = None
    file_added = None

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.label = QLabel("Media Bin")
        self.label.setStyleSheet("font-weight: bold; padding: 5px;")
        layout.addWidget(self.label)
        
        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        layout.addWidget(self.list_widget)
        
        btn_layout = QHBoxLayout()
        self.import_btn = QPushButton("Import Media")
        self.import_btn.clicked.connect(self._on_import_clicked)
        btn_layout.addWidget(self.import_btn)
        layout.addLayout(btn_layout)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        for url in urls:
            file_path = url.toLocalFile()
            if self._is_video_file(file_path):
                if hasattr(self, 'file_dropped') and self.file_dropped:
                    self.file_dropped(file_path)

    def _is_video_file(self, path: str) -> bool:
        video_extensions = {'.mp4', '.mov', '.mkv', '.avi', '.webm', '.m4v', '.wmv', '.flv'}
        return os.path.splitext(path)[1].lower() in video_extensions

    def _on_import_clicked(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Import Media Files",
            "",
            "Video Files (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.wmv *.flv);;All Files (*)"
        )
        for file_path in files:
            if hasattr(self, 'file_added') and self.file_added:
                self.file_added(file_path)

    def _on_item_double_clicked(self, item: QListWidgetItem):
        pass

    def add_file(self, file_path: str, name: str = None):
        if name is None:
            name = os.path.basename(file_path)
        item = QListWidgetItem(name)
        item.setData(Qt.ItemDataRole.UserRole, file_path)
        self.list_widget.addItem(item)

    def get_selected_file(self) -> str:
        items = self.list_widget.selectedItems()
        if items:
            return items[0].data(Qt.ItemDataRole.UserRole)
        return None

    def clear(self):
        self.list_widget.clear()
