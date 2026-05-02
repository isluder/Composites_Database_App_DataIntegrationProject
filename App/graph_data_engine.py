"""
Graph Data Engine
=================
Bridges the database rows and extraction algorithms for the graphing system.
Handles dynamic import of algorithms, metric collection, and curve data assembly.
"""

import os
import importlib
import inspect
import pandas as pd

# Map algorithm file names to their class names
ALGORITHM_REGISTRY = {
    "tensile_extraction.py": ("dataextractionalgorithms.tensile_extraction", "TensileExtraction"),
    "flexural_extraction.py": ("dataextractionalgorithms.flexural_extraction", "FlexuralExtraction"),
    "izodimpact_extraction.py": ("dataextractionalgorithms.izodimpact_extraction", "IzodImpactExtraction"),
    "sandwichimpact_extraction.py": ("dataextractionalgorithms.sandwichimpact_extraction", "SandwichImpactExtraction"),
}


def get_algorithm_class(algorithm_name):
    """
    Given an algorithm file name (e.g. 'tensile_extraction.py'),
    dynamically import and return the extraction class.
    Returns None if the algorithm is not found.
    """
    if not algorithm_name:
        return None
    
    # Handle the case where the name may or may not have .py
    if not algorithm_name.endswith(".py"):
        algorithm_name += ".py"
    
    entry = ALGORITHM_REGISTRY.get(algorithm_name)
    if entry is None:
        return None
    
    module_path, class_name = entry
    try:
        mod = importlib.import_module(module_path)
        importlib.reload(mod)
        return getattr(mod, class_name)
    except (ImportError, AttributeError) as e:
        print(f"Error loading algorithm '{algorithm_name}': {e}")
        return None


def get_algorithm_metadata(algorithm_name):
    """
    Returns the class-level metadata (METRICS_INFO, DATA_COLUMNS, PARAMETERS, etc.)
    for a given algorithm WITHOUT running an extraction.
    
    Returns a dict with keys: metrics_info, data_columns, default_x, default_y, parameters
    Returns None if algorithm not found.
    """
    cls = get_algorithm_class(algorithm_name)
    if cls is None:
        return None
    
    return {
        "metrics_info": getattr(cls, "METRICS_INFO", {}),
        "data_columns": getattr(cls, "DATA_COLUMNS", {}),
        "default_x": getattr(cls, "DEFAULT_X", None),
        "default_y": getattr(cls, "DEFAULT_Y", None),
        "parameters": getattr(cls, "PARAMETERS", {}),
    }


def run_extraction(file_path, algorithm_name, param_overrides=None):
    """
    Runs a single extraction on a file using the named algorithm.
    
    Args:
        file_path: Path to the CSV data file.
        algorithm_name: Algorithm file name (e.g. 'tensile_extraction.py').
        param_overrides: Optional dict of {param_name: value} to override constructor defaults.
    
    Returns:
        The extraction result dict, or None if extraction fails.
    """
    cls = get_algorithm_class(algorithm_name)
    if cls is None:
        return None
    
    if not file_path or not os.path.exists(file_path):
        return None
    
    try:
        # Build constructor kwargs from defaults + overrides
        kwargs = {}
        params_info = getattr(cls, "PARAMETERS", {})
        for param_name, info in params_info.items():
            kwargs[param_name] = info["default"]
        
        if param_overrides:
            for k, v in param_overrides.items():
                if k in kwargs:
                    kwargs[k] = v
        
        extractor = cls(**kwargs)
        result = extractor.extract(file_path)
        return result
    except Exception as e:
        print(f"Extraction failed for '{file_path}' with '{algorithm_name}': {e}")
        return None


def collect_metrics(columns, rows, param_overrides=None, progress_callback=None, check_cancel_callback=None):
    """
    Iterates over queried database rows, runs extraction on each file,
    and collects scalar metrics into a DataFrame.
    
    Each row in the returned DataFrame contains:
        - All metadata columns from the DB (file_name, student, material, etc.)
        - All scalar metric values from the extraction
        - An '_algorithm' column with the algorithm name used
    
    Args:
        columns: List of column names from the DB query.
        rows: List of row tuples from the DB query.
        param_overrides: Optional dict of {param_name: value} for extraction.
    
    Returns:
        pandas DataFrame with one row per file.
    """
    results = []
    total = len(rows)
    
    for i, row in enumerate(rows):
        if check_cancel_callback and check_cancel_callback():
            break

        row_dict = dict(zip(columns, row))
        file_path = row_dict.get("file_path", "")
        algorithm_name = row_dict.get("extraction_algorithm", "")
        
        entry = {
            "file_name": row_dict.get("file_name", ""),
            "student": row_dict.get("student", ""),
            "project_title": row_dict.get("project_title", ""),
            "primary_material": row_dict.get("primary_material", ""),
            "secondary_material": row_dict.get("secondary_material", ""),
            "layup": row_dict.get("layup", ""),
            "test_conducted": row_dict.get("test_conducted", ""),
            "fixture": row_dict.get("fixture", ""),
            "extraction_algorithm": algorithm_name,
            "pivot_variable_1": row_dict.get("pivot_variable_1", ""),
            "pivot_variable_2": row_dict.get("pivot_variable_2", ""),
            "pivot_variable_3": row_dict.get("pivot_variable_3", ""),
        }
        
        extraction = run_extraction(file_path, algorithm_name, param_overrides)
        if extraction and "metrics" in extraction:
            for metric_key, metric_val in extraction["metrics"].items():
                entry[metric_key] = metric_val
        
        entry["_algorithm"] = algorithm_name
        results.append(entry)
        
        if progress_callback:
            progress_callback(i + 1, total)
    
    return pd.DataFrame(results) if results else pd.DataFrame()


def collect_curve_data(columns, rows, param_overrides=None, progress_callback=None, check_cancel_callback=None):
    """
    For line/scatter plots: runs extraction on each file and collects the 
    full DataFrame from data["df"], tagged with metadata.
    
    Returns:
        List of (metadata_dict, dataframe) tuples.
        metadata_dict contains file_name, materials, pivot vars, algorithm, etc.
    """
    curves = []
    total = len(rows)
    
    for i, row in enumerate(rows):
        if check_cancel_callback and check_cancel_callback():
            break

        row_dict = dict(zip(columns, row))
        file_path = row_dict.get("file_path", "")
        algorithm_name = row_dict.get("extraction_algorithm", "")
        
        metadata = {
            "file_name": row_dict.get("file_name", ""),
            "student": row_dict.get("student", ""),
            "project_title": row_dict.get("project_title", ""),
            "primary_material": row_dict.get("primary_material", ""),
            "secondary_material": row_dict.get("secondary_material", ""),
            "layup": row_dict.get("layup", ""),
            "test_conducted": row_dict.get("test_conducted", ""),
            "fixture": row_dict.get("fixture", ""),
            "extraction_algorithm": algorithm_name,
            "pivot_variable_1": row_dict.get("pivot_variable_1", ""),
            "pivot_variable_2": row_dict.get("pivot_variable_2", ""),
            "pivot_variable_3": row_dict.get("pivot_variable_3", ""),
        }
        
        extraction = run_extraction(file_path, algorithm_name, param_overrides)
        if extraction and "data" in extraction and "df" in extraction["data"]:
            df = extraction["data"]["df"]
            curves.append((metadata, df))
            
        if progress_callback:
            progress_callback(i + 1, total)
    
    return curves


def get_unique_algorithms(columns, rows):
    """
    Returns a set of unique extraction_algorithm values found in the query results.
    Used to detect mixed-algorithm scenarios.
    """
    algo_idx = columns.index("extraction_algorithm") if "extraction_algorithm" in columns else None
    if algo_idx is None:
        return set()
    return set(row[algo_idx] for row in rows if row[algo_idx])


def get_merged_metadata(algorithm_names):
    """
    For mixed-algorithm support: merges metadata from multiple algorithms.
    Returns combined metrics_info, data_columns, etc.
    Conflicts are tagged with the algorithm name.
    """
    merged = {
        "metrics_info": {},
        "data_columns": {},
        "parameters": {},
        "default_x": None,
        "default_y": None,
    }
    
    for algo_name in algorithm_names:
        meta = get_algorithm_metadata(algo_name)
        if meta is None:
            continue
        
        # Merge metrics — prefix with algorithm name if conflict
        for key, info in meta["metrics_info"].items():
            if key not in merged["metrics_info"]:
                merged["metrics_info"][key] = info
        
        # Merge data columns
        for key, info in meta["data_columns"].items():
            if key not in merged["data_columns"]:
                merged["data_columns"][key] = info
        
        # Merge parameters (union)
        for key, info in meta["parameters"].items():
            if key not in merged["parameters"]:
                merged["parameters"][key] = info
        
        # Use first algorithm's defaults
        if merged["default_x"] is None:
            merged["default_x"] = meta["default_x"]
        if merged["default_y"] is None:
            merged["default_y"] = meta["default_y"]
    
    return merged
