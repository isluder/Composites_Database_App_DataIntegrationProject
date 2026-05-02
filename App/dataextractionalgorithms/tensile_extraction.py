import pandas as pd
import numpy as np

class TensileExtraction:
    """Extraction algorithm for tensile test data."""

    # Human-readable info for each scalar metric key
    METRICS_INFO = {
        "uts_mpa": {"label": "Ultimate Tensile Strength", "unit": "MPa"},
        "failure_strain": {"label": "Failure Strain", "unit": "mm/mm"},
        "elastic_modulus_mpa": {"label": "Elastic Modulus", "unit": "MPa"},
        "elastic_modulus_gpa": {"label": "Elastic Modulus", "unit": "GPa"},
        "yield_strength_02_offset_mpa": {"label": "Yield Strength (0.2% Offset)", "unit": "MPa"},
        "yield_strain": {"label": "Yield Strain", "unit": "mm/mm"},
    }

    # Canonical columns available in the output DataFrame
    DATA_COLUMNS = {
        "Displacement": {"label": "Displacement", "unit": "mm"},
        "Force": {"label": "Force", "unit": "kN"},
        "Strain": {"label": "Strain", "unit": "mm/mm"},
        "Stress_MPa": {"label": "Stress", "unit": "MPa"},
    }

    # Default X/Y pairing for quick plots
    DEFAULT_X = "Strain"
    DEFAULT_Y = "Stress_MPa"

    # Constructor parameters exposed for user override
    PARAMETERS = {
        "gauge_length": {"label": "Gauge Length", "unit": "mm", "default": 57.0},
        "width": {"label": "Width", "unit": "mm", "default": 13.0},
        "thickness": {"label": "Thickness", "unit": "mm", "default": 4.0},
        "load_threshold_percentage": {"label": "Load Threshold %", "unit": "", "default": 0.05},
        "search_upper_bound": {"label": "Search Upper Bound", "unit": "", "default": 0.25},
    }

    def __init__(self, gauge_length=57.0, width=13.0, thickness=4.0, load_threshold_percentage=0.05, search_upper_bound=0.25):
        self.gauge_length = gauge_length
        self.width = width
        self.thickness = thickness
        self.area = width * thickness
        self.load_threshold_percentage = load_threshold_percentage
        self.search_upper_bound = search_upper_bound

    def extract(self, file_path):
        df = pd.read_csv(file_path)

        # Smart Header Drop: If the second row contains units
        if df.iloc[0].astype(str).str.contains(r'\(|\[|[a-zA-Z]').any():
            df = df.drop(0).reset_index(drop=True)

        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        df = df.dropna(how='all').reset_index(drop=True)

        peak_force = df['Force'].max()
        force_threshold = peak_force * self.load_threshold_percentage

        start_idx = df[df['Force'] >= force_threshold].index.min()
        if pd.isna(start_idx):
            start_idx = 0  

        df = df.iloc[int(start_idx):].reset_index(drop=True)

        # Tare the machine
        df['Displacement'] = df['Displacement'] - df['Displacement'].iloc[0]
        df['Force'] = df['Force'] - df['Force'].iloc[0]

        df['Strain'] = df['Displacement'] / self.gauge_length
        df['Stress_MPa'] = (df['Force'] * 1000) / self.area

        uts = df['Stress_MPa'].max()
        failure_strain = df['Strain'].max()

        limit_stress = uts * self.search_upper_bound
        search_df = df[df['Stress_MPa'] <= limit_stress].reset_index(drop=True)

        window_size = max(5, int(len(search_df) * 0.05))

        best_slope = 0
        best_r_squared = 0
        best_end = 0

        for end_idx in range(window_size, len(search_df)):
            window = search_df.iloc[0 : end_idx]
            
            x = window['Strain'].values
            y = window['Stress_MPa'].values
            
            if np.sum(x**2) == 0:
                continue

            # Zero-Intercept Linear Regression
            slope = np.sum(x * y) / np.sum(x**2)
            
            y_pred = slope * x
            ss_res = np.sum((y - y_pred)**2)
            ss_tot = np.sum((y - np.mean(y))**2)
            r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
            
            if r_squared >= 0.99:
                best_slope = slope
                best_r_squared = r_squared
                best_end = end_idx
            elif best_r_squared > 0 and r_squared < 0.99:
                break 

        yield_stress = np.nan
        yield_strain = np.nan

        if best_slope > 0:
            df['Offset_Stress'] = best_slope * (df['Strain'] - 0.002)
            valid_region = df[df['Strain'] > 0.002]
            crossings = valid_region[valid_region['Stress_MPa'] <= valid_region['Offset_Stress']]
            
            if not crossings.empty:
                yield_idx = crossings.index.min()
                yield_stress = df.loc[yield_idx, 'Stress_MPa']
                yield_strain = df.loc[yield_idx, 'Strain']

        elastic_modulus_mpa = best_slope if best_slope > 0 else None
        elastic_modulus_gpa = best_slope / 1000 if best_slope > 0 else None

        return {
            "metrics": {
                "uts_mpa": uts,
                "failure_strain": failure_strain,
                "elastic_modulus_mpa": elastic_modulus_mpa,
                "elastic_modulus_gpa": elastic_modulus_gpa,
                "yield_strength_02_offset_mpa": yield_stress if pd.notna(yield_stress) else None,
                "yield_strain": yield_strain if pd.notna(yield_strain) else None,
            },
            "data": {
                "df": df,
                "search_df": search_df,
            },
            "plot_metadata": {
                "best_slope": best_slope,
                "best_end": best_end,
                "search_upper_bound": self.search_upper_bound
            }
        }
