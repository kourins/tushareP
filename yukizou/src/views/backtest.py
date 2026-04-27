"""
Backtest Lab View
Strategy performance analysis and visualization
"""

import streamlit as st
import pandas as pd
from pathlib import Path
import sys
import json
import glob

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.views.components.layouts import section_header, render_empty_state
from src.views.components.cards import render_metric_row, render_stat_card
from src.views.components.charts import render_equity_curve, render_drawdown_chart
from src.core.strategy_advisor import StrategyAdvisor


def load_backtest_results():
    """Load backtest result files"""
    results_dir = project_root / "data" / "backtest_results"
    
    if not results_dir.exists():
        return {}
    
    results = {}
    
    # Load industry summary files
    for file in glob.glob(str(results_dir / "*.json")):
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
                key = file.split("/")[-1].replace(".json", "")
                results[key] = data
        except Exception as e:
            st.warning(f"ファイルの読み込みに失敗しました：{file} - {str(e)}")
    
    return results


def parse_strategy_stats(stats: dict) -> dict:
    """Parse strategy statistics for display"""
    parsed = {}
    
    for period in ["10y", "full"]:
        if period in stats:
            period_data = stats[period]
            parsed[period] = {
                "pf": period_data.get("pf", "N/A"),
                "period": period_data.get("period", "N/A"),
                "count": period_data.get("count", 0),
                "win_rate": period_data.get("win_rate", 0),
                "avg_ret": period_data.get("avg_ret", 0),
                "max_dd": period_data.get("max_dd", 0),
                "sharpe": period_data.get("sharpe", 0),
            }
    
    return parsed


def render_backtest_view():
    """Render the backtest lab view"""
    
    st.markdown(
        """
    <div style="margin-bottom: 1.5rem;">
        <p style="color: #94a3b8; font-size: 0.95rem; line-height: 1.6;">
            各戦略のバックテスト結果を分析し、パフォーマンス統計と equity curve を可視化します。
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
    
    # Load backtest results
    with st.spinner("バックテスト結果を読み込み中..."):
        results = load_backtest_results()
    
    if not results:
        render_empty_state(
            title="バックテスト結果がありません",
            message="まず anomaly_backtest.py スクリプトを実行してバックテスト結果を生成してください。",
            icon="📭",
        )
        
        st.info(
            """
        **バックテストの実行方法:**
        ```bash
        cd yukizou
        python scripts/anomaly_backtest.py
        ```
        """
        )
        return
    
    st.success(f"{len(results)} 件のバックテスト結果を読み込みました")
    
    st.divider()
    
    # Strategy selector
    section_header(
        title="戦略選択",
        subtitle="分析する戦略を選択してください",
        icon="📊",
        show_divider=True,
    )
    
    strategy_options = list(results.keys())
    selected_strategy = st.selectbox(
        "戦略を選択",
        options=strategy_options,
        key="backtest_strategy_select",
    )
    
    if selected_strategy and selected_strategy in results:
        strategy_data = results[selected_strategy]
        parsed_stats = parse_strategy_stats(strategy_data)
        
        st.divider()
        
        # Strategy overview
        section_header(
            title=f"📈 {selected_strategy}",
            subtitle="戦略パフォーマンス概要",
            icon="📊",
            show_divider=True,
        )
        
        # Display stats
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("#### 10 年統計")
            
            if "10y" in parsed_stats:
                stats_10y = parsed_stats["10y"]
                
                render_metric_row("PF", str(stats_10y["pf"]))
                render_metric_row("期間", str(stats_10y["period"]))
                render_metric_row("取引数", f"{stats_10y['count']:,}")
                render_metric_row("勝率", f"{stats_10y['win_rate']:.1f}%")
                render_metric_row("平均リターン", f"{stats_10y['avg_ret']:.2f}%")
                render_metric_row("最大 DD", f"{stats_10y['max_dd']:.1f}%")
                render_metric_row("シャープレシオ", str(stats_10y["sharpe"]))
        
        with col2:
            st.markdown("#### 全期間統計")
            
            if "full" in parsed_stats:
                stats_full = parsed_stats["full"]
                
                render_metric_row("PF", str(stats_full["pf"]))
                render_metric_row("期間", str(stats_full["period"]))
                render_metric_row("取引数", f"{stats_full['count']:,}")
                render_metric_row("勝率", f"{stats_full['win_rate']:.1f}%")
                render_metric_row("平均リターン", f"{stats_full['avg_ret']:.2f}%")
                render_metric_row("最大 DD", f"{stats_full['max_dd']:.1f}%")
                render_metric_row("シャープレシオ", str(stats_full["sharpe"]))
        
        st.divider()
        
        # Performance interpretation
        section_header(
            title="📊 パフォーマンス解釈",
            subtitle="統計データに基づく自動解釈",
            icon="🤖",
            show_divider=True,
        )
        
        # Interpretation logic
        interpretations = []
        
        if "10y" in parsed_stats:
            pf = parsed_stats["10y"]["pf"]
            
            if isinstance(pf, (int, float)):
                if pf > 3.0:
                    interpretations.append(
                        "✅ **非常に優秀**: PF 3.0 超は極めて優れた戦略です。"
                    )
                elif pf > 2.0:
                    interpretations.append(
                        "✅ **優秀**: PF 2.0 超は信頼性の高い戦略です。"
                    )
                elif pf > 1.5:
                    interpretations.append(
                        "⭕ **良好**: PF 1.5 超は実用可能な戦略です。"
                    )
                elif pf > 1.0:
                    interpretations.append(
                        "⚠️ **要改善**: PF 1.0 超ですが、さらなる改善の余地があります。"
                    )
                else:
                    interpretations.append(
                        "❌ **要検証**: PF 1.0 未満は損失戦略の可能性があります。"
                    )
        
        if "full" in parsed_stats:
            win_rate = parsed_stats["full"]["win_rate"]
            
            if win_rate > 60:
                interpretations.append(
                    f"✅ **高勝率**: {win_rate:.1f}% の勝率は非常に優秀です。"
                )
            elif win_rate > 50:
                interpretations.append(
                    f"⭕ **安定**: {win_rate:.1f}% の勝率は安定しています。"
                )
            else:
                interpretations.append(
                    f"⚠️ **勝率改善**: {win_rate:.1f}% の勝率改善を検討してください。"
                )
        
        for interp in interpretations:
            st.markdown(interp)
        
        st.divider()
        
        # Comparison view
        section_header(
            title="🔍 戦略比較",
            subtitle="複数戦略のパフォーマンスを比較",
            icon="📊",
            show_divider=True,
        )
        
        # Build comparison table
        comparison_data = []
        
        for strat_name, strat_data in results.items():
            parsed = parse_strategy_stats(strat_data)
            
            pf_10y = parsed.get("10y", {}).get("pf", "N/A")
            pf_full = parsed.get("full", {}).get("pf", "N/A")
            wr_full = parsed.get("full", {}).get("win_rate", "N/A")
            
            comparison_data.append({
                "戦略": strat_name,
                "PF(10 年)": pf_10y,
                "PF(全期間)": pf_full,
                "勝率": f"{wr_full:.1f}%" if isinstance(wr_full, float) else wr_full,
            })
        
        comparison_df = pd.DataFrame(comparison_data)
        
        # Sort by PF
        try:
            comparison_df["PF(全期間)_num"] = pd.to_numeric(
                comparison_df["PF(全期間)"], errors="coerce"
            )
            comparison_df = comparison_df.sort_values(
                "PF(全期間)_num", ascending=False
            )
            comparison_df = comparison_df.drop("PF(全期間)_num", axis=1)
        except:
            pass
        
        st.dataframe(
            comparison_df,
            use_container_width=True,
            hide_index=True,
        )
        
        st.divider()
        
        # Raw data expander
        with st.expander("📄 生データを表示"):
            st.json(strategy_data)
    else:
        st.warning("戦略データが見つかりません。")
