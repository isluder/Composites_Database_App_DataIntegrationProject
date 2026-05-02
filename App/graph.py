"""
Graph Tab
=========
Main Graph tab that contains three sub-tabs:
  1. Query — filter selection (existing CheckableComboBox UI)
  2. View — Plotly chart rendered in QWebEngineView
  3. Customize — dynamic graph settings and template management

The flow: Query → extracts data → Customize configures chart → Apply → View renders.
"""

from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QTabWidget,
                             QFormLayout, QComboBox, QPushButton, QHBoxLayout,
                             QMessageBox, QProgressDialog)
from PyQt6.QtGui import QStandardItemModel
from PyQt6.QtCore import Qt, QThread, pyqtSignal
import database
import graph_data_engine
import graph_builder
from graph_view import GraphViewTab
from graph_customize import GraphCustomizeTab


class ExtractionWorker(QThread):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(str, object, dict)
    error = pyqtSignal(str)

    def __init__(self, chart_type, columns, rows, settings, param_overrides):
        super().__init__()
        self.chart_type = chart_type
        self.columns = columns
        self.rows = rows
        self.settings = settings
        self.param_overrides = param_overrides

    def run(self):
        try:
            if self.chart_type == "bar":
                metrics_df = graph_data_engine.collect_metrics(
                    self.columns, self.rows, self.param_overrides,
                    progress_callback=self.progress.emit,
                    check_cancel_callback=self.isInterruptionRequested
                )
                if self.isInterruptionRequested():
                    self.error.emit("Extraction cancelled.")
                    return
                self.finished.emit("bar", metrics_df, self.settings)
            else:
                curve_data = graph_data_engine.collect_curve_data(
                    self.columns, self.rows, self.param_overrides,
                    progress_callback=self.progress.emit,
                    check_cancel_callback=self.isInterruptionRequested
                )
                if self.isInterruptionRequested():
                    self.error.emit("Extraction cancelled.")
                    return
                self.finished.emit("line", curve_data, self.settings)
        except Exception as e:
            self.error.emit(str(e))


class CheckableComboBox(QComboBox):
    def __init__(self, placeholder="Any"):
        super().__init__()
        self.placeholder = placeholder
        self._std_model = QStandardItemModel(self)
        self.setModel(self._std_model)
        view = self.view()
        if view is not None:
            view.pressed.connect(self.handle_item_pressed)
        self._changed = False
        
        super().addItem(self.placeholder)
        item = self._std_model.item(0)
        if item is not None:
            item.setEnabled(False)

    def addItem(self, *args, **kwargs):
        super().addItem(*args, **kwargs)
        item = self._std_model.item(self.count()-1)
        if item is not None:
            item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            item.setCheckState(Qt.CheckState.Unchecked)

    def handle_item_pressed(self, index):
        item = self._std_model.itemFromIndex(index)
        if item is not None and item.flags() & Qt.ItemFlag.ItemIsUserCheckable:
            if item.checkState() == Qt.CheckState.Checked:
                item.setCheckState(Qt.CheckState.Unchecked)
            else:
                item.setCheckState(Qt.CheckState.Checked)
            self._changed = True
            
            checked = self.get_checked_items()
            if not checked:
                self.setItemText(0, self.placeholder)
            elif len(checked) == 1:
                self.setItemText(0, checked[0])
            else:
                self.setItemText(0, f"{len(checked)} selected")

    def hidePopup(self):
        if not self._changed:
            super().hidePopup()
        self._changed = False

    def get_checked_items(self):
        checked = []
        for i in range(1, self.count()):
            item = self._std_model.item(i)
            if item is not None and item.checkState() == Qt.CheckState.Checked:
                checked.append(item.text())
        return checked


class GraphTab(QWidget):
    def __init__(self):
        super().__init__()
        self.main_layout = QVBoxLayout()
        
        self.tabs = QTabWidget()
        self.query_tab = QuerySubTab(self)
        self.view_tab = GraphViewTab()
        self.customize_tab = GraphCustomizeTab()
        
        self.tabs.addTab(self.query_tab, "Query")
        self.tabs.addTab(self.view_tab, "View")
        self.tabs.addTab(self.customize_tab, "Customize")
        
        self.main_layout.addWidget(self.tabs)
        self.setLayout(self.main_layout)
        
        # Connect the Customize tab's Apply signal
        self.customize_tab.apply_requested.connect(self._on_apply_chart)
        self.customize_tab.refresh_mapping_requested.connect(self._refresh_metadata)
        self.customize_tab.refresh_params_requested.connect(self._refresh_metadata)
        self.customize_tab.refresh_colors_requested.connect(self._update_groups)
        
        # Connect View tab's Refresh signal
        self.view_tab.refresh_requested.connect(self._refresh_graph)
        
        # State: cached query results
        self._current_filters = {}
        self._current_columns = []
        self._current_rows = []
        
        # Run initial query now that all sub-tabs are initialized
        self.query_tab.run_query()
        
    def showEvent(self, a0):
        """Called whenever the GraphTab becomes visible. Refreshes the query dropdowns."""
        self.query_tab.refresh_options()
        # Optionally, you could also run_query here if you want it to auto-update
        # self.query_tab.run_query()
        super().showEvent(a0)
    
    def update_view(self, filters):
        """Called by the Query tab when a query is run."""
        self._current_filters = filters
        
        # Fetch the actual row data
        columns, rows = database.get_filtered_rows(filters)
        self._current_columns = columns
        self._current_rows = rows
        
        if not rows:
            self.view_tab.clear()
            return
        
        # Detect algorithms in the result set and update customize tab
        algo_names = graph_data_engine.get_unique_algorithms(columns, rows)
        
        if algo_names:
            # Get merged metadata for all algorithms in the result set
            metadata = graph_data_engine.get_merged_metadata(algo_names)
            self.customize_tab.update_algorithm_metadata(metadata)
            
        self._update_groups()

    def _refresh_metadata(self):
        if not self._current_rows:
            return
        
        algo_names = graph_data_engine.get_unique_algorithms(self._current_columns, self._current_rows)
        if algo_names:
            metadata = graph_data_engine.get_merged_metadata(algo_names)
            self.customize_tab.update_algorithm_metadata(metadata)
        
        self._update_groups()

    def _update_groups(self):
        if not self._current_rows:
            self.customize_tab.update_group_colors([])
            return
            
        settings = self.customize_tab.get_settings()
        chart_type = settings.get("chart_type", "line")
        
        if chart_type == "bar":
            group_field = settings.get("data_mapping", {}).get("group_by", "primary_material")
        else:
            group_field = settings.get("data_mapping", {}).get("color_by", "file_name")
            
        if group_field in self._current_columns:
            idx = self._current_columns.index(group_field)
            group_names = sorted(set(str(row[idx]) for row in self._current_rows if row[idx] is not None))
            self.customize_tab.update_group_colors(group_names)
        else:
            self.customize_tab.update_group_colors([])

    def _refresh_graph(self):
        """Triggered from the View tab to rebuild the chart without switching tabs."""
        settings = self.customize_tab.get_settings()
        self._on_apply_chart(settings)
    
    def _on_apply_chart(self, settings):
        """Handle the Apply button from the Customize tab — build and render the chart."""
        if not self._current_rows:
            QMessageBox.warning(self, "No Data", "Run a query first to load data.")
            return
        
        chart_type = settings.get("chart_type", "line")
        param_overrides = self.customize_tab.get_param_overrides()
        
        self.progress_dialog = QProgressDialog("Extracting data...", "Cancel", 0, len(self._current_rows), self)
        self.progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress_dialog.setWindowTitle("Processing")
        self.progress_dialog.setMinimumDuration(0)
        
        self.worker = ExtractionWorker(chart_type, self._current_columns, self._current_rows, settings, param_overrides)
        self.worker.progress.connect(self.progress_dialog.setValue)
        self.worker.finished.connect(self._on_extraction_finished)
        self.worker.error.connect(self._on_extraction_error)
        
        self.progress_dialog.canceled.connect(self.worker.requestInterruption)
        
        self.worker.start()

    def _on_extraction_error(self, err_msg):
        self.progress_dialog.close()
        QMessageBox.critical(self, "Extraction Error", f"Failed to extract data:\n{err_msg}")

    def _on_extraction_finished(self, chart_type, data, settings):
        self.progress_dialog.close()
        
        try:
            if chart_type == "bar":
                metrics_df = data
                
                if metrics_df.empty:
                    QMessageBox.warning(self, "No Metrics", "No extraction results could be collected.")
                    return
                
                # Update group color buttons based on the group_by field
                group_by = settings.get("data_mapping", {}).get("group_by", "primary_material")
                if group_by in metrics_df.columns:
                    group_names = sorted(metrics_df[group_by].dropna().unique().astype(str).tolist())
                    self.customize_tab.update_group_colors(group_names)
                
                fig = graph_builder.build_bar_chart(metrics_df, settings)
                
            else:
                curve_data = data
                
                if not curve_data:
                    QMessageBox.warning(self, "No Curves", "No curve data could be extracted.")
                    return
                
                # Update group color buttons based on the color_by field
                color_by = settings.get("data_mapping", {}).get("color_by", "file_name")
                group_names = sorted(set(
                    str(meta.get(color_by, "Unknown")) for meta, _ in curve_data
                ))
                self.customize_tab.update_group_colors(group_names)
                
                fig = graph_builder.build_line_chart(curve_data, settings)
            
            # Switch to View tab to show the result first, to avoid setHtml bugs on hidden views
            self.tabs.setCurrentIndex(1)
            
            # Render the chart in the View tab
            self.view_tab.render_chart(fig)
            
        except Exception as e:
            QMessageBox.critical(self, "Chart Error", f"Failed to build chart:\n{e}")


class QuerySubTab(QWidget):
    def __init__(self, parent_tab):
        super().__init__()
        self.parent_tab = parent_tab
        self.main_layout = QVBoxLayout()
        
        self.fields = [
            "student", "project_title", "primary_material", 
            "secondary_material", "layup", "test_conducted", "fixture", 
            "extraction_algorithm",
            "pivot_variable_1", "pivot_variable_2", "pivot_variable_3"
        ]
        
        # Mapping from UI fields to actual table/column to fetch distinct values
        self.db_mapping = {
            "student": ("students", "name"),
            "project_title": ("projects", "name"),
            "primary_material": ("materials", "name"),
            "secondary_material": ("materials", "name"),
            "test_conducted": ("tests", "name"),
            "fixture": ("fixtures", "name"),
            "extraction_algorithm": ("algorithms", "name"),
            "layup": ("experimental_data", "layup"),
            "pivot_variable_1": ("experimental_data", "pivot_variable_1"),
            "pivot_variable_2": ("experimental_data", "pivot_variable_2"),
            "pivot_variable_3": ("experimental_data", "pivot_variable_3")
        }
        
        self.dropdowns = {}
        
        # Beautiful layout: two columns of form layouts using an HBox
        self.h_layout = QHBoxLayout()
        self.left_form = QFormLayout()
        self.right_form = QFormLayout()
        
        for i, field in enumerate(self.fields):
            cb = CheckableComboBox(placeholder="Any")
            
            # Populate cb based on mapping
            table, col = self.db_mapping[field]
            values = database.get_column_values(table, col)
            for val in values:
                cb.addItem(str(val))
                
            mode_toggle = QComboBox()
            mode_toggle.addItems(["Include", "Exclude"])
            mode_toggle.setStyleSheet("max-width: 80px;")
            
            inner_layout = QHBoxLayout()
            inner_layout.setContentsMargins(0, 0, 0, 0)
            inner_layout.addWidget(mode_toggle)
            inner_layout.addWidget(cb)
            
            wrapper = QWidget()
            wrapper.setLayout(inner_layout)
            
            self.dropdowns[field] = (cb, mode_toggle)
            label_name = field.replace('_', ' ').title() + ":"
            
            # Alternate fields between left and right column
            if i % 2 == 0:
                self.left_form.addRow(label_name, wrapper)
            else:
                self.right_form.addRow(label_name, wrapper)
                
        self.h_layout.addLayout(self.left_form)
        self.h_layout.addLayout(self.right_form)
        self.main_layout.addLayout(self.h_layout)
        
        # Query output
        self.count_label = QLabel("Rows selected: 0")
        self.count_label.setStyleSheet("font-weight: bold; font-size: 16px;")
        
        # Button
        self.query_btn = QPushButton("Query")
        self.query_btn.clicked.connect(self.run_query)
        self.query_btn.setStyleSheet("background-color: #008CBA; color: white; font-weight: bold; padding: 8px; font-size: 14px;")
        
        self.clear_btn = QPushButton("Clear Query")
        self.clear_btn.clicked.connect(self.clear_query)
        self.clear_btn.setStyleSheet("background-color: #f44336; color: white; font-weight: bold; padding: 8px; font-size: 14px;")
        
        # Bottom controls layout
        self.bottom_layout = QHBoxLayout()
        self.bottom_layout.addWidget(self.query_btn)
        self.bottom_layout.addWidget(self.clear_btn)
        self.bottom_layout.addWidget(self.count_label)
        
        self.main_layout.addLayout(self.bottom_layout)
        self.main_layout.addStretch() # Push everything up nicely
        self.setLayout(self.main_layout)

    def refresh_options(self):
        for field, (cb, _) in self.dropdowns.items():
            # Keep track of checked items to re-check them
            checked_items = cb.get_checked_items()
            
            # Clear all except placeholder (index 0)
            while cb.count() > 1:
                cb.removeItem(1)
                
            table, col = self.db_mapping[field]
            values = database.get_column_values(table, col)
            for val in values:
                cb.addItem(str(val))
                
            # Restore checked items
            for item_text in checked_items:
                for i in range(1, cb.count()):
                    item = cb._std_model.item(i)
                    if item is not None and item.text() == item_text:
                        item.setCheckState(Qt.CheckState.Checked)
            
            # Update the placeholder text if items are checked
            if not checked_items:
                cb.setItemText(0, cb.placeholder)
            elif len(checked_items) == 1:
                cb.setItemText(0, checked_items[0])
            else:
                cb.setItemText(0, f"{len(checked_items)} selected")

    def run_query(self):
        filters = {}
        for field, (cb, mode_toggle) in self.dropdowns.items():
            checked_items = cb.get_checked_items()
            if checked_items:
                mode = mode_toggle.currentText()
                filters[field] = (mode, checked_items)
                
        count = database.count_query_results(filters)
        self.count_label.setText(f"Rows selected: {count}")
        self.parent_tab.update_view(filters)
        
    def clear_query(self):
        for field, (cb, mode_toggle) in self.dropdowns.items():
            mode_toggle.setCurrentIndex(0)
            for i in range(1, cb.count()):
                item = cb._std_model.item(i)
                if item is not None:
                    item.setCheckState(Qt.CheckState.Unchecked)
            cb.setItemText(0, cb.placeholder)
            
        self.count_label.setText("Rows selected: 0")
        
        # Reset the graph state explicitly so it's blank
        self.parent_tab._current_filters = {}
        self.parent_tab._current_columns = []
        self.parent_tab._current_rows = []
        self.parent_tab.view_tab.clear()
        self.parent_tab.customize_tab.update_group_colors([])