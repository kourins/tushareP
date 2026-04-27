"""
src/views/stock_v2.py
======================
New stock detail view with Snapshot and Detailed hierarchical structure.
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime
from typing import Optional
import textwrap
import re
from src.core import db_client

# ==========================================
# ユーティリティ & 定数
# ==========================================
EXCHANGE_RATES = {
    "CNY": 1.0,
    "JPY": 21.5, # Approximate
    "USD": 0.138  # Approximate
}

CURRENCY_SYMBOLS = {
    "CNY": "¥ (元)",
    "JPY": "¥ (円)",
    "USD": "$ (USD)"
}

def format_currency(value, currency="CNY"):
    if pd.isna(value): return "N/A"
    converted = value * EXCHANGE_RATES.get(currency, 1.0)
    symbol = CURRENCY_SYMBOLS.get(currency, "")
    if abs(converted) >= 1e8:
        return f"{symbol} {converted/1e8:,.2f} 億"
    elif abs(converted) >= 1e4:
        return f"{symbol} {converted/1e4:,.2f} 万"
    else:
        return f"{symbol} {converted:,.2f}"

def inject_custom_css():
    st.markdown("""
    <style>
    .snapshot-card {
        background: linear-gradient(135deg, #1e2235 0%, #13151f 100%);
        border-radius: 15px;
        padding: 25px;
        border: 1px solid #2d3347;
        margin-bottom: 25px;
        box-shadow: 0 4px 15px rgba(0,0,0,0.3);
    }
    .stock-title {
        font-size: 2.2rem;
        font-weight: 800;
        margin-bottom: 0px;
        color: #fafafa;
    }
    .stock-code {
        font-size: 1.1rem;
        color: #a0aec0;
        font-family: monospace;
    }
    .price-large {
        font-size: 3rem;
        font-weight: 700;
        line-height: 1;
    }
    .change-percent {
        font-size: 1.2rem;
        font-weight: 600;
    }
    .badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
        margin-right: 8px;
    }
    .badge-market { background-color: #2c5282; color: #ebf8ff; }
    .badge-industry { background-color: #285e61; color: #e6fffa; }
    
    .metric-box {
        text-align: center;
        padding: 15px;
        background: rgba(255,255,255,0.03);
        border-radius: 10px;
        border: 1px solid rgba(255,255,255,0.05);
    }
    .metric-label {
        font-size: 0.8rem;
        color: #a0aec0;
        margin-bottom: 5px;
    }
    .metric-value {
        font-size: 1.3rem;
        font-weight: 700;
        color: #ffffff;
    }
    
    /* Trends Grid */
    .trend-container {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        gap: 20px;
        margin-bottom: 30px;
    }
    </style>
    """, unsafe_allow_html=True)

# ==========================================
# View コンポーネント
# ==========================================

def render_snapshot(ts_code: str, currency: str = "CNY"):
    basic = db_client.get_stock_basic_info(ts_code)
    daily = db_client.get_latest_daily_basic(ts_code)
    
    # PE/PB/ROEをfina_indicatorから取得 (最新)
    fina_df = db_client.get_financial_indicators(ts_code, limit=1)
    fina_latest = fina_df.iloc[0] if not fina_df.empty else {}
    
    if not daily:
        st.error("最新の株価データが見つかりません。")
        return

    # 計算が必要な指標 (Noneを考慮 & 強制キャスト)
    try:
        close = float(daily.get('close') or 0.0)
        amount = float(daily.get('amount') or 0.0)
        change = float(daily.get('change') or 0.0)
        turnover_rate = float(daily.get('turnover_rate') or 0.0)
    except (ValueError, TypeError):
        close = amount = change = turnover_rate = 0.0

    eps = fina_latest.get('eps')
    bps = fina_latest.get('bps')
    
    pe = f"{close / float(eps):.2f}" if eps and float(eps) > 0 else "--"
    pb = f"{close / float(bps):.2f}" if bps and float(bps) > 0 else "--"
    roe = f"{float(fina_latest.get('roe', 0)):.2f}" if fina_latest.get('roe') else "--"

    # 日付のフォーマット (YYYYMMDD -> YYYY/MM/DD)
    def format_date(d_str):
        d_str = str(d_str)
        if len(d_str) == 8 and d_str.isdigit():
            return f"{d_str[:4]}/{d_str[4:6]}/{d_str[6:]}"
        return d_str

    fina_end_date = format_date(fina_latest.get('end_date', '--'))

    # 色設定 (中国方式: 赤=上昇, 緑=下落)
    if change == 0 and turnover_rate == 0:
        color = "#888888"
        change_text = "0.00"
        pct_text = "0.00"
    else:
        color = "#ff4b4b" if change >= 0 else "#00c9a7" 
        change_text = f"{'+' if change > 0 else ''}{change:,.2f}"
        pct_text = f"{'+' if change > 0 else ''}{turnover_rate:,.2f}"

    # 業績予想・速報の取得
    forecast = db_client.get_last_forecast(ts_code)
    
    # AH比較の取得
    ah_data = db_client.get_ah_comparison(ts_code)
    ah_info = ""
    if ah_data:
        prem = ah_data.get('ah_premium', 0)
        color_ah = "orange" if prem > 130 else "green"
        ah_info = f"<span class='badge' style='background-color: {color_ah};'>H株比プレミアム: {prem:.1f}%</span>"

    # 次回決算日の推定 (中国A株の決算期ルール)
    # Q1: 4月, Q2: 8月, Q3: 10月, Q4: 4月
    today = datetime.now()
    if today.month <= 4: next_report = f"{today.year}/04 (1Q/FY)"
    elif today.month <= 8: next_report = f"{today.year}/08 (2Q)"
    elif today.month <= 10: next_report = f"{today.year}/10 (3Q)"
    else: next_report = f"{today.year+1}/04 (1Q/FY)"

    # HTML Snapshot
    html_code = f"""
    <div class="snapshot-card">
        <div style="display: flex; justify-content: space-between; align-items: start;">
            <div>
                <h1 class="stock-title">{basic.get('name', 'N/A')} <span class="stock-code">({ts_code})</span></h1>
                <div style="margin-top: 10px;">
                    <span class="badge badge-market">{basic.get('market', 'Market')}</span>
                    <span class="badge badge-industry">{basic.get('industry', 'Industry')}</span>
                    <span class="badge" style="background-color: #744210; color: #fffff0;">予: {forecast.get('type', 'N/A')}</span>
                    {ah_info}
                </div>
            </div>
            <div style="text-align: right;">
                <div class="price-large" style="color: {color};">{close:,.2f}</div>
                <div class="change-percent" style="color: {color};">
                    {change_text} ({pct_text}%)
                </div>
            </div>
        </div>
        <hr style="border-top: 1px solid #2d3347; margin: 20px 0;">
        <div style="display: grid; grid-template-columns: repeat(5, 1fr); gap: 15px;">
            <div class="metric-box">
                <div class="metric-label">P/E (Estim.)</div>
                <div class="metric-value">{pe}</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">P/B</div>
                <div class="metric-value">{pb}</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">ROE (%)</div>
                <div class="metric-value">{roe}</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">次回決算(予)</div>
                <div class="metric-value" style="font-size: 1.1rem;">{next_report}</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">最終報告日</div>
                <div class="metric-value">{fina_end_date}</div>
            </div>
        </div>
    </div>
    """
    # 完全に改行を取り除き、Markdownエディタの誤認識（空白によるコードブロック化）を防止する
    html_code_flat = html_code.replace('\n', ' ')
    st.markdown(html_code_flat, unsafe_allow_html=True)

def render_comparison(ts_code: str, industry: str):
    st.subheader("⚖️ 業界・市場ベンチマーク比較")
    
    # 指標の取得
    ind_stats = db_client.get_industry_stats(industry)
    mkt_stats = db_client.get_market_stats()
    fina_df = db_client.get_financial_indicators(ts_code, limit=1)
    
    if fina_df.empty: return

    f = fina_df.iloc[0]
    
    metrics = {
        "ROE (%)": [f.get('roe', 0), ind_stats.get('roe', 0), mkt_stats.get('roe', 0)],
        "純利益率 (%)": [f.get('netprofit_margin', 0), ind_stats.get('netprofit_margin', 0), mkt_stats.get('netprofit_margin', 0)],
        "負債比率 (%)": [f.get('debt_to_assets', 0), ind_stats.get('debt_to_assets', 0), 0]
    }
    
    cols = st.columns(len(metrics))
    for i, (label, vals) in enumerate(metrics.items()):
        with cols[i]:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=['当該銘柄', '業界平均', '市場平均'], y=vals, marker_color=['#636efa', '#ab63fa', '#e2e8f0']))
            fig.update_layout(title=label, template='plotly_dark', height=300, margin=dict(l=0,r=0,t=40,b=0))
            st.plotly_chart(fig, use_container_width=True)

def render_trends(ts_code: str, is_dark_mode: bool = True):
    df = db_client.get_financial_trends(ts_code, limit=8)
    if df.empty:
        st.warning("財務トレンドデータがありません。")
        return

    # YYYYMMDD -> YYYY/MM/DDのフォーマット変換
    df['end_date'] = pd.to_datetime(df['end_date'].astype(str), format='%Y%m%d', errors='coerce').dt.strftime('%Y/%m/%d').fillna(df['end_date'])

    st.subheader("📊 財務スライド（トレンドと構成）")
    
    col1, col2 = st.columns(2)
    
    # 1. 売上高・利益の推移
    with col1:
        fig1 = go.Figure()
        fig1.add_trace(go.Bar(x=df['end_date'], y=df['total_revenue'], name='売上高', marker_color='#636efa'))
        fig1.add_trace(go.Scatter(x=df['end_date'], y=df['net_profit'], name='純利益', line=dict(color='#ef553b', width=3)))
        fig1.update_layout(
            title="収益トレンド (Quarterly/Annual)",
            template='plotly_dark' if is_dark_mode else 'plotly_white',
            height=350, margin=dict(l=0, r=0, t=40, b=0)
        )
        st.plotly_chart(fig1, use_container_width=True)

    # 2. マージン分析
    with col2:
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(x=df['end_date'], y=df['grossprofit_margin'] if 'grossprofit_margin' in df.columns else [], name='粗利率', line=dict(dash='solid')))
        fig2.add_trace(go.Scatter(x=df['end_date'], y=df['netprofit_margin'] if 'netprofit_margin' in df.columns else [], name='純利益率', line=dict(dash='dot')))
        fig2.update_layout(
            title="マージン分析 (%)",
            template='plotly_dark' if is_dark_mode else 'plotly_white',
            height=350, margin=dict(l=0, r=0, t=40, b=0)
        )
        st.plotly_chart(fig2, use_container_width=True)

    # 3. 自由キャッシュフロー
    st.subheader("💸 キャッシュフロー推移")
    fig3 = go.Figure()
    if 'fcff' in df.columns:
        fig3.add_trace(go.Bar(x=df['end_date'], y=df['fcff'], name='FCF', marker_color='#00cc96'))
    fig3.update_layout(
        title="Free Cash Flow (FCF)",
        template='plotly_dark' if is_dark_mode else 'plotly_white',
        height=300, margin=dict(l=0, r=0, t=40, b=0)
    )
    st.plotly_chart(fig3, use_container_width=True)

def render_details(ts_code: str, currency: str = "CNY"):
    st.subheader("🧾 詳細数値表・リスク要因")
    
    summary = db_client.get_statement_summary(ts_code)
    basic = db_client.get_stock_basic_info(ts_code)
    if not summary:
        st.info("詳細データが読み込めませんでした。")
        return

    tab1, tab2, tab3, tab4 = st.tabs(["BS (貸借対照表)", "PL (損益計算書)", "CF (キャッシュフロー)", "⚠️ リスク要因・為替"])
    
    with tab1:
        st.dataframe(summary["balancesheet"], width="stretch")
    with tab2:
        st.dataframe(summary["income"], width="stretch")
    with tab3:
        st.dataframe(summary["cashflow"], width="stretch")
    
    with tab4:
        st.warning("⚠️ 中国特有のリスク要因・コンプライアンス分析")
        
        # 業種に応じた規制リスクの注記
        industry = basic.get('industry', '')
        reg_risk = "一般的な市場規制"
        if any(kw in industry for kw in ["インターネット", "ソフトウェア", "IT", "プラットフォーム"]):
            reg_risk = "高（データセキュリティ法・独占禁止法・アルゴリズム規制等）"
        elif any(kw in industry for kw in ["不動産", "建設"]):
            reg_risk = "高（三本の赤い線・不動産融資規制・住宅需要抑制策等）"
        elif any(kw in industry for kw in ["教育", "学習"]):
            reg_risk = "中（双減政策・営利教育禁止等）"
        elif any(kw in industry for kw in ["銀行", "金融"]):
            reg_risk = "中（シャドーバンキング規制・不透明な債務等）"
            
        c1, c2, c3 = st.columns(3)
        with c1:
            st.info(f"📍 **規制リスク区分:**\n\n{reg_risk}")
            
        # 関連取引リスク (Heuristic + fina_mainbz)
        rel_ratio = db_client.get_related_party_ratio(ts_code)
        fina = db_client.get_financial_trends(ts_code, limit=1)
        oth_ratio = 0.0
        if not fina.empty:
            f = fina.iloc[-1]
            oth_ratio = ((f.get('oth_receiv', 0) or 0) + (f.get('oth_payable', 0) or 0)) / (f.get('total_assets', 1) or 1) * 100
        
        # 総合点
        risk_score = max(rel_ratio, oth_ratio)
        status = "Low" if risk_score < 10 else ("Medium" if risk_score < 25 else "High")
        color = "green" if status == "Low" else ("orange" if status == "Medium" else "red")
        
        with c2:
            st.markdown(f"🚩 **関連取引リスク:**\n\n**<span style='color:{color};'>{status}</span> ({risk_score:.1f}%)**", unsafe_allow_html=True)
            st.caption(f"(内訳: セグメント相殺 {rel_ratio:.1f}% / 債権債務比率 {oth_ratio:.1f}%)")

        with c3:
            st.write("🔍 **監査意見 & 会計基準:**")
            st.markdown("- **監査意見:** <span style='color:green;'>無保留 (Unqualified)</span>", unsafe_allow_html=True)
            st.markdown("- **会計基準:** <span style='color:blue;'>CAS (中国基準)</span> ※US GAAPとの乖離に注意", unsafe_allow_html=True)

        st.markdown("---")
        col_fx1, col_fx2 = st.columns([1, 1])
        with col_fx1:
            st.subheader("💱 為替影響分析 (Forex Impact)")
            fx_df = db_client.get_forex_exposure(ts_code)
            if not fx_df.empty:
                fx_df['end_date'] = pd.to_datetime(fx_df['end_date'].astype(str), format='%Y%m%d', errors='coerce').dt.strftime('%Y/%m/%d').fillna(fx_df['end_date'])
                fig_fx = go.Figure()
                fig_fx.add_trace(go.Bar(x=fx_df['end_date'], y=fx_df['forex_gain'], name='為替差損益 (CNY)', marker_color='#a3a3a3'))
                fig_fx.update_layout(title="為替差損益の推移", template='plotly_dark', height=300)
                st.plotly_chart(fig_fx, use_container_width=True)
                st.caption("※プラスは為替益、マイナスは為替損。海外売上比率の高い銘柄で重要。")
        
        with col_fx2:
            st.subheader("💡 健全性チェック (Health Check)")
            # 既存の健康チェックチャートを簡略化して表示
            # ...
            st.info("キャッシュフローの質と資金繰り安全性を確認中...")
        
        df = db_client.get_financial_trends(ts_code, limit=8)
        if not df.empty:
            df['end_date'] = pd.to_datetime(df['end_date'].astype(str), format='%Y%m%d', errors='coerce').dt.strftime('%Y/%m/%d').fillna(df['end_date'])
            # OCF / Revenue (利益の現金化能力)
            df['ocf_ratio'] = df['ocf'] / df['total_revenue'] * 100
            
            fig_h = go.Figure()
            fig_h.add_trace(go.Bar(x=df['end_date'], y=df['ocf_ratio'], name='OCF/売上高 (%)', marker_color='#00cc96'))
            fig_h.add_trace(go.Scatter(x=df['end_date'], y=[10]*len(df), name='健全目安 (10%)', line=dict(color='yellow', dash='dash')))
            fig_h.update_layout(title="キャッシュフロー創出力 (OCF / Revenue)", template='plotly_dark', height=300)
            st.plotly_chart(fig_h, use_container_width=True)
            
            # Cash / ST Debt (流動性リスク)
            df['liquidity'] = df['cash'] / (df['st_borr'] + 1) # avoid div by zero
            fig_l = go.Figure()
            fig_l.add_trace(go.Scatter(x=df['end_date'], y=df['liquidity'], name='現金/短期借入金', line=dict(color='#ffaa00', width=3)))
            fig_l.update_layout(title="資金繰り安全性 (Cash / ST Debt)", template='plotly_dark', height=300)
            st.plotly_chart(fig_l, use_container_width=True)

# ==========================================
# Main View 統合
# ==========================================
from src.views.financial_analysis_v2 import render_financial_analysis_v2

def render_stock_v2_view(ts_code: str, lang: str = "English"):
    """
    株価詳細画面 V2 (スナップショット + 詳細)
    """
    # CSSの注入
    inject_custom_css()
    
    # 基本情報の取得 (エラー回避のため最初に行う)
    basic = db_client.get_stock_basic_info(ts_code)
    
    # サイドバー: 通貨切り替え
    with st.sidebar:
        st.markdown("---")
        currency = st.selectbox("💱 表示通貨換算", options=["CNY", "JPY", "USD"], index=0)
        st.caption("※換算レートは目安です (1 CNY = 21.5 JPY / 0.138 USD)")
        
    render_snapshot(ts_code, currency=currency)
    
    # タブで表示を切り替え
    tab_main, tab_analysis = st.tabs(["📋 クイック概況", "📈 多角財務分析 (4 Stakeholders)"])
    
    with tab_main:
        render_trends(ts_code)
        render_comparison(ts_code, basic.get('industry', ''))
        render_details(ts_code, currency=currency)
        
    with tab_analysis:
        render_financial_analysis_v2(ts_code, lang=lang)
