from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, QHeaderView
import database

class ViewDatabaseTab(QWidget):
    def __init__(self):
        super().__init__()
        self.main_layout = QVBoxLayout()
        
        self.refresh_btn = QPushButton("Refresh Data")
        self.refresh_btn.clicked.connect(self.load_data) # Connect the button to the load function
        self.main_layout.addWidget(self.refresh_btn)

        self.table = QTableWidget()
        self.table.setColumnCount(14) # Increased from 12 to 13
        self.table.setHorizontalHeaderLabels([
            "ID", "Short Name", "Full Path", "Student", "Project", "Primary Mat", "Secondary Mat", 
            "Layup", "Test", "Fixture", "Algorithm", "PV 1", "PV 2", "PV 3"
        ])
        
        # Allow users to manually resize columns, but make the headers stretch to fill empty space initially
        # Grab the header and verify it exists to satisfy Pylance
        header = self.table.horizontalHeader()
        if header is not None:
            header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
            header.setStretchLastSection(True)
        
        self.table.setColumnWidth(2, 250)
        
        self.main_layout.addWidget(self.table)
        self.setLayout(self.main_layout)

        # Automatically load the data when the app starts
        self.load_data()

    def load_data(self):
        """Fetches data from the database and populates the table."""
        rows = database.get_all_data()
        
        # Clear previous rows to avoid invalid index range errors on refresh
        self.table.setRowCount(0)
        
        # Tell the table how many rows we need
        self.table.setRowCount(len(rows))
        
        # Loop through the database rows and insert them into the QTableWidget
        for row_idx, row_data in enumerate(rows):
            for col_idx, cell_data in enumerate(row_data):
                display_text = "" if cell_data is None else str(cell_data)
                
                # Create the table item
                item = QTableWidgetItem(display_text)
                
                item.setToolTip(display_text)
                
                self.table.setItem(row_idx, col_idx, item)