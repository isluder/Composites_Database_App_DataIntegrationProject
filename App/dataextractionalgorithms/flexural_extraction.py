import pandas as pd
import numpy as np
from scipy.stats import linregress

class FlexuralExtraction:
    """Extraction algorithm for flexural (3-point bend) test data."""

    METRICS_INFO = {
        "flexural_strength_mpa": {"label": "Flexural Strength", "unit": "MPa"},
        "maximum_flexural_strain": {"label": "Max Flexural Strain", "unit": "mm/mm"},
        "flexural_modulus_mpa": {"label": "Flexural Modulus", "unit": "MPa"},
        "flexural_modulus_gpa": {"label": "Flexural Modulus", "unit": "GPa"},
    }

    DATA_COLUMNS = {
        "Displacement": {"label": "Displacement", "unit": "mm"},
        "Force": {"label": "Force", "unit": "kN"},
        "Flexural_Stress_MPa": {"label": "Flexural Stress", "unit": "MPa"},
        "Corrected_Flexural_Strain": {"label": "Corrected Flexural Strain", "unit": "mm/mm"},
    }

    DEFAULT_X = "Corrected_Flexural_Strain"
    DEFAULT_Y = "Flexural_Stress_MPa"

    PARAMETERS = {
        "span": {"label": "Support Span", "unit": "mm", "default": 64.0},
        "width": {"label": "Width", "unit": "mm", "default": 13.0},
        "thickness": {"label": "Thickness", "unit": "mm", "default": 4.0},
    }

    def __init__(self, span=64.0, width=13.0, thickness=4.0):
        self.span = span
        self.width = width
        self.thickness = thickness

    def extract(self, file_path):
        df = pd.read_csv(file_path)

        # Smart Header Drop: If the second row contains units
        if df.iloc[0].astype(str).str.contains(r'\(|\[|[a-zA-Z]').any():
            df = df.drop(0).reset_index(drop=True)

        # Convert strings to floats
        for col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        df = df.dropna(how='all').reset_index(drop=True)

        # Tare the machine to the first recorded point as a baseline
        df['Displacement'] = df['Displacement'] - df['Displacement'].iloc[0]
        df['Force'] = df['Force'] - df['Force'].iloc[0]

        # Flexural Stress calculation
        df['Flexural_Stress_MPa'] = (3 * (df['Force'] * 1000) * self.span) / (2 * self.width * (self.thickness**2))
        flexural_strength = df['Flexural_Stress_MPa'].max()

        # Tangent modulus logic
        search_df = df[df['Flexural_Stress_MPa'] <= flexural_strength * 0.4].reset_index(drop=True)
        window_size = max(5, int(len(search_df) * 0.05))

        best_m = 0
        best_intercept = 0
        best_r_squared = 0
        best_start = 0
        best_end = 0

        for i in range(len(search_df) - window_size):
            window = search_df.iloc[i : i + window_size]
            
            m, intercept, r_value, p_value, std_err = linregress(window['Displacement'], window['Force'])
            r_squared = r_value**2
            
            if m > best_m and r_squared >= 0.97:
                best_m = m
                best_intercept = intercept
                best_r_squared = r_squared
                best_start = i
                best_end = i + window_size

        flexural_modulus_mpa = None
        flexural_modulus_gpa = None

        if best_m > 0:
            m_newtons = best_m * 1000
            flexural_modulus_mpa = ((self.span**3) * m_newtons) / (4 * self.width * (self.thickness**3))
            flexural_modulus_gpa = flexural_modulus_mpa / 1000
            
            deflection_offset = -best_intercept / best_m
            df['Corrected_Deflection'] = df['Displacement'] - deflection_offset
            df['Corrected_Flexural_Strain'] = (6 * df['Corrected_Deflection'] * self.thickness) / (self.span**2)
            
            df_clean = df[df['Corrected_Deflection'] >= 0].reset_index(drop=True)
            max_strain = df_clean['Corrected_Flexural_Strain'].max()
        else:
            df['Corrected_Flexural_Strain'] = (6 * df['Displacement'] * self.thickness) / (self.span**2)
            df_clean = df
            max_strain = df_clean['Corrected_Flexural_Strain'].max()

        return {
            "metrics": {
                "flexural_strength_mpa": flexural_strength,
                "maximum_flexural_strain": max_strain,
                "flexural_modulus_mpa": flexural_modulus_mpa,
                "flexural_modulus_gpa": flexural_modulus_gpa,
            },
            "data": {
                "df": df,
                "search_df": search_df,
                "df_clean": df_clean,
            },
            "plot_metadata": {
                "best_start": best_start,
                "best_end": best_end,
                "best_m": best_m,
            }
        }
