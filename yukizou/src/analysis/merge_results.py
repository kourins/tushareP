import pandas as pd
from pathlib import Path

def merge_reports():
    # Use relative path discovery for Docker compatibility
    project_root = Path(__file__).resolve().parent.parent.parent
    base_dir = project_root.parent / "shared_data" / "analysis"
    
    high_score_path = base_dir / "high_score_stocks.csv"
    fcanslim_path = base_dir / "fcanslim_results.csv"
    output_path = base_dir / "比較.csv"

    if not high_score_path.exists() or not fcanslim_path.exists():
        print(f"Error: Required files not found in {base_dir}")
        return

    # Load data
    df_high = pd.read_csv(high_score_path)
    df_fcanslim = pd.read_csv(fcanslim_path)

    # Filter df_high for scores >= 30 (already filtered in script but for safety)
    df_high_30 = df_high[df_high['total_score'] >= 30].copy()
    df_high_30.rename(columns={'total_score': 'Analyzer_Score'}, inplace=True)

    # Merge with fcanslim using ts_code as key
    # We use inner join to only show stocks that are in both filtered lists (where both scored high)
    # Actually user said "30点以上の銘柄" based on those files. Let's keep it simple.
    df_fcanslim_sub = df_fcanslim[['ts_code', 'name', 'total_score']].rename(columns={'total_score': 'Fcanslim_Score'})
    
    merged = pd.merge(df_high_30, df_fcanslim_sub, on='ts_code', how='inner')

    # Reorder columns to make name more visible
    cols = ['ts_code', 'name', 'industry', 'Analyzer_Score', 'Fcanslim_Score', 'updated_date']
    # Add back detail scores if needed, but keeping it clean for "comparison"
    merged = merged[cols]

    # Sort by Analyzer_Score (desc) then Fcanslim_Score (desc)
    merged = merged.sort_values(by=['Analyzer_Score', 'Fcanslim_Score'], ascending=False)

    # Save to CSV
    merged.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"Comparison report saved to: {output_path}")
    print(f"Merged {len(merged)} high performing stocks.")
    
    print("\nTop 10 Comparisons:")
    print(merged.head(10).to_string(index=False))

if __name__ == "__main__":
    merge_reports()
