import sys
from PyQt6.QtWidgets import QApplication
from cuicut.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("CuiCut")
    app.setOrganizationName("CuiCut")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
