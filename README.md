# Composites Experimental Database Application

## Description
This project is a data integration class project and database application built in Python using PyQt6. It allows users to import, process, query, and visualize composites experimental data. The application features customizable plotting via Plotly, an intelligent data downsampling engine for performance, and extensive data extraction algorithms.

## Prerequisites
- **Platform**: macOS, Windows, or Linux (macOS is the primary development environment).
- **Programming Language**: Python 3.9+

## External Libraries
The following main external libraries are required:
- [PyQt6](https://pypi.org/project/PyQt6/) - GUI framework.
- [Plotly](https://plotly.com/python/) - Graphing library.
- [Pandas](https://pandas.pydata.org/) - Data manipulation and analysis.
- [NumPy](https://numpy.org/) - Numerical computing.
- [SciPy](https://scipy.org/) - Scientific computing.
- [OpenPyXL](https://openpyxl.readthedocs.io/) - Excel file reading/writing.

## Setup Instructions

1. **Clone the repository:**
   ```bash
   git clone <repository_url>
   cd Composites_Experimental_Database_Data_Integration_Project
   ```

2. **Create a virtual environment (Recommended):**
   ```bash
   # Create the virtual environment
   python -m venv .venv

   # Activate the virtual environment
   source .venv/bin/activate  # On macOS/Linux
   # On Windows use: .venv\Scripts\activate
   ```

3. **Install Dependencies:**
   Install the necessary packages using `pip`:
   ```bash
   pip install -r requirements.txt
   ```

4. **Data Source Configuration:**
   The application requires an external folder data source. Ensure you have the `DATA_SOURCE` directory available locally. The application will connect to it upon startup or you can specify it via the Import UI.

## User Instructions

### Starting the Application
To run the application, ensure your virtual environment is activated and execute the main `App` module:
```bash
python -m App
```

### Major Features
1. **Import Tab**: Allows you to connect to the external `DATA_SOURCE` directory, select extraction algorithms, and import data into the internal SQLite database.
2. **Database View Tab**: A table interface to inspect the currently loaded data in the database.
3. **Graph Tab**: Contains sub-tabs to query the database and customize graphs:
   - **Query**: Filter data by category and select rows for visualization.
   - **Customize**: Adjust graph settings like downsampling, axis limits, titles, and templates.
   - **View**: Displays the interactive Plotly graphs generated from your query and customizations.
