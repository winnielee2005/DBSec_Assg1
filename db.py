import pyodbc

def get_db_connection():
    # Update SERVER to 'localhost\\SQLEXPRESS' if using SQL Express
    conn = pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        "SERVER=localhost;"
        "DATABASE=GrandVistaDB;"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )
    return conn