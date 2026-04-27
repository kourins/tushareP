"""
src/views/stock_analysis.py
============================
market-insight 銘柄分析メインビュー
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from streamlit_lightweight_charts import renderLightweightCharts
from plotly.subplots import make_subplots
from datetime import date
from typing import Optional

from src.core import db_client, ai_client
from src.utils.dictionary_loader import get_unit, get_label


# ==========================================
# ユーティリティ
# ==========================================
def render_download_button(df: pd.DataFrame, filename: str, key: str, label: str = "📥 CSVダウンロード"):
    csv = df.to_csv(index=False).encode('utf-8-sig')
    st.download_button(label=label, data=csv, file_name=filename, mime='text/csv', key=key)

def get_plotly_template(is_dark_mode: bool) -> str:
    return 'plotly_dark' if is_dark_mode else 'plotly_white'

def get_lwc_theme(is_dark_mode: bool) -> dict:
    if is_dark_mode:
        return {
            "layout": {"textColor": '#d1d4dc', "background": {'type': 'solid', 'color': '#1a1d27'}},
            "grid": {"vertLines": {"color": "rgba(42,46,57,0.5)"}, "horzLines": {"color": "rgba(42,46,57,0.5)"}}
        }
    return {
        "layout": {"textColor": '#333', "background": {'type': 'solid', 'color': '#ffffff'}},
        "grid": {"vertLines": {"color": "#e1e1e1"}, "horzLines": {"color": "#e1e1e1"}}
    }

def dynamically_calc_ma(df: pd.DataFrame, periods: Optional[list]):
    colors = ['#f6c344', '#44f6c3', '#f644c3', '#44c3f6', '#c344f6']
    ma_settings = []
    # periods が None の場合のデフォルト設定
    calc_periods = periods if periods is not None else [5, 20, 200]
    for i, p in enumerate(calc_periods):
        col_name = f'ma{p}_close'
        if col_name not in df.columns:
            df[col_name] = df['close'].rolling(window=int(p), min_periods=1).mean()
        ma_settings.append((col_name, colors[i % len(colors)], f'MA{p}'))
    return df, ma_settings


# ==========================================
# ④ LWC (Custom Data Fallback -> Primary Chart)
# ==========================================
def render_lightweight_chart(df: pd.DataFrame, ts_code: str, is_dark_mode: bool, ma_periods: Optional[list] = None, lang: str = "ja", bar_spacing: int = 15):
    if df.empty:
        st.info("データがDBに見当たりません。" if lang == "ja" else "No local data found in DB.")
        return

    # 1. 表示範囲の計算（直近半年分）
    df['dt'] = pd.to_datetime(df['trade_date'].astype(str))
    last_date = df['dt'].max()
    six_months_ago = last_date - pd.DateOffset(months=6)
    
    # タイムスケール用の文字列
    from_date = six_months_ago.strftime('%Y-%m-%d')
    to_date = last_date.strftime('%Y-%m-%d')

    # 2. データ加工
    df, ma_defs = dynamically_calc_ma(df, ma_periods)
    df['time'] = df['dt'].dt.strftime('%Y-%m-%d')

    candle_data = df[['time', 'open', 'high', 'low', 'close']].dropna().to_dict(orient='records')
    df['vol_color'] = df.apply(lambda r: 'rgba(38,166,154,0.5)' if r['close'] >= r['open'] else 'rgba(239,83,80,0.5)', axis=1)
    volume_data = df[['time', 'vol', 'vol_color']].rename(columns={'vol': 'value', 'vol_color': 'color'}).dropna().to_dict(orient='records')

    # 共通チャート設定
    base_chart_opts = get_lwc_theme(is_dark_mode)
    base_chart_opts["crosshair"] = {"mode": 1}
    base_chart_opts["timeScale"] = {
        "timeVisible": True,
        "borderColor": 'rgba(197, 203, 206, 0.4)',
        "barSpacing": bar_spacing, # 引数で指定された値を使用（初期ズーム）
        "rightOffset": 5, 
    }

    # 価格チャート用のシリーズ
    price_series = [
        {"type": 'Candlestick', "data": candle_data, "options": {"upColor": '#26a69a', "downColor": '#ef5350', "borderVisible": False, "wickUpColor": '#26a69a', "wickDownColor": '#ef5350'}},
    ]
    for col_name, color, label in ma_defs:
        ma_data = df[['time', col_name]].dropna().rename(columns={col_name: 'value'}).to_dict(orient='records')
        price_series.append({"type": 'Line', "data": ma_data, "options": {"color": color, "lineWidth": 1.5, "title": label}})

    # 出来高チャート用のシリーズ
    volume_series = [
        {
            "type": 'Histogram', 
            "data": volume_data, 
            "options": {
                "priceFormat": {"type": 'volume'}, 
                "priceScaleId": '', 
                "scaleMargins": {"top": 0.1, "bottom": 0}
            }
        }
    ]

    # 二つのチャートを一つのコンポーネントで同期表示 (Multipane)
    price_chart_opts = base_chart_opts.copy()
    price_chart_opts["height"] = 800
    vol_chart_opts = base_chart_opts.copy()
    vol_chart_opts["height"] = 300
    
    # visibleRange (view) の設定
    # 外部引数 (view=) がエラーになるため、各チャートの定義内に含める形で試行
    view_opts = {
        "timeScale": {
            "from": from_date,
            "to": to_date
        }
    }
    
    renderLightweightCharts([
        {"chart": price_chart_opts, "series": price_series, "view": view_opts},
        {"chart": vol_chart_opts, "series": volume_series, "view": view_opts}
    ], 'lwc-sync')
    
    render_download_button(df, f"{ts_code}_technical.csv", key="dl_lwc")


# ==========================================
# ⑥ 銘柄比較 ＆ 相関ヒートマップ
# ==========================================
def render_comparison_view(base_ts_code: str, compare_codes: list, start_date: Optional[date], end_date: Optional[date], is_dark_mode: bool, lang: str = "ja"):
    codes = list(dict.fromkeys([base_ts_code] + compare_codes))
    if len(codes) <= 1:
        st.info("サイドバーで「比較銘柄」を選択してください。" if lang == "ja" else ("Please select a comparison stock." if lang == "en" else "请选择比较指标。"))
        return

    frames = []
    for code in codes:
        df = db_client.get_stock_data(code, limit=2000)
        if not df.empty:
            if start_date and end_date:
                df = df[(df['trade_date'].astype(str) >= start_date.strftime("%Y%m%d")) &
                        (df['trade_date'].astype(str) <= end_date.strftime("%Y%m%d"))]
            if not df.empty:
                df['date'] = pd.to_datetime(df['trade_date'].astype(str), format='%Y%m%d')
                df['symbol'] = code
                frames.append(df[['date', 'symbol', 'close']])
    
    if not frames:
        st.warning("データが存在しません。")
        return

    df_all = pd.concat(frames)
    df_pivot = df_all.pivot(index='date', columns='symbol', values='close').dropna()

    if df_pivot.empty:
        st.warning("共有の日付データが存在しません。")
        return

    # 正規化リターン（Base 100）
    df_norm = (df_pivot / df_pivot.iloc[0]) * 100

    title_perf = "📈 相対パフォーマンス (Start = 100)" if lang == "ja" else ("📈 Relative Performance (Base = 100)" if lang == "en" else "📈 相对表现 (基准 = 100)")
    st.subheader(title_perf)
    fig_line = go.Figure()
    for col in df_norm.columns:
        fig_line.add_trace(go.Scatter(x=df_norm.index, y=df_norm[col], mode='lines', name=col))
    
    fig_line.update_layout(template=get_plotly_template(is_dark_mode), height=600, margin=dict(l=0, r=0, t=30, b=0))
    st.plotly_chart(fig_line, use_container_width=True)

    # 相関ヒートマップ
    title_corr = "🔥 リターン相関ヒートマップ" if lang == "ja" else ("🔥 Return Correlation Heatmap" if lang == "en" else "🔥 回报相关性热力图")
    st.subheader(title_corr)
    df_returns = df_pivot.pct_change().dropna()
    corr = df_returns.corr()
    
    fig_heat = px.imshow(corr, text_auto=".2f", aspect="auto", color_continuous_scale="RdBu_r")
    fig_heat.update_layout(template=get_plotly_template(is_dark_mode), height=600)
    st.plotly_chart(fig_heat, use_container_width=True)


# ==========================================
# ③ 財務タブ
# ==========================================
def render_financial_view(ts_code: str, is_dark_mode: bool, lang: str = "ja"):
    df = db_client.get_financial_indicators(ts_code, limit=20)
    if df.empty: return

    df = df.sort_values('end_date')
    dates = pd.to_datetime(df['end_date']).dt.strftime('%Y-%m-%d')

    def line_chart(title, series_defs):
        fig = go.Figure()
        for col, label, color, chart_type in series_defs:
            if col not in df.columns: continue
            if chart_type == 'bar':
                fig.add_trace(go.Bar(x=dates, y=df[col], name=label, marker_color=color))
            else:
                fig.add_trace(go.Scatter(x=dates, y=df[col], mode='lines+markers', name=label, line=dict(color=color, width=2)))
        fig.update_layout(template=get_plotly_template(is_dark_mode), height=400, title=title, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("📈 収益性 (Profitability)")
    c1, c2 = st.columns(2)
    with c1: line_chart("ROE / ROA (%)", [('roe','ROE','#636efa','line'),('roa','ROA','#ef553b','line')])
    with c2: line_chart("利益率 (%)", [('netprofit_margin','純利益率','#ab63fa','line')])

    st.subheader("🚀 成長性 (Growth)")
    c3, c4 = st.columns(2)
    with c3: line_chart("EPS / 純利益 YOY", [('basic_eps_yoy','EPS','#636efa','bar'),('netprofit_yoy','純利','#ef553b','bar')])
    with c4: line_chart("売上 / 営業利益 YOY", [('or_yoy','売上','#ffa15a','bar'),('op_yoy','営益','#19d3f3','bar')])

    st.subheader("🛡️ 財務安全性 (Solvency)")
    c5, c6 = st.columns(2)
    with c5: line_chart("流動性指標", [('current_ratio','流動比','#636efa','line'),('quick_ratio','当座比','#ef553b','line')])
    with c6: line_chart("負債比率 (%)", [('debt_to_assets','負債/総資産','#ab63fa','line')])

    with st.expander("📝 財務 全カラムデータ"):
        st.dataframe(df.sort_values('end_date', ascending=False), width='stretch')
        render_download_button(df, f"{ts_code}_financials.csv", key="dl_fina")


# ==========================================
# ⑧ 詳細財務タブ
# ==========================================
def render_detailed_financial_view(ts_code: str, is_dark_mode: bool, lang: str = "ja"):
    df = db_client.get_financial_indicators(ts_code, limit=20)
    if df.empty: 
        st.info("データがありません" if lang == "ja" else ("No data" if lang == "en" else "无数据"))
        return

    df = df.sort_values('end_date')
    latest = df.iloc[-1]
    
    FINA_METRICS = {
        "1. 損益計算書（PL）関連・収益性指標": [
            {"fields": ["eps", "dt_eps"], "ja": "1株当たり利益 / 稀釈後", "en": "EPS / Diluted", "help": "収益性の基本単位"},
            {"fields": ["total_revenue_ps"], "ja": "1株当たり営業総収入", "en": "Total Revenue PS", "help": "売上高の規模感"},
            {"fields": ["grossprofit_margin"], "ja": "収益総利益率（粗利率）", "en": "Gross Profit Margin", "help": "商品・サービスの競争力"},
            {"fields": ["netprofit_margin"], "ja": "純利益率", "en": "Net Profit Margin", "help": "最終的な稼ぐ力"},
            {"fields": ["ebit", "ebitda"], "ja": "息税前利益 / +減価償却", "en": "EBIT / EBITDA", "help": "本業の創出力"},
        ],
        "2. 貸借対照表（BS）関連・安全性指標": [
            {"fields": ["bps"], "ja": "1株当たり純資産", "en": "BPS", "help": "解散価値の目安"},
            {"fields": ["debt_to_assets"], "ja": "資産負債率", "en": "Debt to Assets", "help": "自己資本比率の逆数的な安全性"},
            {"fields": ["current_ratio"], "ja": "流動比率", "en": "Current Ratio", "help": "短期的な支払い能力"},
            {"fields": ["roe"], "ja": "ROE (%)", "en": "ROE", "help": "資本効率"},
            {"fields": ["roa"], "ja": "ROA (%)", "en": "ROA", "help": "総資産利益率"},
        ]
    }

    def format_num(val):
        if pd.isna(val): return "-"
        if isinstance(val, (int, float)):
            if abs(val) >= 10000000:
                return f"{val / 100000000:,.2f}億"
            return f"{val:,.2f}"
        return str(val)

    def format_row_value(row, fields):
        vals = [format_num(row.get(f)) for f in fields]
        return " / ".join(vals)

    df['year'] = df['end_date'].astype(str).str[:4]
    available_years = sorted(df['year'].unique().tolist(), reverse=True)
    if not available_years: return

    state_key = f"sel_year_{ts_code}"
    if state_key not in st.session_state:
        st.session_state[state_key] = available_years[0]

    st.markdown("---")
    current_year = st.session_state[state_key]
    if current_year not in available_years:
        current_year = available_years[0]
        st.session_state[state_key] = current_year
        
    current_idx = available_years.index(current_year)
    c1, c2, c3, c4 = st.columns([1, 3, 1, 5])

    def set_year(y): st.session_state[state_key] = y

    with c1:
        if current_idx < len(available_years) - 1:
            st.button("◀️", on_click=set_year, args=(available_years[current_idx + 1],), key=f"btn_prev_{ts_code}")
        else:
            st.button("◀️", disabled=True, key=f"btn_prev_dis_{ts_code}")

    with c2:
        st.markdown(f"<div style='text-align: center; font-size: 18px; font-weight: 600;'>📅 {current_year}年</div>", unsafe_allow_html=True)

    with c3:
        if current_idx > 0:
            st.button("▶️", on_click=set_year, args=(available_years[current_idx - 1],), key=f"btn_next_{ts_code}")
        else:
            st.button("▶️", disabled=True, key=f"btn_next_dis_{ts_code}")

    st.markdown("---")
    recent_df = df[df['year'] == current_year].sort_values('end_date', ascending=False).head(4)
    
    for section_name, metrics in FINA_METRICS.items():
        st.subheader(section_name)
        cols = st.columns(3)
        for i, m in enumerate(metrics):
            lbl = m[lang] if lang in m else m["ja"]
            card_html = f"""<div style="padding: 10px 15px; border-radius: 8px; background-color: {'rgba(255,255,255,0.05)' if is_dark_mode else 'rgba(0,0,0,0.03)'}; margin-bottom: 15px; border: 1px solid {'rgba(255,255,255,0.1)' if is_dark_mode else 'rgba(0,0,0,0.1)'};">
<div style="font-size: 14px; color: {'#a3a8b8' if is_dark_mode else '#555'}; margin-bottom: 5px; font-weight: 600;">{lbl}</div>"""
            for _, row in recent_df.iterrows():
                period = str(row['end_date'])
                val_str = format_row_value(row, m["fields"])
                is_latest = period == str(latest['end_date'])
                val_color = '#e0e0e0' if is_dark_mode else '#111'
                font_weight = 'bold' if is_latest else 'normal'
                card_html += f"""<div style="display: flex; justify-content: space-between; margin-bottom: 2px;">
<span style="font-size: 12px; color: #888;">{period}</span>
<span style="font-size: 14px; font-weight: {font_weight}; color: {val_color};">{val_str}</span>
</div>"""
            card_html += "</div>"
            with cols[i % 3]: st.markdown(card_html, unsafe_allow_html=True)


# ==========================================
# ⑦ AI分析タブ (yukizou連携)
# ==========================================
def render_ai_view(ts_code: str, is_dark_mode: bool, lang: str = "ja"):
    models = ai_client.get_ai_analysis_models(ts_code)
    if not models:
        st.info("🤖 AI分析結果がまだ生成されていません。" if lang == "ja" else "🤖 No AI analysis results found.")
        return
        
    selected_model = st.selectbox("🧠 分析モデルを選択", models)
    ai_data = ai_client.get_ai_analysis_data(ts_code, selected_model)
    if not ai_data:
        st.warning("Failed to load AI data.")
        return
        
    st.subheader(f"🧠 AI Insight ({selected_model})")
    st.info(ai_data.get('analysis_summary', 'No summary available.'))
    
    categories = ['Profitability', 'Efficiency', 'Solvency', 'Growth', 'PerShare_CF', 'Forecast']
    cols = st.columns(2)
    for i, cat in enumerate(categories):
        with cols[i % 2]:
            cat_data = ai_data.get(cat, {})
            with st.expander(f"📌 {cat} (Score: {cat_data.get('score', 'N/A')} / 10)", expanded=True):
                st.write(f"**結論:** {cat_data.get('conclusion', '')}")
                for d in cat_data.get('details', []): st.write(d)
    st.caption(f"Last updated: {ai_data.get('updated_date', 'Unknown')}")


# ==========================================
# メインビュー統合
# ==========================================
def render_stock_analysis_view(
    ts_code: str, 
    start_date: Optional[date] = None, 
    end_date: Optional[date] = None, 
    is_dark_mode: bool = True, 
    compare_codes: Optional[list] = None, 
    ma_periods: Optional[list] = None,
    lang: str = "ja",
    name: Optional[str] = None,
    industry: Optional[str] = None,
    market: Optional[str] = None
):
    # データを取得
    df = db_client.get_stock_data(ts_code, limit=2000)
    
    # 実際の実績期間を算出
    period_str = "N/A"
    if not df.empty:
        try:
            d_min_raw = str(df['trade_date'].min())
            d_max_raw = str(df['trade_date'].max())
            if len(d_min_raw) >= 8 and len(d_max_raw) >= 8:
                d_min_fmt = f"{d_min_raw[:4]}-{d_min_raw[4:6]}-{d_min_raw[6:8]}"
                d_max_fmt = f"{d_max_raw[:4]}-{d_max_raw[4:6]}-{d_max_raw[6:8]}"
                period_str = f"{d_min_fmt} ～ {d_max_fmt}"
        except Exception:
            pass

    # サイドバーに銘柄情報を表示
    with st.sidebar:
        # st.write(f"### {ts_code}") # 表示不要
        # st.header("銘柄詳細" if lang == "ja" else "Stock Details") # 表示不要
        # st.markdown(f"**コード**: `{ts_code}`") # 表示不要
        # if name: st.markdown(f"**銘柄名**: {name}") # 表示不要
        if industry: st.markdown(f"**業種**: {industry}")
        if market: st.markdown(f"**市場**: {market}")
        st.divider()
        st.markdown(f"**データ期間**")
        st.markdown(f"{period_str}")

    # メイン画面のヘッダー
    # st.title(header_title) # 表示不要

    tabs = st.tabs(
        ["📈 テクニカル", "📊 業績・財務", "📋 詳細財務", "🧠 AI分析", "⚖️ 比較(ベンチマーク)"] if lang == "ja" else (
        ["📈 Technical", "📊 Financials", "📋 Fina Detail", "🧠 AI Insight", "⚖️ Benchmark"] if lang == "en" else
        ["📈 技术分析", "📊 财务业绩", "📋 财务详细", "🧠 AI分析", "⚖️ 比较基准"]
    ))

    with tabs[0]: render_lightweight_chart(df, ts_code, is_dark_mode, ma_periods, lang, bar_spacing=20)
    with tabs[1]: render_financial_view(ts_code, is_dark_mode, lang)
    with tabs[2]: render_detailed_financial_view(ts_code, is_dark_mode, lang)
    with tabs[3]: render_ai_view(ts_code, is_dark_mode, lang)
    
    if compare_codes:
        with tabs[4]: render_comparison_view(ts_code, compare_codes, start_date, end_date, is_dark_mode, lang)
    else:
        with tabs[4]: st.info("👈 サイドバーから「比較銘柄」を選択してください。" if lang == "ja" else ("👈 Please select a comparison stock from the sidebar." if lang == "en" else "👈 请从侧边栏选择比较指标。"))
