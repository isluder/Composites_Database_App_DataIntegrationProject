"""
Graph Customize Sub-Tab
=======================
Dynamic settings UI for configuring chart type, data mapping, appearance,
colors, line/bar styling, and border settings. Supports template save/load.
"""

import os
import json
import glob
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QComboBox, QSpinBox, QDoubleSpinBox, QCheckBox, QPushButton,
    QGroupBox, QScrollArea, QColorDialog, QFileDialog, QMessageBox,
    QFrame, QSizePolicy,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor

import graph_builder


def _clear_layout(layout):
    """Recursively clears a layout and deletes its widgets."""
    if layout is not None:
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                _clear_layout(child.layout())


class ColorButton(QPushButton):
    """A button that shows a color swatch and opens a color picker on click."""
    
    color_changed = pyqtSignal(str)
    
    def __init__(self, initial_color="#636EFA"):
        super().__init__()
        self._color = initial_color
        self.setFixedSize(40, 24)
        self._update_style()
        self.clicked.connect(self._pick_color)
    
    def _update_style(self):
        self.setStyleSheet(
            f"background-color: {self._color}; border: 1px solid #ccc; border-radius: 3px;"
        )
    
    def _pick_color(self):
        color = QColorDialog.getColor(QColor(self._color), self, "Pick Color")
        if color.isValid():
            self._color = color.name()
            self._update_style()
            self.color_changed.emit(self._color)
    
    def get_color(self):
        return self._color
    
    def set_color(self, color):
        self._color = color
        self._update_style()


class GraphCustomizeTab(QWidget):
    """Dynamic settings panel for graph customization."""
    
    # Signal emitted when user clicks Apply
    apply_requested = pyqtSignal(dict)
    refresh_mapping_requested = pyqtSignal()
    refresh_params_requested = pyqtSignal()
    refresh_colors_requested = pyqtSignal()
    
    # Metadata fields available for grouping / coloring
    GROUP_BY_FIELDS = [
        ("file_name", "File Name"),
        ("student", "Student"),
        ("project_title", "Project"),
        ("primary_material", "Primary Material"),
        ("secondary_material", "Secondary Material"),
        ("layup", "Layup"),
        ("test_conducted", "Test Conducted"),
        ("fixture", "Fixture"),
        ("extraction_algorithm", "Extraction Algorithm"),
        ("pivot_variable_1", "Pivot Variable 1"),
        ("pivot_variable_2", "Pivot Variable 2"),
        ("pivot_variable_3", "Pivot Variable 3"),
    ]
    
    def __init__(self):
        super().__init__()
        
        # Current algorithm metadata (populated when query runs)
        self._algo_metadata = None
        self._group_color_buttons = {}
        
        # Build the scrollable layout
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        
        self.scroll_area_content = QWidget()
        self.scroll_area_layout = QVBoxLayout(self.scroll_area_content)
        self.scroll_area_layout.setSpacing(12)
        
        # ── Section 1: Chart Type ──
        self._build_chart_type_section()
        
        # ── Section 2: Data Mapping (rebuilt dynamically) ──
        self.data_mapping_group = QGroupBox("Data Mapping")
        dm_outer_layout = QVBoxLayout()
        
        dm_header = QHBoxLayout()
        dm_header.addStretch()
        self.refresh_dm_btn = QPushButton("🔄 Refresh Options")
        self.refresh_dm_btn.clicked.connect(self.refresh_mapping_requested.emit)
        dm_header.addWidget(self.refresh_dm_btn)
        dm_outer_layout.addLayout(dm_header)
        
        self.data_mapping_content = QWidget()
        self.data_mapping_layout = QVBoxLayout(self.data_mapping_content)
        self.data_mapping_layout.setContentsMargins(0, 0, 0, 0)
        dm_outer_layout.addWidget(self.data_mapping_content)
        
        self.data_mapping_group.setLayout(dm_outer_layout)
        self.scroll_area_layout.addWidget(self.data_mapping_group)
        
        # ── Section 3: Extraction Parameters (rebuilt dynamically) ──
        self.params_group = QGroupBox("Extraction Parameters")
        params_outer_layout = QVBoxLayout()
        
        params_header = QHBoxLayout()
        params_header.addStretch()
        self.refresh_params_btn = QPushButton("🔄 Refresh Parameters")
        self.refresh_params_btn.clicked.connect(self.refresh_params_requested.emit)
        params_header.addWidget(self.refresh_params_btn)
        params_outer_layout.addLayout(params_header)
        
        self.params_content = QWidget()
        self.params_layout = QFormLayout(self.params_content)
        self.params_layout.setContentsMargins(0, 0, 0, 0)
        params_outer_layout.addWidget(self.params_content)
        
        self.params_group.setLayout(params_outer_layout)
        self.scroll_area_layout.addWidget(self.params_group)
        
        # ── Section 4: Appearance ──
        self._build_appearance_section()
        
        # ── Section 5: Colors ──
        self._build_colors_section()
        
        # ── Section 6: Line/Marker Styling ──
        self._build_line_style_section()
        
        # ── Section 7: Bar Styling ──
        self._build_bar_style_section()
        
        # ── Section 8: Border/Frame ──
        self._build_border_section()
        
        # ── Bottom: Action Buttons ──
        self._build_action_buttons()
        
        self.scroll_area_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_area_content)
        
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.scroll_area)
        
        # Initialize visibility based on default chart type
        self._on_chart_type_changed()
    
    # ──────────────────────────────────────────────────────────────────────
    # Section Builders
    # ──────────────────────────────────────────────────────────────────────
    
    def _build_chart_type_section(self):
        group = QGroupBox("Chart Type")
        layout = QHBoxLayout()
        
        self.chart_type_combo = QComboBox()
        self.chart_type_combo.addItems(["Line / Scatter Plot", "Bar Chart"])
        self.chart_type_combo.currentIndexChanged.connect(self._on_chart_type_changed)
        
        layout.addWidget(QLabel("Type:"))
        layout.addWidget(self.chart_type_combo)
        layout.addStretch()
        
        group.setLayout(layout)
        self.scroll_area_layout.addWidget(group)
    
    def _build_appearance_section(self):
        group = QGroupBox("Appearance")
        form = QFormLayout()
        
        # Title
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Enter chart title...")
        self.title_font_size = QSpinBox()
        self.title_font_size.setRange(8, 72)
        self.title_font_size.setValue(20)
        title_row = QHBoxLayout()
        title_row.addWidget(self.title_input)
        title_row.addWidget(QLabel("Size:"))
        title_row.addWidget(self.title_font_size)
        form.addRow("Title:", title_row)
        
        # X-Axis Label
        self.x_label_input = QLineEdit()
        self.x_label_input.setPlaceholderText("X-Axis label...")
        self.x_label_font_size = QSpinBox()
        self.x_label_font_size.setRange(8, 72)
        self.x_label_font_size.setValue(14)
        x_row = QHBoxLayout()
        x_row.addWidget(self.x_label_input)
        x_row.addWidget(QLabel("Size:"))
        x_row.addWidget(self.x_label_font_size)
        form.addRow("X-Axis Label:", x_row)
        
        # Y-Axis Label
        self.y_label_input = QLineEdit()
        self.y_label_input.setPlaceholderText("Y-Axis label...")
        self.y_label_font_size = QSpinBox()
        self.y_label_font_size.setRange(8, 72)
        self.y_label_font_size.setValue(14)
        y_row = QHBoxLayout()
        y_row.addWidget(self.y_label_input)
        y_row.addWidget(QLabel("Size:"))
        y_row.addWidget(self.y_label_font_size)
        form.addRow("Y-Axis Label:", y_row)
        
        # Tick font size
        self.tick_font_size = QSpinBox()
        self.tick_font_size.setRange(6, 48)
        self.tick_font_size.setValue(12)
        form.addRow("Tick Font Size:", self.tick_font_size)
        
        # Legend font size
        self.legend_font_size = QSpinBox()
        self.legend_font_size.setRange(6, 48)
        self.legend_font_size.setValue(12)
        form.addRow("Legend Font Size:", self.legend_font_size)
        
        # Grid
        grid_row = QHBoxLayout()
        self.show_grid_x = QCheckBox("X Grid")
        self.show_grid_x.setChecked(True)
        self.show_grid_y = QCheckBox("Y Grid")
        self.show_grid_y.setChecked(True)
        self.show_legend_cb = QCheckBox("Show Legend")
        self.show_legend_cb.setChecked(True)
        grid_row.addWidget(self.show_grid_x)
        grid_row.addWidget(self.show_grid_y)
        grid_row.addWidget(self.show_legend_cb)
        grid_row.addStretch()
        form.addRow("Display:", grid_row)
        
        # Axis Limits (Bug 5)
        self.x_lim_cb = QCheckBox("X-Axis Limits")
        self.x_min_spin = QDoubleSpinBox()
        self.x_min_spin.setRange(-1000000, 1000000)
        self.x_max_spin = QDoubleSpinBox()
        self.x_max_spin.setRange(-1000000, 1000000)
        x_lim_row = QHBoxLayout()
        x_lim_row.addWidget(self.x_lim_cb)
        x_lim_row.addWidget(QLabel("Min:"))
        x_lim_row.addWidget(self.x_min_spin)
        x_lim_row.addWidget(QLabel("Max:"))
        x_lim_row.addWidget(self.x_max_spin)
        form.addRow("X Limits:", x_lim_row)
        
        self.y_lim_cb = QCheckBox("Y-Axis Limits")
        self.y_min_spin = QDoubleSpinBox()
        self.y_min_spin.setRange(-1000000, 1000000)
        self.y_max_spin = QDoubleSpinBox()
        self.y_max_spin.setRange(-1000000, 1000000)
        y_lim_row = QHBoxLayout()
        y_lim_row.addWidget(self.y_lim_cb)
        y_lim_row.addWidget(QLabel("Min:"))
        y_lim_row.addWidget(self.y_min_spin)
        y_lim_row.addWidget(QLabel("Max:"))
        y_lim_row.addWidget(self.y_max_spin)
        form.addRow("Y Limits:", y_lim_row)
        
        group.setLayout(form)
        self.scroll_area_layout.addWidget(group)
    
    def _build_colors_section(self):
        group = QGroupBox("Colors")
        layout = QVBoxLayout()
        
        # Palette selector
        palette_row = QHBoxLayout()
        palette_row.addWidget(QLabel("Palette:"))
        self.palette_combo = QComboBox()
        self.palette_combo.addItems(list(graph_builder.COLOR_PALETTES.keys()) + ["Custom"])
        palette_row.addWidget(self.palette_combo)
        layout.addLayout(palette_row)
        
        # Background / plot area colors
        bg_row = QHBoxLayout()
        bg_row.addWidget(QLabel("Background:"))
        self.bg_color_btn = ColorButton("#ffffff")
        bg_row.addWidget(self.bg_color_btn)
        bg_row.addWidget(QLabel("Plot Area:"))
        self.plot_area_color_btn = ColorButton("#ffffff")
        bg_row.addWidget(self.plot_area_color_btn)
        bg_row.addStretch()
        layout.addLayout(bg_row)
        
        # Dynamic per-group color overrides (populated at runtime)
        group_colors_header = QHBoxLayout()
        self.group_colors_label = QLabel("Per-group colors will appear after a query is run.")
        self.group_colors_label.setStyleSheet("color: #888; font-style: italic; padding: 4px;")
        group_colors_header.addWidget(self.group_colors_label)
        group_colors_header.addStretch()
        
        self.refresh_colors_btn = QPushButton("🔄 Refresh Groups")
        self.refresh_colors_btn.clicked.connect(self.refresh_colors_requested.emit)
        group_colors_header.addWidget(self.refresh_colors_btn)
        
        layout.addLayout(group_colors_header)
        
        self.group_colors_container = QWidget()
        self.group_colors_layout = QFormLayout()
        self.group_colors_layout.setContentsMargins(8, 4, 8, 4)
        self.group_colors_container.setLayout(self.group_colors_layout)
        layout.addWidget(self.group_colors_container)
        
        group.setLayout(layout)
        self.scroll_area_layout.addWidget(group)
    
    def _build_line_style_section(self):
        self.line_style_group = QGroupBox("Line / Marker Styling")
        form = QFormLayout()
        
        self.line_width_spin = QDoubleSpinBox()
        self.line_width_spin.setRange(0.5, 10.0)
        self.line_width_spin.setValue(2.0)
        self.line_width_spin.setSingleStep(0.5)
        form.addRow("Line Width:", self.line_width_spin)
        
        self.line_dash_combo = QComboBox()
        self.line_dash_combo.addItems(["solid", "dash", "dot", "dashdot", "longdash"])
        form.addRow("Line Style:", self.line_dash_combo)
        
        self.marker_size_spin = QSpinBox()
        self.marker_size_spin.setRange(1, 20)
        self.marker_size_spin.setValue(4)
        form.addRow("Marker Size:", self.marker_size_spin)
        
        self.marker_symbol_combo = QComboBox()
        self.marker_symbol_combo.addItems([
            "circle", "square", "diamond", "cross", "x",
            "triangle-up", "triangle-down", "star", "hexagon",
        ])
        form.addRow("Marker Symbol:", self.marker_symbol_combo)
        
        self.show_markers_cb = QCheckBox("Show Markers")
        self.show_markers_cb.setChecked(True)
        form.addRow("", self.show_markers_cb)
        
        self.downsample_cb = QCheckBox("Downsample Large Curves")
        self.downsample_cb.setChecked(True)
        form.addRow("", self.downsample_cb)
        
        self.max_points_spin = QSpinBox()
        self.max_points_spin.setRange(100, 50000)
        self.max_points_spin.setSingleStep(500)
        self.max_points_spin.setValue(1000)
        form.addRow("Max Points/Curve:", self.max_points_spin)
        
        self.line_style_group.setLayout(form)
        self.scroll_area_layout.addWidget(self.line_style_group)
    
    def _build_bar_style_section(self):
        self.bar_style_group = QGroupBox("Bar Styling")
        form = QFormLayout()
        
        self.bar_width_spin = QDoubleSpinBox()
        self.bar_width_spin.setRange(0.1, 1.0)
        self.bar_width_spin.setValue(0.8)
        self.bar_width_spin.setSingleStep(0.05)
        form.addRow("Bar Width:", self.bar_width_spin)
        
        self.bar_outline_width_spin = QSpinBox()
        self.bar_outline_width_spin.setRange(0, 5)
        self.bar_outline_width_spin.setValue(1)
        form.addRow("Outline Width:", self.bar_outline_width_spin)
        
        self.bar_outline_color_btn = ColorButton("#000000")
        form.addRow("Outline Color:", self.bar_outline_color_btn)
        
        self.bar_group_mode_combo = QComboBox()
        self.bar_group_mode_combo.addItems(["group", "stack", "overlay"])
        form.addRow("Group Mode:", self.bar_group_mode_combo)
        
        self.bar_style_group.setLayout(form)
        self.scroll_area_layout.addWidget(self.bar_style_group)
    
    def _build_border_section(self):
        group = QGroupBox("Border / Frame")
        form = QFormLayout()
        
        self.axis_line_width_spin = QSpinBox()
        self.axis_line_width_spin.setRange(0, 5)
        self.axis_line_width_spin.setValue(1)
        form.addRow("Axis Line Width:", self.axis_line_width_spin)
        
        self.axis_line_color_btn = ColorButton("#000000")
        form.addRow("Axis Line Color:", self.axis_line_color_btn)
        
        self.show_border_cb = QCheckBox("Show Plot Border")
        self.show_border_cb.setChecked(True)
        form.addRow("", self.show_border_cb)
        
        self.border_width_spin = QSpinBox()
        self.border_width_spin.setRange(0, 5)
        self.border_width_spin.setValue(1)
        form.addRow("Border Width:", self.border_width_spin)
        
        group.setLayout(form)
        self.scroll_area_layout.addWidget(group)
    
    def _build_action_buttons(self):
        btn_layout = QHBoxLayout()
        
        self.apply_btn = QPushButton("✨ Apply / Refresh Chart")
        self.apply_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; font-weight: bold; "
            "padding: 10px 20px; font-size: 14px; border-radius: 4px;"
        )
        self.apply_btn.clicked.connect(self._on_apply)
        btn_layout.addWidget(self.apply_btn)
        
        self.save_template_btn = QPushButton("💾 Save Template")
        self.save_template_btn.setStyleSheet(
            "background-color: #008CBA; color: white; font-weight: bold; "
            "padding: 10px 16px; font-size: 13px; border-radius: 4px;"
        )
        self.save_template_btn.clicked.connect(self._save_template)
        btn_layout.addWidget(self.save_template_btn)
        
        self.load_template_btn = QPushButton("📂 Load Template")
        self.load_template_btn.setStyleSheet(
            "background-color: #555; color: white; font-weight: bold; "
            "padding: 10px 16px; font-size: 13px; border-radius: 4px;"
        )
        self.load_template_btn.clicked.connect(self._load_template)
        btn_layout.addWidget(self.load_template_btn)
        
        self.scroll_area_layout.addLayout(btn_layout)
    
    # ──────────────────────────────────────────────────────────────────────
    # Dynamic Rebuilding
    # ──────────────────────────────────────────────────────────────────────
    
    def _on_chart_type_changed(self):
        """Show/hide sections based on chart type selection."""
        is_bar = self.chart_type_combo.currentIndex() == 1
        
        self.line_style_group.setVisible(not is_bar)
        self.bar_style_group.setVisible(is_bar)
        
        # Rebuild data mapping section
        self._rebuild_data_mapping()
    
    def update_algorithm_metadata(self, metadata):
        """
        Called when a new query is run. Updates the available metrics/columns
        in the data mapping dropdowns and the parameter overrides.
        
        Args:
            metadata: Dict from get_merged_metadata() or get_algorithm_metadata().
        """
        self._algo_metadata = metadata
        self._rebuild_data_mapping()
        self._rebuild_params()
        self._auto_populate_labels()
        
    def _auto_populate_labels(self):
        """Fill xlabel/ylabel from the selected data columns whenever they change."""
        if not self._algo_metadata:
            return
        
        is_bar = self.chart_type_combo.currentIndex() == 1
        
        if is_bar:
            metric_combo = getattr(self, 'metric_combo', None)
            if metric_combo:
                self.y_label_input.setText(metric_combo.currentText())
            group_combo = getattr(self, 'group_by_combo', None)
            if group_combo:
                self.x_label_input.setText(group_combo.currentText())
        else:
            x_combo = getattr(self, 'x_col_combo', None)
            if x_combo:
                self.x_label_input.setText(x_combo.currentText())
            y_combo = getattr(self, 'y_col_combo', None)
            if y_combo:
                self.y_label_input.setText(y_combo.currentText())
    
    def _rebuild_data_mapping(self):
        """Rebuild the data mapping section based on chart type and algorithm metadata."""
        # Clear existing widgets
        while self.data_mapping_layout.count():
            child = self.data_mapping_layout.takeAt(0)
            if child is None:
                continue
            w = child.widget()
            if w:
                w.deleteLater()
            else:
                lo = child.layout()
                if lo:
                    _clear_layout(lo)
        
        form = QFormLayout()
        
        is_bar = self.chart_type_combo.currentIndex() == 1
        
        if is_bar:
            # ── Bar Chart Mapping ──
            self.metric_combo = QComboBox()
            if self._algo_metadata and self._algo_metadata.get("metrics_info"):
                for key, info in self._algo_metadata["metrics_info"].items():
                    display = f"{info['label']} ({info['unit']})" if info["unit"] else info["label"]
                    self.metric_combo.addItem(display, key)
            self.metric_combo.currentIndexChanged.connect(self._auto_populate_labels)
            form.addRow("Metric to Plot:", self.metric_combo)
            
            self.group_by_combo = QComboBox()
            for field_key, field_label in self.GROUP_BY_FIELDS:
                self.group_by_combo.addItem(field_label, field_key)
            self.group_by_combo.currentIndexChanged.connect(self._auto_populate_labels)
            form.addRow("Group By:", self.group_by_combo)
            
            self.aggregation_combo = QComboBox()
            self.aggregation_combo.addItems(["mean", "median", "max", "min", "individual"])
            form.addRow("Aggregation:", self.aggregation_combo)
            
            self.error_bars_cb = QCheckBox("Show Error Bars")
            self.error_bars_cb.setChecked(False)
            form.addRow("", self.error_bars_cb)
            
            self.error_type_combo = QComboBox()
            self.error_type_combo.addItems(["std", "sem", "range"])
            form.addRow("Error Type:", self.error_type_combo)
            
        else:
            # ── Line/Scatter Mapping ──
            self.x_col_combo = QComboBox()
            self.y_col_combo = QComboBox()
            
            if self._algo_metadata and self._algo_metadata.get("data_columns"):
                for key, info in self._algo_metadata["data_columns"].items():
                    display = f"{info['label']} ({info['unit']})" if info["unit"] else info["label"]
                    self.x_col_combo.addItem(display, key)
                    self.y_col_combo.addItem(display, key)
                
                # Set defaults
                default_x = self._algo_metadata.get("default_x")
                default_y = self._algo_metadata.get("default_y")
                if default_x:
                    idx = self.x_col_combo.findData(default_x)
                    if idx >= 0:
                        self.x_col_combo.setCurrentIndex(idx)
                if default_y:
                    idx = self.y_col_combo.findData(default_y)
                    if idx >= 0:
                        self.y_col_combo.setCurrentIndex(idx)
            
            self.x_col_combo.currentIndexChanged.connect(self._auto_populate_labels)
            self.y_col_combo.currentIndexChanged.connect(self._auto_populate_labels)
            
            form.addRow("X-Axis Data:", self.x_col_combo)
            form.addRow("Y-Axis Data:", self.y_col_combo)
            
            self.color_by_combo = QComboBox()
            for field_key, field_label in self.GROUP_BY_FIELDS:
                self.color_by_combo.addItem(field_label, field_key)
            form.addRow("Color / Legend By:", self.color_by_combo)
        
        # Wrap the form in a widget and add to group
        form_widget = QWidget()
        form_widget.setLayout(form)
        self.data_mapping_layout.addWidget(form_widget)
    
    def _rebuild_params(self):
        """Rebuild extraction parameter overrides from algorithm metadata."""
        # Clear existing
        while self.params_layout.count():
            child = self.params_layout.takeAt(0)
            if child is None:
                continue
            w = child.widget()
            if w:
                w.deleteLater()
        
        self._param_inputs = {}
        
        if not self._algo_metadata or not self._algo_metadata.get("parameters"):
            self.params_group.setVisible(False)
            return
        
        self.params_group.setVisible(True)
        
        for param_name, info in self._algo_metadata["parameters"].items():
            label_text = info["label"]
            if info.get("unit"):
                label_text += f" ({info['unit']})"
            
            spin = QDoubleSpinBox()
            spin.setRange(0, 100000)
            spin.setDecimals(3)
            spin.setValue(info["default"])
            spin.setSingleStep(0.1)
            
            self._param_inputs[param_name] = spin
            self.params_layout.addRow(f"{label_text}:", spin)
    
    def update_group_colors(self, group_names):
        """
        Populate the per-group color override buttons.
        Called after data is loaded and groups are known.
        
        Args:
            group_names: List of group name strings.
        """
        # Clear existing
        while self.group_colors_layout.count():
            child = self.group_colors_layout.takeAt(0)
            if child is None:
                continue
            w = child.widget()
            if w:
                w.deleteLater()
        
        self._group_color_buttons = {}
        
        if not group_names:
            self.group_colors_label.setText("No groups detected yet.")
            self.group_colors_label.setVisible(True)
            return
        
        self.group_colors_label.setText(f"Color overrides ({len(group_names)} groups):")
        
        palette_name = self.palette_combo.currentText()
        
        for i, name in enumerate(group_names):
            default_color = graph_builder.get_color_for_index(palette_name, i)
            btn = ColorButton(default_color)
            self._group_color_buttons[name] = btn
            self.group_colors_layout.addRow(f"{name}:", btn)
    
    # ──────────────────────────────────────────────────────────────────────
    # Settings Collection
    # ──────────────────────────────────────────────────────────────────────
    
    def get_settings(self):
        """Collect all current UI values into a settings dict."""
        is_bar = self.chart_type_combo.currentIndex() == 1
        
        settings = graph_builder.get_default_settings()
        settings["chart_type"] = "bar" if is_bar else "line"
        
        # Data mapping
        if is_bar:
            metric_combo = getattr(self, 'metric_combo', None)
            group_by_combo = getattr(self, 'group_by_combo', None)
            aggregation_combo = getattr(self, 'aggregation_combo', None)
            error_bars_cb = getattr(self, 'error_bars_cb', None)
            error_type_combo = getattr(self, 'error_type_combo', None)
            
            settings["data_mapping"]["metric"] = metric_combo.currentData() if metric_combo else ""
            settings["data_mapping"]["group_by"] = group_by_combo.currentData() if group_by_combo else "primary_material"
            settings["data_mapping"]["aggregation"] = aggregation_combo.currentText() if aggregation_combo else "mean"
            settings["data_mapping"]["error_bars"] = error_bars_cb.isChecked() if error_bars_cb else False
            settings["data_mapping"]["error_type"] = error_type_combo.currentText() if error_type_combo else "std"
        else:
            x_combo = getattr(self, 'x_col_combo', None)
            y_combo = getattr(self, 'y_col_combo', None)
            color_combo = getattr(self, 'color_by_combo', None)
            
            settings["data_mapping"]["x_column"] = x_combo.currentData() if x_combo else ""
            settings["data_mapping"]["y_column"] = y_combo.currentData() if y_combo else ""
            settings["data_mapping"]["color_by"] = color_combo.currentData() if color_combo else "file_name"
        
        # Appearance
        settings["appearance"]["title"] = self.title_input.text()
        settings["appearance"]["title_font_size"] = self.title_font_size.value()
        settings["appearance"]["x_label"] = self.x_label_input.text()
        settings["appearance"]["x_label_font_size"] = self.x_label_font_size.value()
        settings["appearance"]["y_label"] = self.y_label_input.text()
        settings["appearance"]["y_label_font_size"] = self.y_label_font_size.value()
        settings["appearance"]["tick_font_size"] = self.tick_font_size.value()
        settings["appearance"]["legend_font_size"] = self.legend_font_size.value()
        settings["appearance"]["show_grid_x"] = self.show_grid_x.isChecked()
        settings["appearance"]["show_grid_y"] = self.show_grid_y.isChecked()
        settings["appearance"]["show_legend"] = self.show_legend_cb.isChecked()
        
        # Axis Limits
        settings["axis_limits"] = {
            "x_enabled": self.x_lim_cb.isChecked(),
            "x_min": self.x_min_spin.value(),
            "x_max": self.x_max_spin.value(),
            "y_enabled": self.y_lim_cb.isChecked(),
            "y_min": self.y_min_spin.value(),
            "y_max": self.y_max_spin.value()
        }
        
        # Colors
        settings["colors"]["palette"] = self.palette_combo.currentText()
        settings["colors"]["background"] = self.bg_color_btn.get_color()
        settings["colors"]["plot_area"] = self.plot_area_color_btn.get_color()
        settings["colors"]["overrides"] = {
            name: btn.get_color()
            for name, btn in self._group_color_buttons.items()
        }
        
        # Line style
        settings["line_style"]["line_width"] = self.line_width_spin.value()
        settings["line_style"]["dash"] = self.line_dash_combo.currentText()
        settings["line_style"]["marker_size"] = self.marker_size_spin.value()
        settings["line_style"]["marker_symbol"] = self.marker_symbol_combo.currentText()
        settings["line_style"]["show_markers"] = self.show_markers_cb.isChecked()
        settings["line_style"]["downsample"] = self.downsample_cb.isChecked()
        settings["line_style"]["max_points"] = self.max_points_spin.value()
        
        # Bar style
        settings["bar_style"]["bar_width"] = self.bar_width_spin.value()
        settings["bar_style"]["outline_width"] = self.bar_outline_width_spin.value()
        settings["bar_style"]["outline_color"] = self.bar_outline_color_btn.get_color()
        settings["bar_style"]["group_mode"] = self.bar_group_mode_combo.currentText()
        
        # Border style
        settings["border_style"]["axis_line_width"] = self.axis_line_width_spin.value()
        settings["border_style"]["axis_line_color"] = self.axis_line_color_btn.get_color()
        settings["border_style"]["show_border"] = self.show_border_cb.isChecked()
        settings["border_style"]["border_width"] = self.border_width_spin.value()
        
        return settings
    
    def get_param_overrides(self):
        """Get the extraction parameter overrides from the UI."""
        overrides = {}
        for param_name, spin in getattr(self, '_param_inputs', {}).items():
            overrides[param_name] = spin.value()
        return overrides
    
    def apply_settings(self, settings):
        """Load settings from a dict into the UI controls."""
        # Chart type
        chart_type = settings.get("chart_type", "line")
        self.chart_type_combo.setCurrentIndex(1 if chart_type == "bar" else 0)
        
        # Appearance
        app = settings.get("appearance", {})
        self.title_input.setText(app.get("title", ""))
        self.title_font_size.setValue(app.get("title_font_size", 20))
        self.x_label_input.setText(app.get("x_label", ""))
        self.x_label_font_size.setValue(app.get("x_label_font_size", 14))
        self.y_label_input.setText(app.get("y_label", ""))
        self.y_label_font_size.setValue(app.get("y_label_font_size", 14))
        self.tick_font_size.setValue(app.get("tick_font_size", 12))
        self.legend_font_size.setValue(app.get("legend_font_size", 12))
        self.show_grid_x.setChecked(app.get("show_grid_x", True))
        self.show_grid_y.setChecked(app.get("show_grid_y", True))
        self.show_legend_cb.setChecked(app.get("show_legend", True))
        
        # Axis Limits
        al = settings.get("axis_limits", {})
        self.x_lim_cb.setChecked(al.get("x_enabled", False))
        self.x_min_spin.setValue(al.get("x_min", 0.0))
        self.x_max_spin.setValue(al.get("x_max", 100.0))
        self.y_lim_cb.setChecked(al.get("y_enabled", False))
        self.y_min_spin.setValue(al.get("y_min", 0.0))
        self.y_max_spin.setValue(al.get("y_max", 100.0))
        
        # Colors
        clr = settings.get("colors", {})
        palette = clr.get("palette", "Default")
        idx = self.palette_combo.findText(palette)
        if idx >= 0:
            self.palette_combo.setCurrentIndex(idx)
        self.bg_color_btn.set_color(clr.get("background", "#ffffff"))
        self.plot_area_color_btn.set_color(clr.get("plot_area", "#ffffff"))
        
        # Line style
        ls = settings.get("line_style", {})
        self.line_width_spin.setValue(ls.get("line_width", 2.0))
        dash_idx = self.line_dash_combo.findText(ls.get("dash", "solid"))
        if dash_idx >= 0:
            self.line_dash_combo.setCurrentIndex(dash_idx)
        self.marker_size_spin.setValue(ls.get("marker_size", 4))
        sym_idx = self.marker_symbol_combo.findText(ls.get("marker_symbol", "circle"))
        if sym_idx >= 0:
            self.marker_symbol_combo.setCurrentIndex(sym_idx)
        self.show_markers_cb.setChecked(ls.get("show_markers", True))
        self.downsample_cb.setChecked(ls.get("downsample", True))
        self.max_points_spin.setValue(ls.get("max_points", 1000))
        
        # Bar style
        bs = settings.get("bar_style", {})
        self.bar_width_spin.setValue(bs.get("bar_width", 0.8))
        self.bar_outline_width_spin.setValue(bs.get("outline_width", 1))
        self.bar_outline_color_btn.set_color(bs.get("outline_color", "#000000"))
        gm_idx = self.bar_group_mode_combo.findText(bs.get("group_mode", "group"))
        if gm_idx >= 0:
            self.bar_group_mode_combo.setCurrentIndex(gm_idx)
        
        # Border style
        brd = settings.get("border_style", {})
        self.axis_line_width_spin.setValue(brd.get("axis_line_width", 1))
        self.axis_line_color_btn.set_color(brd.get("axis_line_color", "#000000"))
        self.show_border_cb.setChecked(brd.get("show_border", True))
        self.border_width_spin.setValue(brd.get("border_width", 1))
        
        # Data mapping — need to set combo values after rebuild
        dm = settings.get("data_mapping", {})
        is_bar = chart_type == "bar"
        
        if is_bar:
            metric_combo = getattr(self, 'metric_combo', None)
            if metric_combo and dm.get("metric"):
                idx = metric_combo.findData(dm["metric"])
                if idx >= 0:
                    metric_combo.setCurrentIndex(idx)
            
            group_combo = getattr(self, 'group_by_combo', None)
            if group_combo and dm.get("group_by"):
                idx = group_combo.findData(dm["group_by"])
                if idx >= 0:
                    group_combo.setCurrentIndex(idx)
            
            agg_combo = getattr(self, 'aggregation_combo', None)
            if agg_combo and dm.get("aggregation"):
                idx = agg_combo.findText(dm["aggregation"])
                if idx >= 0:
                    agg_combo.setCurrentIndex(idx)
            
            error_cb = getattr(self, 'error_bars_cb', None)
            if error_cb:
                error_cb.setChecked(dm.get("error_bars", False))
            
            err_type = getattr(self, 'error_type_combo', None)
            if err_type and dm.get("error_type"):
                idx = err_type.findText(dm["error_type"])
                if idx >= 0:
                    err_type.setCurrentIndex(idx)
        else:
            x_combo = getattr(self, 'x_col_combo', None)
            if x_combo and dm.get("x_column"):
                idx = x_combo.findData(dm["x_column"])
                if idx >= 0:
                    x_combo.setCurrentIndex(idx)
            
            y_combo = getattr(self, 'y_col_combo', None)
            if y_combo and dm.get("y_column"):
                idx = y_combo.findData(dm["y_column"])
                if idx >= 0:
                    y_combo.setCurrentIndex(idx)
            
            color_combo = getattr(self, 'color_by_combo', None)
            if color_combo and dm.get("color_by"):
                idx = color_combo.findData(dm["color_by"])
                if idx >= 0:
                    color_combo.setCurrentIndex(idx)
    
    # ──────────────────────────────────────────────────────────────────────
    # Actions
    # ──────────────────────────────────────────────────────────────────────
    
    def _on_apply(self):
        """Emit the apply signal with current settings."""
        self.apply_requested.emit(self.get_settings())
    
    def _save_template(self):
        """Save current settings to a JSON file in GraphSettingsTemplates/."""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        templates_dir = os.path.join(base_dir, "GraphSettingsTemplates")
        os.makedirs(templates_dir, exist_ok=True)
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Graph Template", templates_dir, "JSON Files (*.json)"
        )
        if file_path:
            if not file_path.endswith(".json"):
                file_path += ".json"
            
            settings = self.get_settings()
            
            with open(file_path, "w") as f:
                json.dump(settings, f, indent=4)
            
            QMessageBox.information(self, "Saved", f"Template saved:\n{os.path.basename(file_path)}")
    
    def _load_template(self):
        """Load settings from a JSON template file."""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        templates_dir = os.path.join(base_dir, "GraphSettingsTemplates")
        os.makedirs(templates_dir, exist_ok=True)
        
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Load Graph Template", templates_dir, "JSON Files (*.json)"
        )
        if file_path and os.path.exists(file_path):
            try:
                with open(file_path, "r") as f:
                    settings = json.load(f)
                self.apply_settings(settings)
                QMessageBox.information(
                    self, "Loaded", f"Template loaded:\n{os.path.basename(file_path)}"
                )
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load template:\n{e}")


def _clear_layout(layout):
    """Recursively clear all items from a layout."""
    while layout.count():
        child = layout.takeAt(0)
        if child is None:
            continue
        w = child.widget()
        if w:
            w.deleteLater()
        else:
            lo = child.layout()
            if lo:
                _clear_layout(lo)
