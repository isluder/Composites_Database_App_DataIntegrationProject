import sys
from PyQt6.QtWidgets import QApplication, QMainWindow, QTabWidget
import database
from import_data import ImportTab
from view_database import ViewDatabaseTab
from graph import GraphTab

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Composites Experimental Database - Data Integration")
        self.resize(800, 600)

        # Initialize the SQLite database on startup
        database.init_db()

        # Create the main Tab Widget
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Initialize Tabs
        self.tab_import = ImportTab()
        self.tab_view = ViewDatabaseTab()
        self.tab_graph = GraphTab()

        # Add tabs to the widget
        self.tabs.addTab(self.tab_import, "Import Data")
        self.tabs.addTab(self.tab_view, "View Database")
        self.tabs.addTab(self.tab_graph, "Graphs")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())