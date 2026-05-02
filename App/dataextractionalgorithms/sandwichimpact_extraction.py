import pandas as pd
import numpy as np
from scipy.signal import savgol_filter

class SandwichImpactExtraction:
    """Extraction algorithm for sandwich panel impact test data."""

    METRICS_INFO = {
        "target_impact_energy_req_j": {"label": "Target Impact Energy (D7766)", "unit": "J"},
        "maximum_contact_force_n": {"label": "Maximum Contact Force", "unit": "N"},
        "displacement_at_p_max_mm": {"label": "Displacement at P_max", "unit": "mm"},
        "energy_to_p_max_j": {"label": "Energy to P_max", "unit": "J"},
        "maximum_deflection_mm": {"label": "Maximum Deflection", "unit": "mm"},
        "total_absorbed_energy_j": {"label": "Total Absorbed Energy", "unit": "J"},
    }

    DATA_COLUMNS = {
        "Time": {"label": "Time", "unit": "s"},
        "Force": {"label": "Force", "unit": "N"},
        "Smoothed_Force": {"label": "Smoothed Force", "unit": "N"},
        "Calculated energy": {"label": "Calculated Energy", "unit": "J"},
        "Calculated displacement": {"label": "Calculated Displacement", "unit": "mm"},
    }

    DEFAULT_X = "Time"
    DEFAULT_Y = "Smoothed_Force"

    PARAMETERS = {
        "facing_thickness": {"label": "Facing Thickness", "unit": "mm", "default": 2.0},
        "smoothing_window": {"label": "Smoothing Window", "unit": "points", "default": 101},
    }

    def __init__(self, facing_thickness=2.0, smoothing_window=101):
        self.facing_thickness = facing_thickness
        self.smoothing_window = smoothing_window

    def extract(self, file_path):
        # Dynamically find the header row by searching for 'Time' and 'Load'/'Force'
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
            
        skip_lines = 0
        for i, line in enumerate(lines):
            if "Time" in line and ("Load" in line or "Force" in line):
                skip_lines = i
                break
                
        df = pd.read_csv(file_path, skiprows=skip_lines)

        # Standardize column names
        rename_map = {}
        for col in df.columns:
            lower_col = col.lower()
            if 'time' in lower_col:
                rename_map[col] = 'Time'
            elif 'load' in lower_col or 'force' in lower_col:
                rename_map[col] = 'Force'
            elif 'displacement' in lower_col:
                rename_map[col] = 'Calculated displacement'
        
        df.rename(columns=rename_map, inplace=True)

        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
            
        # Calculate Energy if missing (Cumulative Trapezoidal Integration: Force * Displacement)
        if 'Calculated energy' not in df.columns and 'Force' in df.columns and 'Calculated displacement' in df.columns:
            from scipy.integrate import cumulative_trapezoid
            # Force (N) * Displacement (mm) = mJ -> / 1000 = J
            energy_mJ = cumulative_trapezoid(df['Force'].fillna(0), df['Calculated displacement'].fillna(0), initial=0)
            df['Calculated energy'] = energy_mJ / 1000.0

        if 'Calculated energy' in df.columns:
            df = df.dropna(subset=['Calculated energy']).reset_index(drop=True)
        else:
            df = df.dropna(subset=['Force']).reset_index(drop=True)

        df['Time'] = df['Time'] - df['Time'].iloc[0]

        if 'Calculated displacement' in df.columns:
            df['Calculated displacement'] = df['Calculated displacement'] - df['Calculated displacement'].iloc[0]

        actual_window = int(min(self.smoothing_window, len(df['Force']) - 1))
        if actual_window % 2 == 0:
            actual_window -= 1
            
        if actual_window >= 3:
            df['Smoothed_Force'] = savgol_filter(df['Force'], window_length=actual_window, polyorder=3)
        else:
            df['Smoothed_Force'] = df['Force']

        peak_force = df['Smoothed_Force'].max()
        idx_peak = df['Smoothed_Force'].idxmax()

        time_at_peak = df.loc[idx_peak, 'Time']
        disp_at_peak = df.loc[idx_peak, 'Calculated displacement'] if 'Calculated displacement' in df.columns else np.nan
        energy_at_peak = df.loc[idx_peak, 'Calculated energy']

        max_disp = df['Calculated displacement'].max() if 'Calculated displacement' in df.columns else np.nan
        total_energy = df['Calculated energy'].max()

        target_energy_d7766 = 6.7 * self.facing_thickness

        return {
            "metrics": {
                "target_impact_energy_req_j": target_energy_d7766,
                "maximum_contact_force_n": peak_force,
                "displacement_at_p_max_mm": disp_at_peak,
                "energy_to_p_max_j": energy_at_peak,
                "maximum_deflection_mm": max_disp,
                "total_absorbed_energy_j": total_energy,
            },
            "data": {
                "df": df,
            },
            "plot_metadata": {
                "time_at_peak": time_at_peak,
                "disp_at_peak": disp_at_peak,
                "energy_at_peak": energy_at_peak,
                "idx_total": df['Calculated energy'].idxmax() if 'Calculated energy' in df.columns else None
            }
        }
