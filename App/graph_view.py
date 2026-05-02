"""
Graph View Sub-Tab
==================
Embeds a QWebEngineView to render Plotly charts as interactive HTML.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtCore import QUrl, pyqtSignal


class GraphViewTab(QWidget):
    """Displays the rendered Plotly chart inside a QWebEngineView."""
    
    refresh_requested = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        self.main_layout = QVBoxLayout()
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Top bar with status and refresh button
        self.top_bar = QHBoxLayout()
        
        # Status label (shows briefly while loading)
        self.status_label = QLabel("")
        self.status_label.setStyleSheet(
            "color: #666; font-style: italic; padding: 4px; font-size: 12px;"
        )
        self.top_bar.addWidget(self.status_label)
        
        self.top_bar.addStretch()
        
        self.refresh_btn = QPushButton("🔄 Refresh Graph")
        self.refresh_btn.setStyleSheet(
            "background-color: #4CAF50; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 12px; border-radius: 4px;"
        )
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)
        self.top_bar.addWidget(self.refresh_btn)
        
        self.main_layout.addLayout(self.top_bar)
        
        # The main web view for Plotly HTML
        self.web_view = QWebEngineView()
        self.web_view.setMinimumHeight(400)
        self.main_layout.addWidget(self.web_view)
        
        self.setLayout(self.main_layout)
        
        # Show initial placeholder
        self.clear()
    
    def render_chart(self, fig):
        """
        Render a Plotly Figure in the web view.
        
        Args:
            fig: plotly.graph_objects.Figure instance.
        """
        try:
            # Convert Plotly figure to standalone HTML
            # include_plotlyjs='cdn' loads plotly.js from CDN (requires internet)
            # If offline needed, use include_plotlyjs=True to embed the full library
            html = fig.to_html(
                include_plotlyjs='cdn',
                full_html=True,
                config={
                    "responsive": True,
                    "displayModeBar": True,
                    "displaylogo": False,
                    "modeBarButtonsToAdd": [
                        "drawline", "drawrect", "eraseshape",
                    ],
                    "toImageButtonOptions": {
                        "format": "png",
                        "filename": "graph_export",
                        "height": 800,
                        "width": 1200,
                        "scale": 2,
                    },
                },
            )
            
            self.web_view.setHtml(html)
            self.status_label.setText("Chart rendered successfully.")
            
        except Exception as e:
            self.status_label.setText(f"Error rendering chart: {e}")
            self._show_error_html(str(e))
    
    def clear(self):
        """Reset the view to a placeholder state."""
        placeholder_html = """
        <html>
        <head>
            <style>
                body {
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    height: 100vh;
                    margin: 0;
                    background: #f8f9fa;
                    color: #6c757d;
                }
                .placeholder {
                    text-align: center;
                    padding: 40px;
                }
                h2 { font-weight: 300; font-size: 24px; margin-bottom: 8px; }
                p { font-size: 14px; opacity: 0.7; }
            </style>
        </head>
        <body>
            <div class="placeholder">
                <h2>📊 Graph Viewer</h2>
                <p>Run a query and click "Apply" in the Customize tab to generate a chart.</p>
            </div>
        </body>
        </html>
        """
        self.web_view.setHtml(placeholder_html)
        self.status_label.setText("")
    
    def _show_error_html(self, error_msg):
        """Show an error message in the web view."""
        html = f"""
        <html>
        <head>
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, sans-serif;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                    height: 100vh;
                    margin: 0;
                    background: #fff5f5;
                    color: #c53030;
                }}
                .error {{
                    text-align: center;
                    padding: 40px;
                    max-width: 600px;
                }}
                h2 {{ font-weight: 300; }}
                pre {{
                    background: #fed7d7;
                    padding: 16px;
                    border-radius: 8px;
                    text-align: left;
                    white-space: pre-wrap;
                    font-size: 12px;
                }}
            </style>
        </head>
        <body>
            <div class="error">
                <h2>⚠️ Chart Error</h2>
                <pre>{error_msg}</pre>
            </div>
        </body>
        </html>
        """
        self.web_view.setHtml(html)
