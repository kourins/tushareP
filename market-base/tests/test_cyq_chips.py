import logging
import sys
from pathlib import Path
from datetime import datetime

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

from src.batch.jobs import DailyUpdateJob, DATA_DIR

def test_cyq_chips():
    logging.basicConfig(level=logging.INFO)
    job = DailyUpdateJob()
    
    # Mock _load_stock_map to only process a few stocks for testing
    def mock_load_stock_map():
        return [
            {'ts_code': '000001.SZ', 'symbol': '000001'},
            {'ts_code': '000002.SZ', 'symbol': '000002'}
        ]
    
    job._load_stock_map = mock_load_stock_map
    
    test_date = '20240301'
    logging.info(f"Testing cyq_chips for {test_date}...")
    job.fetch_and_save_cyq_chips_to_duckdb(test_date)
    
    import duckdb
    db_path = str(DATA_DIR / "raw.duckdb")
    con = duckdb.connect(db_path)
    try:
        count = con.execute("SELECT COUNT(*) FROM cyq_chips WHERE trade_date=?", [test_date]).fetchone()[0]
        logging.info(f"Verified: {count} records found in cyq_chips for {test_date}")
        
        sample = con.execute("SELECT * FROM cyq_chips LIMIT 5").fetchdf()
        logging.info("Sample records:\n" + str(sample))
    finally:
        con.close()

if __name__ == "__main__":
    test_cyq_chips()
