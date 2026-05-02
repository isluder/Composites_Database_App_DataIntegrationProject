"""
Graph Builder
=============
Pure logic module that takes settings + data and returns a Plotly Figure.
Handles both bar charts and line/scatter plots with full customization.
"""

import plotly.graph_objects as go
import numpy as np
import pandas as pd

# Default color palettes
COLOR_PALETTES = {
    "Default": [
        "#636EFA", "#EF553B", "#00CC96", "#AB63FA", "#FFA15A",
        "#19D3F3", "#FF6692", "#B6E880", "#FF97FF", "#FECB52",
    ],
    "Colorblind-Friendly": [
        "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#F0E442",
        "#56B4E9", "#E69F00", "#000000",
    ],
    "Viridis": [
        "#440154", "#482878", "#3E4989", "#31688E", "#26828E",
        "#1F9E89", "#35B779", "#6DCD59", "#B4DE2C", "#FDE725",
    ],
    "Plotly": [
        "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
        "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
    ],
    "Earth Tones": [
        "#8B4513", "#A0522D", "#CD853F", "#DEB887", "#D2691E",
        "#B8860B", "#DAA520", "#808000", "#556B2F", "#6B8E23",
    ],
}


def get_color_for_index(palette_name, index, overrides=None, group_name=None):
    """Get a color for a given index, checking overrides first."""
    if overrides and group_name and group_name in overrides:
        return overrides[group_name]
    
    palette = COLOR_PALETTES.get(palette_name, COLOR_PALETTES["Default"])
    return palette[index % len(palette)]


def build_bar_chart(metrics_df, settings):
    """
    Build a bar chart from collected metrics.
    
    Args:
        metrics_df: DataFrame from collect_metrics() with metadata + metric columns.
        settings: Dict of all graph settings from the Customize tab.
    
    Returns:
        plotly.graph_objects.Figure
    """
    if metrics_df.empty:
        return _empty_figure("No data to plot")
    
    data_settings = settings.get("data_mapping", {})
    metric_col = data_settings.get("metric", "")
    group_by = data_settings.get("group_by", "file_name")
    aggregation = data_settings.get("aggregation", "mean")
    show_error = data_settings.get("error_bars", False)
    error_type = data_settings.get("error_type", "std")
    
    appearance = settings.get("appearance", {})
    colors = settings.get("colors", {})
    bar_style = settings.get("bar_style", {})
    border_style = settings.get("border_style", {})
    
    palette_name = colors.get("palette", "Default")
    color_overrides = colors.get("overrides", {})
    
    if metric_col not in metrics_df.columns:
        return _empty_figure(f"Metric '{metric_col}' not found in data")
    
    # Drop rows where the metric is NaN/None
    plot_df = metrics_df.dropna(subset=[metric_col]).copy()
    if plot_df.empty:
        return _empty_figure(f"No valid data for metric '{metric_col}'")
    
    fig = go.Figure()
    
    if aggregation == "individual":
        # One bar per sample
        labels = plot_df.get("file_name", plot_df.index.astype(str))
        values = plot_df[metric_col]
        
        bar_colors = [
            get_color_for_index(palette_name, i, color_overrides, str(labels.iloc[i]))
            for i in range(len(labels))
        ]
        
        fig.add_trace(go.Bar(
            x=labels,
            y=values,
            marker_color=bar_colors,
            marker_line_width=bar_style.get("outline_width", 1),
            marker_line_color=bar_style.get("outline_color", "#000000"),
            width=bar_style.get("bar_width", 0.8),
        ))
    else:
        # Grouped / aggregated bars
        grouped = plot_df.groupby(group_by, dropna=False)
        
        group_names = []
        group_means = []
        group_errors = []
        
        for gname, gdf in grouped:
            group_names.append(str(gname) if gname else "N/A")
            vals = gdf[metric_col].dropna()
            
            if aggregation == "mean":
                group_means.append(vals.mean())
            elif aggregation == "median":
                group_means.append(vals.median())
            elif aggregation == "max":
                group_means.append(vals.max())
            elif aggregation == "min":
                group_means.append(vals.min())
            else:
                group_means.append(vals.mean())
            
            # Error bars
            if show_error and len(vals) > 1:
                if error_type == "std":
                    group_errors.append(vals.std())
                elif error_type == "sem":
                    group_errors.append(vals.sem())
                elif error_type == "range":
                    group_errors.append((vals.max() - vals.min()) / 2)
                else:
                    group_errors.append(0)
            else:
                group_errors.append(0)
        
        bar_colors = [
            get_color_for_index(palette_name, i, color_overrides, name)
            for i, name in enumerate(group_names)
        ]
        
        error_y_dict = None
        if show_error and any(e > 0 for e in group_errors):
            error_y_dict = dict(type="data", array=group_errors, visible=True)
        
        fig.add_trace(go.Bar(
            x=group_names,
            y=group_means,
            marker_color=bar_colors,
            marker_line_width=bar_style.get("outline_width", 1),
            marker_line_color=bar_style.get("outline_color", "#000000"),
            width=bar_style.get("bar_width", 0.8),
            error_y=error_y_dict,
        ))
    
    # Apply layout settings
    _apply_layout(fig, settings, is_bar=True)
    
    fig.update_layout(
        barmode=bar_style.get("group_mode", "group"),
    )
    
    return fig


def build_line_chart(curve_data, settings):
    """
    Build a line/scatter chart from curve data.
    
    Args:
        curve_data: List of (metadata_dict, dataframe) tuples from collect_curve_data().
        settings: Dict of all graph settings from the Customize tab.
    
    Returns:
        plotly.graph_objects.Figure
    """
    if not curve_data:
        return _empty_figure("No curve data to plot")
    
    data_settings = settings.get("data_mapping", {})
    x_col = data_settings.get("x_column", "")
    y_col = data_settings.get("y_column", "")
    color_by = data_settings.get("color_by", "file_name")
    
    appearance = settings.get("appearance", {})
    colors = settings.get("colors", {})
    line_style = settings.get("line_style", {})
    border_style = settings.get("border_style", {})
    
    palette_name = colors.get("palette", "Default")
    color_overrides = colors.get("overrides", {})
    
    fig = go.Figure()
    
    # Group curves by the selected color_by field
    groups = {}
    for metadata, df in curve_data:
        group_key = str(metadata.get(color_by, "Unknown"))
        if group_key not in groups:
            groups[group_key] = []
        groups[group_key].append((metadata, df))
    
    trace_idx = 0
    show_markers = line_style.get("show_markers", True)
    marker_size = line_style.get("marker_size", 4)
    marker_symbol = line_style.get("marker_symbol", "circle")
    line_width = line_style.get("line_width", 2)
    dash_style = line_style.get("dash", "solid")
    downsample = line_style.get("downsample", True)
    max_points = line_style.get("max_points", 1000)
    
    mode = "lines+markers" if show_markers else "lines"
    
    for group_name, group_curves in groups.items():
        color = get_color_for_index(palette_name, trace_idx, color_overrides, group_name)
        
        for i, (metadata, df) in enumerate(group_curves):
            if x_col not in df.columns or y_col not in df.columns:
                continue
            
            plot_df = df
            if downsample and len(plot_df) > max_points:
                step = len(plot_df) // max_points
                sampled = plot_df.iloc[::step]
                
                # Preserve min/max to maintain accurate peaks
                try:
                    valid_y = plot_df[y_col].dropna()
                    if not valid_y.empty:
                        idxmax = valid_y.idxmax()
                        idxmin = valid_y.idxmin()
                        critical_indices = {plot_df.index[0], plot_df.index[-1], idxmax, idxmin}
                        missing_indices = critical_indices - set(sampled.index)
                        
                        if missing_indices:
                            critical_df = plot_df.loc[list(missing_indices)]
                            sampled = pd.concat([sampled, critical_df]).sort_index()
                except Exception as e:
                    print(f"Downsampling critical index extraction failed: {e}")
                    
                plot_df = sampled
            
            # Show legend entry only for first curve in group
            show_legend = (i == 0)
            name = group_name if i == 0 else f"{group_name} ({metadata.get('file_name', '')})"
            
            fig.add_trace(go.Scatter(
                x=plot_df[x_col],
                y=plot_df[y_col],
                mode=mode,
                name=name,
                legendgroup=group_name,
                showlegend=show_legend,
                line=dict(
                    color=color,
                    width=line_width,
                    dash=dash_style,
                ),
                marker=dict(
                    size=marker_size,
                    symbol=marker_symbol,
                    color=color,
                ),
                hovertemplate=(
                    f"<b>{metadata.get('file_name', '')}</b><br>"
                    f"{x_col}: %{{x:.4f}}<br>"
                    f"{y_col}: %{{y:.4f}}<br>"
                    f"<extra>{group_name}</extra>"
                ),
            ))
        
        trace_idx += 1
    
    # Apply layout settings
    _apply_layout(fig, settings, is_bar=False)
    
    return fig


def _apply_layout(fig, settings, is_bar=False):
    """Apply common layout settings to any figure."""
    appearance = settings.get("appearance", {})
    colors = settings.get("colors", {})
    border_style = settings.get("border_style", {})
    
    title_text = appearance.get("title", "")
    title_font_size = appearance.get("title_font_size", 20)
    x_label = appearance.get("x_label", "")
    x_label_font_size = appearance.get("x_label_font_size", 14)
    y_label = appearance.get("y_label", "")
    y_label_font_size = appearance.get("y_label_font_size", 14)
    tick_font_size = appearance.get("tick_font_size", 12)
    legend_font_size = appearance.get("legend_font_size", 12)
    show_grid_x = appearance.get("show_grid_x", True)
    show_grid_y = appearance.get("show_grid_y", True)
    show_legend = appearance.get("show_legend", True)
    
    bg_color = colors.get("background", "#ffffff")
    plot_color = colors.get("plot_area", "#ffffff")
    
    axis_line_width = border_style.get("axis_line_width", 1)
    axis_line_color = border_style.get("axis_line_color", "#000000")
    show_border = border_style.get("show_border", True)
    border_width = border_style.get("border_width", 1)
    
    # Axis limits
    axis_limits = settings.get("axis_limits", {})
    x_range = [axis_limits["x_min"], axis_limits["x_max"]] if axis_limits.get("x_enabled") else None
    y_range = [axis_limits["y_min"], axis_limits["y_max"]] if axis_limits.get("y_enabled") else None

    fig.update_layout(
        title=dict(
            text=title_text,
            font=dict(size=title_font_size),
            x=0.5,
            xanchor="center",
        ),
        xaxis=dict(
            title=dict(text=x_label, font=dict(size=x_label_font_size)),
            tickfont=dict(size=tick_font_size),
            showgrid=show_grid_x,
            showline=show_border,
            linewidth=axis_line_width,
            linecolor=axis_line_color,
            mirror=show_border,
            range=x_range,
        ),
        yaxis=dict(
            title=dict(text=y_label, font=dict(size=y_label_font_size)),
            tickfont=dict(size=tick_font_size),
            showgrid=show_grid_y,
            showline=show_border,
            linewidth=axis_line_width,
            linecolor=axis_line_color,
            mirror=show_border,
            range=y_range,
        ),
        showlegend=show_legend,
        legend=dict(font=dict(size=legend_font_size)),
        paper_bgcolor=bg_color,
        plot_bgcolor=plot_color,
        margin=dict(l=80, r=40, t=60, b=60),
        hovermode="closest",
    )


def _empty_figure(message="No data"):
    """Create an empty figure with a centered message."""
    fig = go.Figure()
    fig.update_layout(
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        annotations=[
            dict(
                text=message,
                xref="paper", yref="paper",
                x=0.5, y=0.5,
                showarrow=False,
                font=dict(size=20, color="gray"),
            )
        ],
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
    )
    return fig


def get_default_settings():
    """Returns a complete default settings dict for initializing the Customize tab."""
    return {
        "chart_type": "line",
        "data_mapping": {
            # Line/scatter defaults
            "x_column": "",
            "y_column": "",
            "color_by": "file_name",
            # Bar chart defaults
            "metric": "",
            "group_by": "primary_material",
            "aggregation": "mean",
            "error_bars": False,
            "error_type": "std",
        },
        "appearance": {
            "title": "",
            "title_font_size": 20,
            "x_label": "",
            "x_label_font_size": 14,
            "y_label": "",
            "y_label_font_size": 14,
            "tick_font_size": 12,
            "legend_font_size": 12,
            "show_grid_x": True,
            "show_grid_y": True,
            "show_legend": True,
        },
        "axis_limits": {
            "x_enabled": False,
            "x_min": 0.0,
            "x_max": 100.0,
            "y_enabled": False,
            "y_min": 0.0,
            "y_max": 100.0,
        },
        "colors": {
            "palette": "Default",
            "overrides": {},
            "background": "#ffffff",
            "plot_area": "#ffffff",
        },
        "line_style": {
            "line_width": 2.0,
            "dash": "solid",
            "marker_size": 4,
            "marker_symbol": "circle",
            "show_markers": True,
            "downsample": True,
            "max_points": 1000,
        },
        "bar_style": {
            "bar_width": 0.8,
            "outline_width": 1,
            "outline_color": "#000000",
            "group_mode": "group",
        },
        "border_style": {
            "axis_line_width": 1,
            "axis_line_color": "#000000",
            "show_border": True,
            "border_width": 1,
        },
    }
