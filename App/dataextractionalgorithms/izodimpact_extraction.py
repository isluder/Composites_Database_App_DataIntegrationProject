import pandas as pd
import numpy as np
from scipy.signal import savgol_filter

class IzodImpactExtraction:
    """Extraction algorithm for Izod impact test data."""

    METRICS_INFO = {
        "peak_force_n": {"label": "Peak Force", "unit": "N"},
        "energy_at_peak_j": {"label": "Energy at Peak", "unit": "J"},
        "total_absorbed_energy_j": {"label": "Total Absorbed Energy", "unit": "J"},
        "izod_impact_strength_j_m": {"label": "Izod Impact Strength", "unit": "J/m"},
        "izod_impact_strength_kj_m2": {"label": "Izod Impact Strength", "unit": "kJ/m²"},
    }

    DATA_COLUMNS = {
        "Time": {"label": "Time", "unit": "s"},
        "Force": {"label": "Force", "unit": "N"},
        "Smoothed_Force": {"label": "Smoothed Force", "unit": "N"},
        "Calculated energy": {"label": "Calculated Energy", "unit": "J"},
    }

    DEFAULT_X = "Time"
    DEFAULT_Y = "Smoothed_Force"

    PARAMETERS = {
        "thickness": {"label": "Thickness", "unit": "mm", "default": 4.0},
        "width": {"label": "Width", "unit": "mm", "default": 14.0},
        "smoothing_window": {"label": "Smoothing Window", "unit": "points", "default": 101},
    }

    def __init__(self, thickness=4.0, width=14.0, smoothing_window=101):
        self.thickness = thickness
        self.width = width
        self.smoothing_window = smoothing_window

    def extract(self, file_path):
        df = pd.read_csv(file_path)

        # Drop the units row if it exists
        if df.iloc[0].astype(str).str.contains(r'\(|\[|[a-zA-Z]').any():
            df = df.drop(0).reset_index(drop=True)

        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        # Forward fill energy instead of dropping so we don't lose the whole curve
        if 'Calculated energy' in df.columns:
            df['Calculated energy'] = df['Calculated energy'].ffill().bfill()
        
        df = df.dropna(subset=['Force']).reset_index(drop=True)

        df['Time'] = df['Time'] - df['Time'].iloc[0]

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

        energy_at_peak = df.loc[idx_peak, 'Calculated energy']

        total_energy = df['Calculated energy'].max()

        thickness_m = self.thickness / 1000  
        izod_impact_strength = total_energy / thickness_m

        area_m2 = (self.thickness / 1000) * (self.width / 1000)
        izod_impact_kjm2 = (total_energy / 1000) / area_m2

        return {
            "metrics": {
                "peak_force_n": peak_force,
                "energy_at_peak_j": energy_at_peak,
                "total_absorbed_energy_j": total_energy,
                "izod_impact_strength_j_m": izod_impact_strength,
                "izod_impact_strength_kj_m2": izod_impact_kjm2,
            },
            "data": {
                "df": df,
            },
            "plot_metadata": {
                "time_at_peak": time_at_peak,
                "idx_peak": idx_peak,
                "idx_total": df['Calculated energy'].idxmax() if 'Calculated energy' in df.columns else None
            }
        }
