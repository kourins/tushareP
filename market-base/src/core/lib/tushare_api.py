import tushare as ts
import pandas as pd
import sys
import os
from pathlib import Path
from datetime import datetime
import json

# Define PROJECT_ROOT
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


class TushareClient:
    """
    Tushare API クライアント。
    トークンは環境変数 TUSHARE_TOKEN から取得する（.env 対応）。
    """

    def __init__(self, token: str = None):
        """
        Parameters:
        token (str, optional): Tushare API トークン。
                               省略時は環境変数 TUSHARE_TOKEN を使用。
        """
        if token is None:
            key_path = PROJECT_ROOT.parent / "shared_config" / "key" / "tushare_api_key.json"
            if key_path.exists():
                with open(key_path, 'r', encoding='utf-8') as f:
                    token = json.load(f).get("api_key")

        if not token:
            print("Error: TUSHARE_TOKEN が設定されていません。config/key/tushare_api_key.json を確認してください。", file=sys.stderr)
            raise ValueError("Tushare API Token is missing. Set api_key in config/key/tushare_api_key.json")

        try:
            ts.set_token(token)
            self.pro = ts.pro_api(token, timeout=120)
        except Exception as e:
            print(f"Error initializing Tushare: {e}", file=sys.stderr)
            raise e

    def get_handle(self):
        """
        Returns the raw Tushare Pro API handle.
        """
        return self.pro


    def get_stock_list(self) -> pd.DataFrame:
        """
        上海証券取引所（SSE）と深セン証券取引所（SZSE）の上場銘柄リストを取得します。
        
        Returns:
        pd.DataFrame: 両市場の結合された銘柄リスト（データフレーム）
        """
        try:
            print(f"Fetching Shanghai Stock Exchange list...")
            df_sh = self.pro.stock_basic(exchange='SSE', list_status='L', fields='ts_code,symbol,name,area,industry,list_date')
            
            print(f"Fetching Shenzhen Stock Exchange list...")
            df_sz = self.pro.stock_basic(exchange='SZSE', list_status='L', fields='ts_code,symbol,name,area,industry,list_date')
            
            # Combine them
            combined_df = pd.concat([df_sh, df_sz], ignore_index=True)
            print(f"Total stocks fetched: {len(combined_df)} (SH: {len(df_sh)}, SZ: {len(df_sz)})")
            return combined_df
        except Exception as e:
            print(f"Error fetching stock lists: {e}", file=sys.stderr)
            sys.exit(1)

    def get_daily_data(self, symbol: str, start: str, end: str) -> pd.DataFrame:
        """
        指定された銘柄と期間の日次株価データを取得します。
        
        Parameters:
        symbol (str): 銘柄コード（例: 600519.SH）
        start (str): 開始日（YYYYMMDD形式）
        end (str): 終了日（YYYYMMDD形式）
        
        Returns:
        pd.DataFrame: 取得した日次データ。データがない場合は空のDataFrameを返します。
        """
        print(f"Fetching data for {symbol} from {start} to {end}...")
        try:
            df = self.pro.daily(ts_code=symbol, start_date=start, end_date=end)
            if df is None or df.empty:
                print(f"No data found for {symbol} in the specified range.")
                return pd.DataFrame() # Return empty DF safely
            return df
        except Exception as e:
            print(f"Error fetching data for {symbol}: {e}", file=sys.stderr)
            sys.exit(1)

    def fetch_top10_volume(self, date: str, output: Path):
        """
        指定された日付の出来高トップ10銘柄を取得し、CSVに保存します。
        
        Parameters:
        date (str): 日付（YYYYMMDD形式）。Noneの場合は今日の日付が使用されます。
        output (Path): 結果を保存するCSVファイルのパス
        """
        if not date:
            date = datetime.now().strftime("%Y%m%d")
            print(f"No date provided, using today: {date}")
        
        print(f"Fetching daily data for {date}...")
        try:
            df = self.pro.daily(trade_date=date)
            if df is None or df.empty:
                print(f"No data found for {date}.")
                return

            top10 = df.sort_values(by='vol', ascending=False).head(10)
            
            print("\nTop 10 Stocks by Volume:")
            print(top10[['ts_code', 'vol', 'close', 'pct_chg']])

            top10.to_csv(output, index=False)
            print(f"\nSuccessfully saved top 10 results to {output}")
        except Exception as e:
            print(f"Error fetching top 10 volume: {e}", file=sys.stderr)
            sys.exit(1)

    def fetch_top10_amount(self, date: str, output: Path):
        """
        指定された日付の売買代金トップ10銘柄を取得し、CSVに保存します。
        
        Parameters:
        date (str): 日付（YYYYMMDD形式）。Noneの場合は今日の日付が使用されます。
        output (Path): 結果を保存するCSVファイルのパス
        """
        if not date:
            date = datetime.now().strftime("%Y%m%d")
            print(f"No date provided, using today: {date}")
        
        print(f"Fetching daily data for {date}...")
        try:
            df = self.pro.daily(trade_date=date)
            if df is None or df.empty:
                print(f"No data found for {date}.")
                return

            top10 = df.sort_values(by='amount', ascending=False).head(10)
            
            print("\nTop 10 Stocks by Turnover Amount:")
            print(top10[['ts_code', 'amount', 'close', 'pct_chg']])

            top10.to_csv(output, index=False)
            print(f"\nSuccessfully saved top 10 results to {output}")
        except Exception as e:
            print(f"Error fetching top 10 amount: {e}", file=sys.stderr)
            sys.exit(1)

    def analyze_valuation(self, symbol: str, index_code: str, start: str, end: str, output: Path):
        """
        指定された銘柄のバリュエーション指標とインデックスデータを取得・結合し分析します。
        
        Parameters:
        symbol (str): 銘柄コード
        index_code (str): ベンチマークとなるインデックスコード
        start (str): 開始日
        end (str): 終了日
        output (Path): 結果を保存するファイルパス
        """
        print(f"Starting valuation analysis for {symbol} vs {index_code} ({start}-{end})...")
        try:
            # A. Fetch stock basic data
            print(f"Fetching basic data for {symbol}...")
            df_basic = self.pro.daily_basic(ts_code=symbol, start_date=start, end_date=end,
                                       fields='trade_date,pe_ttm,pb,turnover_rate,total_mv')
            if df_basic is None or df_basic.empty:
                print(f"No basic data found for {symbol}")
                return

            df_basic['trade_date'] = pd.to_datetime(df_basic['trade_date'])
            df_basic = df_basic.sort_values('trade_date').set_index('trade_date')

            # B. Fetch index data
            print(f"Fetching index data for {index_code}...")
            df_index = self.pro.index_daily(ts_code=index_code, start_date=start, end_date=end,
                                       fields='trade_date,close')
            if df_index is None or df_index.empty:
                print(f"No index data found for {index_code}")
                # Continue with just basic data? Or fail? The requirement implies combination.
                # Let's proceed but warn.
                print("Warning: Index data missing. Analysis will lack benchmark.")
                result = df_basic
            else:
                df_index['trade_date'] = pd.to_datetime(df_index['trade_date'])
                df_index = df_index.sort_values('trade_date').set_index('trade_date')
                df_index.columns = ['index_close']
                
                # C. Combine
                result = pd.concat([df_basic, df_index], axis=1).dropna()

            print(result.head())
            result.to_csv(output)
            print(f"Analysis saved to {output}")
            print("Data acquisition complete!")

        except Exception as e:
            print(f"Error during valuation analysis: {e}", file=sys.stderr)
            sys.exit(1)

    def get_stock_company(self) -> pd.DataFrame:
        """
        全上場企業の基本情報（stock_company）を取得します。
        SSE, SZSE, BSE の各市場から取得し結合します。
        
        Returns:
        pd.DataFrame: 結合された企業情報
        """
        try:
            dfs = []
            # Tushare pro.stock_company supports exchange parameter
            # Exchanges: SSE (Shanghai), SZSE (Shenzhen), BSE (Beijing)
            fields = "ts_code,com_name,com_id,exchange,chairman,manager,secretary,reg_capital,setup_date,province,city,introduction,website,email,office,employees,main_business,business_scope"
            
            for exc in ['SSE', 'SZSE', 'BSE']:
                print(f"Fetching stock_company for {exc}...")
                # Note: fields parameter is optional, if omitted returns all. specifying saves bandwidth.
                df = self.pro.stock_company(exchange=exc, fields=fields)
                if df is not None and not df.empty:
                    dfs.append(df)
            
            if not dfs:
                print("No stock company data found.")
                return pd.DataFrame()
            
            combined_df = pd.concat(dfs, ignore_index=True)
            print(f"Total companies fetched: {len(combined_df)}")
            return combined_df
            
        except Exception as e:
            print(f"Error fetching stock company info: {e}", file=sys.stderr)
            return pd.DataFrame()


    def get_pro_data(self, api_name: str, **kwargs) -> pd.DataFrame:
        """
        Tushare Pro APIから汎用的にデータを取得します。
        
        Parameters:
        api_name (str): API名 (例: 'daily', 'weekly', 'adj_factor')
        **kwargs: APIパラメータ (例: ts_code='000001.SZ', start_date='20200101')
        
        Returns:
        pd.DataFrame: 取得データ
        """
        if hasattr(self.pro, api_name):
            func = getattr(self.pro, api_name)
            return func(**kwargs)
        else:
            return self.pro.query(api_name, **kwargs)
