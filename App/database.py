import sqlite3
import os
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(BASE_DIR, "composites_db.sqlite")

def resolve_file_info(input_string, data_source_dir):
    """
    Smart resolver: Takes an input (path or short name).
    Returns a tuple: (short_name, full_path).
    """
    if not input_string:
        return "", ""

    # Case 1: The input is already a valid absolute path
    if os.path.exists(input_string):
        # Extract just the file name without extension
        short_name = os.path.splitext(os.path.basename(input_string))[0]
        return short_name, input_string
    
    # Case 2: The input is a short name, so we must search the DATA_SOURCE folder
    short_name = input_string.replace(".csv", "") # Clean it just in case
    target_file = short_name + ".csv"
    
    if data_source_dir and os.path.exists(data_source_dir):
        # os.walk crawls through all folders and sub-folders
        for root, dirs, files in os.walk(data_source_dir):
            if target_file in files:
                full_path = os.path.join(root, target_file)
                return short_name, full_path
                
    # If the search fails or no directory was provided, return just the short name
    return short_name, None

def init_db():
    """Initializes the relational SQLite database."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    # Create sub-tables... (Keep existing sub-tables code exactly the same here)
    sub_tables = ["students", "projects", "materials", "tests", "fixtures", "algorithms"]
    for table in sub_tables:
        cursor.execute(f'''
            CREATE TABLE IF NOT EXISTS {table} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS experimental_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_name TEXT UNIQUE,
            file_path TEXT, 
            student_id INTEGER,
            project_id INTEGER,
            primary_material_id INTEGER,
            secondary_material_id INTEGER,
            layup TEXT,
            test_id INTEGER,
            fixture_id INTEGER,
            algorithm_id INTEGER,
            pivot_variable_1 TEXT,
            pivot_variable_2 TEXT,
            pivot_variable_3 TEXT,
            FOREIGN KEY(student_id) REFERENCES students(id),
            FOREIGN KEY(project_id) REFERENCES projects(id),
            FOREIGN KEY(primary_material_id) REFERENCES materials(id),
            FOREIGN KEY(secondary_material_id) REFERENCES materials(id),
            FOREIGN KEY(test_id) REFERENCES tests(id),
            FOREIGN KEY(fixture_id) REFERENCES fixtures(id),
            FOREIGN KEY(algorithm_id) REFERENCES algorithms(id)
        )
    ''')

    # Quick migration if 'algorithm_id' is missing from an existing database
    cursor.execute("PRAGMA table_info(experimental_data)")
    existing_columns = [col[1] for col in cursor.fetchall()]
    if "algorithm_id" not in existing_columns:
        cursor.execute("ALTER TABLE experimental_data ADD COLUMN algorithm_id INTEGER REFERENCES algorithms(id)")

    cursor.execute('DROP VIEW IF EXISTS readable_lab_data')
    cursor.execute('''
        CREATE VIEW readable_lab_data AS
        SELECT 
            e.id, e.file_name, e.file_path,
            s.name AS student, 
            p.name AS project_title, 
            m1.name AS primary_material, 
            m2.name AS secondary_material, 
            e.layup, 
            t.name AS test_conducted, 
            f.name AS fixture, 
            a.name AS extraction_algorithm,
            e.pivot_variable_1, e.pivot_variable_2, e.pivot_variable_3
        FROM experimental_data e
        LEFT JOIN students s ON e.student_id = s.id
        LEFT JOIN projects p ON e.project_id = p.id
        LEFT JOIN materials m1 ON e.primary_material_id = m1.id
        LEFT JOIN materials m2 ON e.secondary_material_id = m2.id
        LEFT JOIN tests t ON e.test_id = t.id
        LEFT JOIN fixtures f ON e.fixture_id = f.id
        LEFT JOIN algorithms a ON e.algorithm_id = a.id
    ''')
    
    conn.commit()
    conn.close()

def get_or_create_id(cursor, table, column, value):
    """Checks if a value exists in a sub-table. If yes, returns ID. If no, creates it and returns new ID."""
    if pd.isna(value) or value is None or str(value).strip() == "":
        return None
    
    val_str = str(value).strip()
    cursor.execute(f"SELECT id FROM {table} WHERE {column} = ?", (val_str,))
    result = cursor.fetchone()
    
    if result:
        return result[0]
    
    cursor.execute(f"INSERT INTO {table} ({column}) VALUES (?)", (val_str,))
    return cursor.lastrowid

def insert_record(data, data_source_dir=None):
    """Inserts a single record, resolving the path smartly."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")

        # Resolve the name/path using new smart function
        raw_file_input = data.get("file_name", "")
        short_name, full_path = resolve_file_info(raw_file_input, data_source_dir)

        student_id = get_or_create_id(cursor, "students", "name", data.get("student"))
        project_id = get_or_create_id(cursor, "projects", "name", data.get("project_title"))
        pri_mat_id = get_or_create_id(cursor, "materials", "name", data.get("primary_material"))
        sec_mat_id = get_or_create_id(cursor, "materials", "name", data.get("secondary_material"))
        test_id = get_or_create_id(cursor, "tests", "name", data.get("test_conducted"))
        fixture_id = get_or_create_id(cursor, "fixtures", "name", data.get("fixture"))
        algorithm_id = get_or_create_id(cursor, "algorithms", "name", data.get("extraction_algorithm"))

        insert_sql = """
            INSERT INTO experimental_data (
                file_name, file_path, student_id, project_id, primary_material_id, secondary_material_id, 
                layup, test_id, fixture_id, algorithm_id, pivot_variable_1, pivot_variable_2, pivot_variable_3
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        values = (
            short_name, full_path, student_id, project_id, pri_mat_id, sec_mat_id,
            data.get("layup"), test_id, fixture_id, algorithm_id,
            data.get("pivot_variable_1"), data.get("pivot_variable_2"), data.get("pivot_variable_3")
        )

        cursor.execute(insert_sql, values)
        conn.commit()
        conn.close()
        return True, "Import successful."
        
    except sqlite3.IntegrityError:
        return False, "Error: A file with this File Name already exists."
    except Exception as e:
        return False, str(e)

def bulk_import_data(file_path, data_source_dir=None):
    """Reads Excel and bulk imports, resolving paths smartly."""
    try:
        df = pd.read_excel(file_path)
    except Exception as e:
        return False, f"Error reading Excel file: {e}"

    df = df.fillna("")

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    success_count = 0
    duplicate_count = 0
    missing_path_count = 0

    for index, row in df.iterrows():
        try:
            # Smart Path Resolution
            raw_file_input = row.get('File Name')
            short_name, full_file_path = resolve_file_info(raw_file_input, data_source_dir)
            
            if not full_file_path:
                missing_path_count += 1

            student_id = get_or_create_id(cursor, "students", "name", row.get('Student'))
            project_id = get_or_create_id(cursor, "projects", "name", row.get('Project'))
            pri_mat_id = get_or_create_id(cursor, "materials", "name", row.get('Primary Material'))
            sec_mat_id = get_or_create_id(cursor, "materials", "name", row.get('Secondary Material'))
            test_id = get_or_create_id(cursor, "tests", "name", row.get('Test Conducted'))
            fixture_id = get_or_create_id(cursor, "fixtures", "name", row.get('Fixture'))
            algorithm_id = get_or_create_id(cursor, "algorithms", "name", row.get('Extraction Algorithm'))

            insert_sql = """
                INSERT INTO experimental_data (
                    file_name, file_path, student_id, project_id, primary_material_id, secondary_material_id, 
                    layup, test_id, fixture_id, algorithm_id, pivot_variable_1, pivot_variable_2, pivot_variable_3
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

            values = (
                short_name, full_file_path, student_id, project_id, pri_mat_id, sec_mat_id,
                row.get('Layup'), test_id, fixture_id, algorithm_id,
                row.get('Pivot Variable 1'), row.get('Pivot Variable 2'), row.get('Pivot Variable 3')
            )

            cursor.execute(insert_sql, values)
            success_count += 1

        except sqlite3.IntegrityError:
            duplicate_count += 1
        except Exception as e:
            conn.rollback()
            conn.close()
            return False, f"Unexpected error on row {index}: {e}"

    conn.commit()
    conn.close()
    
    msg = f"Bulk Import Complete!\nRecords added: {success_count}"
    if duplicate_count > 0:
        msg += f"\nDuplicates skipped: {duplicate_count}"
    if missing_path_count > 0:
        msg += f"\n⚠️ Warning: {missing_path_count} files could not be located in the DATA_SOURCE folder."
    
    return True, msg
    

def get_all_data():
    """Fetches all records from the readable_lab_data view."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # Query the View, which already joins the tables together nicely
        cursor.execute("SELECT * FROM readable_lab_data")
        rows = cursor.fetchall()
        
        conn.close()
        return rows
    except Exception as e:
        print(f"Error fetching data: {e}")
        return []

def get_column_values(table, column="name"):
    """Fetches all unique, non-empty values from a specific table and column."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        # We use DISTINCT so we don't get 50 identical material names back
        cursor.execute(f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL AND {column} != ''")
        rows = cursor.fetchall()
        
        conn.close()
        return [row[0] for row in rows]
    except Exception as e:
        # If the table is empty or doesn't exist yet, just return an empty list safely
        return []

def count_query_results(filters):
    """Counts how many rows match the selected filters using readable_lab_data."""
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        query = "SELECT COUNT(*) FROM readable_lab_data WHERE 1=1"
        params = []
        for key, (mode, values_list) in filters.items():
            if values_list and "Any" not in values_list:
                placeholders = ",".join(["?"] * len(values_list))
                if mode == "Include":
                    query += f" AND {key} IN ({placeholders})"
                else:
                    query += f" AND ({key} NOT IN ({placeholders}) OR {key} IS NULL)"
                params.extend(values_list)
        
        cursor.execute(query, tuple(params))
        count = cursor.fetchone()[0]
        conn.close()
        return count
    except Exception as e:
        print(f"Error querying data: {e}")
        return 0

def get_filtered_rows(filters):
    """Returns all rows from readable_lab_data matching the given filters.
    Returns a tuple of (column_names, rows) where rows is a list of tuples.
    """
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        
        query = "SELECT * FROM readable_lab_data WHERE 1=1"
        params = []
        for key, (mode, values_list) in filters.items():
            if values_list and "Any" not in values_list:
                placeholders = ",".join(["?"] * len(values_list))
                if mode == "Include":
                    query += f" AND {key} IN ({placeholders})"
                else:
                    query += f" AND ({key} NOT IN ({placeholders}) OR {key} IS NULL)"
                params.extend(values_list)
        
        cursor.execute(query, tuple(params))
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        conn.close()
        return columns, rows
    except Exception as e:
        print(f"Error fetching filtered rows: {e}")
        return [], []