import duckdb
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT.parent / "shared_data" / "raw.duckdb"

def check_schema():
    con = duckdb.connect(str(DB_PATH))
    try:
        print("--- fina_indicator schema ---")
        print(con.execute("DESCRIBE fina_indicator").fetchdf())
        print("\n--- Constraints ---")
        # Check for PKs
        print(con.execute("SELECT * FROM duckdb_constraints WHERE table_name='fina_indicator'").fetchdf())
    except Exception as e:
        print(f"Error: {e}")
    finally:
        con.close()

if __name__ == "__main__":
    check_schema()
