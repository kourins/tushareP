import sys
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.append(str(PROJECT_ROOT))

from src.core.lib.tushare_api import TushareClient

def test_fetch():
    client = TushareClient()
    api_name = 'fina_mainbz_vip'
    # Fetch for one stock and one period
    df = client.get_pro_data(api_name, ts_code='600519.SH', period='20231231')
    if df is not None:
        print(f"Columns: {df.columns.tolist()}")
        print(f"Sample data:\n{df.head()}")
    else:
        print("No data received.")

if __name__ == "__main__":
    test_fetch()
