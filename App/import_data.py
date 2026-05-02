import os
import json
import glob
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout, QLineEdit, 
                             QPushButton, QComboBox, QFileDialog, QMessageBox, QHBoxLayout, QCompleter)
from PyQt6.QtCore import Qt, QStringListModel
import database

class ImportTab(QWidget):
    def __init__(self):
        super().__init__()
        self.main_layout = QVBoxLayout()
        
        # --- Format Selection Row ---
        self.format_layout = QHBoxLayout()
        self.format_dropdown = QComboBox()
        self.format_dropdown.addItem("Select a format...")
        self.load_available_formats()
        
        self.format_dropdown.currentIndexChanged.connect(self.load_format)
        self.format_layout.addWidget(self.format_dropdown)
        
        self.save_format_btn = QPushButton("Save Current as Format")
        self.save_format_btn.clicked.connect(self.save_format)
        self.format_layout.addWidget(self.save_format_btn)
        
        self.main_layout.addLayout(self.format_layout)

        # --- Form Fields ---
        self.form_layout = QFormLayout()
        
        self.inputs = {}
        fields = [
            "file_name", "student", "project_title", "primary_material", 
            "secondary_material", "layup", "test_conducted", "fixture", 
            "extraction_algorithm", "pivot_variable_1", "pivot_variable_2", "pivot_variable_3"
        ]
        
        # File Name gets a special row with a browse button
        self.file_name_input = QLineEdit()
        self.browse_btn = QPushButton("Browse")
        self.browse_btn.clicked.connect(self.browse_file)
        
        file_layout = QHBoxLayout()
        file_layout.addWidget(self.file_name_input)
        file_layout.addWidget(self.browse_btn)
        self.form_layout.addRow("File Name (Location):", file_layout)
        self.inputs["file_name"] = self.file_name_input

        # Generate the rest of the text boxes
        for field in fields[1:]:
            line_edit = QLineEdit()
            self.inputs[field] = line_edit
            # Formatting the label nicely (e.g., "primary_material" -> "Primary Material")
            label_name = field.replace('_', ' ').title() + ":"
            self.form_layout.addRow(label_name, line_edit)
            
        self.main_layout.addLayout(self.form_layout)

        # --- Import Buttons Row ---
        self.btn_layout = QHBoxLayout()

        self.import_btn = QPushButton("Import Single to Database")
        self.import_btn.clicked.connect(self.import_data)
        self.btn_layout.addWidget(self.import_btn)

        self.mass_import_btn = QPushButton("Mass Import (Excel)")
        self.mass_import_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.mass_import_btn.clicked.connect(self.mass_import)
        self.btn_layout.addWidget(self.mass_import_btn)

        # NEW: Button to change the default directory
        self.change_dir_btn = QPushButton("⚙️ Set Default Folder")
        self.change_dir_btn.clicked.connect(lambda: self.get_data_source_dir(force_prompt=True))
        self.btn_layout.addWidget(self.change_dir_btn)

        self.main_layout.addLayout(self.btn_layout)
        
        self.setup_completers()
        
        self.setLayout(self.main_layout)
    

    
    def setup_completers(self):
        """Initializes the autocompletion logic for the text inputs."""
        self.completers = {}
        
        # Map the text box names to their (table, column) in the database
        self.completer_mapping = {
            "student": ("students", "name"),
            "project_title": ("projects", "name"),
            "primary_material": ("materials", "name"),
            "secondary_material": ("materials", "name"),
            "test_conducted": ("tests", "name"),
            "fixture": ("fixtures", "name"),
            "layup": ("experimental_data", "layup"),
            "extraction_algorithm": ("algorithms", "name"),
            "pivot_variable_1": ("experimental_data", "pivot_variable_1"),
            "pivot_variable_2": ("experimental_data", "pivot_variable_2"),
            "pivot_variable_3": ("experimental_data", "pivot_variable_3")
        }

        # Create a QCompleter for each mapped text box
        for field in self.completer_mapping.keys():
            if field in self.inputs:
                completer = QCompleter([])
                
                # Make it smart: Case-insensitive, and matches anywhere in the word (not just the start)
                completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                completer.setFilterMode(Qt.MatchFlag.MatchContains)
                
                self.inputs[field].setCompleter(completer)
                self.completers[field] = completer
        
        # Populate them with data for the first time
        self.update_completers()

    def update_completers(self):
        """Fetches fresh data from the database and updates the autocomplete dropdowns."""
        for field, (table, col) in self.completer_mapping.items():
            # Grab the list of unique words from the database
            values = database.get_column_values(table, col)
            
            # Update the QCompleter's internal list
            model = QStringListModel(values)
            self.completers[field].setModel(model)
        
    def mass_import(self):
        warning_msg = (
            "Mass import requires an Excel (.xlsx) file with EXACTLY these column headers:\n\n"
            "'File Name', 'Student', 'Project', 'Primary Material', 'Secondary Material', "
            "'Layup', 'Test Conducted', 'Fixture', 'Extraction Algorithm', 'Pivot Variable 1', 'Pivot Variable 2', "
            "'Pivot Variable 3'\n\n"
            "Do you want to proceed?"
        )
        reply = QMessageBox.question(self, "Excel Format Warning", warning_msg, 
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            file_path, _ = QFileDialog.getOpenFileName(self, "Select Excel File", "", "Excel Files (*.xlsx *.xls)")
            
            if file_path:
                # NEW: Grab the directory silently from config (or prompt if it's the first time)
                data_source_dir = self.get_data_source_dir()
                
                success, message = database.bulk_import_data(file_path, data_source_dir)
                
                if success:
                    QMessageBox.information(self, "Mass Import Success", message)
                    self.update_completers()
                else:
                    QMessageBox.critical(self, "Mass Import Error", message)

    def browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Test Data File", "", "All Files (*)")
        if file_path:
            self.inputs["file_name"].setText(file_path)

    def save_format(self):
        format_name, _ = QFileDialog.getSaveFileName(self, "Save Format", "", "JSON Files (*.json)")
        if format_name:
            if not format_name.endswith('.json'):
                format_name += '.json'
                
            current_data = {key: (widget.currentText() if isinstance(widget, QComboBox) else widget.text()) for key, widget in self.inputs.items()}
            # Optionally clear file_name so templates don't force a specific file
            current_data["file_name"] = "" 
            
            with open(format_name, 'w') as f:
                json.dump(current_data, f, indent=4)
                
            QMessageBox.information(self, "Success", "Format saved successfully.")
            self.load_available_formats() # Refresh dropdown

    def load_available_formats(self):
        self.format_dropdown.blockSignals(True)
        self.format_dropdown.clear()
        self.format_dropdown.addItem("Select a format...", None)
        
        # 1. Get the absolute path to the directory where import_data.py lives
        base_dir = os.path.dirname(os.path.abspath(__file__))
        templates_dir = os.path.join(base_dir, "Templates")
        
        # 2. Create the Templates folder automatically if it doesn't exist yet
        os.makedirs(templates_dir, exist_ok=True)
        
        # 3. Search for JSON files in that specific folder
        search_pattern = os.path.join(templates_dir, "*.json")
        for file_path in glob.glob(search_pattern):
            # Extract just the filename (e.g., "format1.json") for a clean display
            file_name = os.path.basename(file_path)
            
            # addItem(display_text, user_data) -> Shows the name, stores the path
            self.format_dropdown.addItem(file_name, file_path)
            
        self.format_dropdown.blockSignals(False)

    def load_format(self):
        selected_file = self.format_dropdown.currentData()
        if selected_file and os.path.exists(selected_file):
            with open(selected_file, 'r') as f:
                data = json.load(f)
                for key, value in data.items():
                    if key in self.inputs:
                        widget = self.inputs[key]
                        if isinstance(widget, QComboBox):
                            widget.setCurrentText(value)
                        else:
                            widget.setText(value)


    def import_data(self):
        data = {key: (widget.currentText() if isinstance(widget, QComboBox) else widget.text()) for key, widget in self.inputs.items()}
        
        if not data["file_name"]:
            QMessageBox.warning(self, "Warning", "File Name cannot be empty.")
            return

        if not data.get("extraction_algorithm"):
            QMessageBox.warning(self, "Warning", "Extraction Algorithm cannot be empty.")
            return

        # NEW: Grab the directory silently from config
        data_source_dir = self.get_data_source_dir()

        success, message = database.insert_record(data, data_source_dir)
        
        if success:
            QMessageBox.information(self, "Success", message)
            self.inputs["file_name"].clear() 
            self.update_completers()
        else:
            QMessageBox.critical(self, "Error", message)
    
    def get_data_source_dir(self, force_prompt=False):
        """
        Retrieves the DATA_SOURCE directory from config.json. 
        Prompts the user to select it if it's missing, invalid, or forced.
        """
        # Define where the config file lives (right next to this script)
        base_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(base_dir, "config.json")
        config_data = {}

        # Read existing config if it exists
        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                try:
                    config_data = json.load(f)
                except json.JSONDecodeError:
                    pass # If the file is corrupted, we'll just overwrite it

        saved_dir = config_data.get("data_source_dir", "")

        # If we have a valid saved directory and aren't forcing a prompt, return it silently
        if not force_prompt and saved_dir and os.path.exists(saved_dir):
            return saved_dir

        # Otherwise, we need to ask the user for the folder
        msg = "Please select your root 'DATA_SOURCE' folder. This location will be saved for future imports."
        if force_prompt:
            msg = "Select a new default 'DATA_SOURCE' folder."
            
        QMessageBox.information(self, "Select Source Directory", msg)
        selected_dir = QFileDialog.getExistingDirectory(self, "Select DATA_SOURCE Folder")

        # If they selected a folder, save it to the config
        if selected_dir:
            config_data["data_source_dir"] = selected_dir
            with open(config_path, 'w') as f:
                json.dump(config_data, f, indent=4)
            return selected_dir

        # If they hit cancel, return None
        return None