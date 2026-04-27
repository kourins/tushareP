import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from src.core import db_client

def render_financial_analysis_v2(ts_code: str, lang: str = "ja"):
    """
    4つのステークホルダー視点による多角的財務分析ダッシュボード
    """
    # データの取得 (120件 = 四半期30年分程度)
    df = db_client.get_financial_analysis_data(ts_code, limit=120)
    
    if df.empty:
        st.warning("分析に必要な財務データが見つかりません。" if lang == "ja" else "Financial data for analysis not found.")
        return

    # 前処理: 日付フォーマット
    df['end_date_str'] = pd.to_datetime(df['end_date'].astype(str), format='%Y%m%d', errors='coerce').dt.strftime('%Y/%m/%d')
    
    # 分析期間のサマリー
    d_start = df['end_date_str'].iloc[0]
    d_end = df['end_date_str'].iloc[-1]
    st.info(f"📅 分析期間: {d_start} 〜 {d_end} (データ数: {len(df)} 決算期)")

    # セクション 1: 時系列トレンド (超長期)
    st.subheader("📊 超長期トレンド (最大30年)" if lang == "ja" else "📊 Ultra Long-term Trend (Max 30y)")
    render_30y_trend(df)

    # セクション 2-5: 4つの視点 (グリッド配置)
    st.markdown("---")
    st.subheader("🎯 4つの主要ステークホルダー視点" if lang == "ja" else "🎯 4 Main Stakeholder Perspectives")
    
    col1, col2 = st.columns(2)
    
    # 指標の最新値 (最新の決算期)
    latest = df.iloc[-1]
    
    with col1:
        # ① 投資家 (Equity View)
        with st.container(border=True):
            st.markdown("#### 💎 投資家 (Equity View) - 成長とリターン" if lang == "ja" else "#### 💎 Investors (Equity View) - Growth & Return")
            render_investor_view(df, latest, lang)
            
        # ③ 経営者 (Management View)
        with st.container(border=True):
            st.markdown("#### ⚙️ 経営者 (Management View) - 効率とコスト" if lang == "ja" else "#### ⚙️ Management View - Efficiency & Cost")
            render_management_view(df, latest, lang)

    with col2:
        # ② 債権者 (Debt View)
        with st.container(border=True):
            st.markdown("#### 🛡️ 債権者 (Debt View) - 安全性とリスク" if lang == "ja" else "#### 🛡️ Creditors (Debt View) - Safety & Risk")
            render_creditor_view(df, latest, lang)

        # ④ M&A 投資家 (Acquirer View)
        with st.container(border=True):
            st.markdown("#### 🤝 M&A・買収者 (Acquirer View) - 資産と価値" if lang == "ja" else "#### 🤝 M&A (Acquirer View) - Assets & Value")
            render_acquirer_view(df, latest, lang)

    # セクション 6: 構造変化 & マクロ視点 (新規)
    st.markdown("---")
    st.subheader("🏢 構造変化 & マクロ分析 (Ultra Long View)" if lang == "ja" else "🏢 Structural & Macro Analysis")
    render_structural_macro_analysis(df, lang)

    # セクション 7: 品質チェック (旧セクション 6)
    st.markdown("---")
    st.subheader("🔍 品質分析 (Quality & Integrity)" if lang == "ja" else "🔍 Quality Analysis")
    render_quality_check(df, latest, lang)

def render_30y_trend(df: pd.DataFrame):
    """30年トレンドチャート (成長フェーズ判定付き)"""
    fig = go.Figure()
    
    # フェーズ判定用 ( tr_yoy を使用)
    # 高成長: > 20%, 安定: 5-20%, 停滞/低迷: < 5%
    if 'tr_yoy' in df.columns:
        # フェーズの背景色設定 (簡易的に大きなスパンで表示)
        # 実際にはデータポイントごとに色を変えるのは煩雑なため、形状ラインで補足
        pass

    # 売上高 (棒)
    fig.add_trace(go.Bar(
        x=df['end_date_str'], y=df['total_revenue'], 
        name='売上高', marker_color='rgba(100, 149, 237, 0.4)',
        yaxis='y'
    ))
    
    # 純利益 (折れ線)
    fig.add_trace(go.Scatter(
        x=df['end_date_str'], y=df['n_income'], 
        name='純利益', line=dict(color='#ff4b4b', width=2.5),
        yaxis='y'
    ))
    
    # ROE (右軸)
    if 'roe' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['end_date_str'], y=df['roe'], 
            name='ROE (%)', line=dict(color='#00c9a7', width=2),
            yaxis='y2'
        ))

    # 成長率 ( tr_yoy ) もサブで表示
    if 'tr_yoy' in df.columns:
        fig.add_trace(go.Scatter(
            x=df['end_date_str'], y=df['tr_yoy'], 
            name='売上成長率 (%)', line=dict(color='rgba(255, 255, 255, 0.3)', width=1, dash='dot'),
            yaxis='y2'
        ))

    fig.update_layout(
        template='plotly_dark',
        height=450,
        margin=dict(l=50, r=50, t=20, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        yaxis=dict(title="金額 (元)", showgrid=False),
        yaxis2=dict(title="ROE / 成長率 (%)", overlaying='y', side='right', showgrid=False, range=[-20, 60]),
        hovermode="x unified"
    )
    st.plotly_chart(fig, use_container_width=True)

def render_structural_macro_analysis(df: pd.DataFrame, lang: str):
    """構造変化とマクロ視点の分析"""
    c1, c2 = st.columns(2)
    
    with c1:
        st.write("📈 **資産構成の変遷 (Structural Shift)**")
        # 流動資産比率 vs 固定資産比率 のエリアチャート
        fig_struct = go.Figure()
        if 'ca_to_assets' in df.columns:
            fig_struct.add_trace(go.Scatter(
                x=df['end_date_str'], y=df['ca_to_assets'], 
                name='流動資産比率', stackgroup='one', fillcolor='rgba(0, 201, 167, 0.5)'
            ))
            # 非流動資産 = 100 - 流動資産 (簡易)
            fig_struct.add_trace(go.Scatter(
                x=df['end_date_str'], y=100 - df['ca_to_assets'], 
                name='非流動(固定)資産', stackgroup='one', fillcolor='rgba(255, 255, 255, 0.1)'
            ))
        fig_struct.update_layout(height=300, template='plotly_dark', margin=dict(l=0,r=0,t=20,b=0), yaxis_range=[0, 100])
        st.plotly_chart(fig_struct, use_container_width=True)
        st.caption("30年前から現在にかけての資産構成の変化（資産軽設備化・重設備化の可視化）")

    with c2:
        st.write("🔄 **景気循環と収益相関 (Cycle Analysis)**")
        # 売上成長率 vs 利益成長率 の散布図 (サイクルの検出)
        fig_cycle = go.Figure()
        if 'tr_yoy' in df.columns:
            # 最新に近いほど濃い色にする
            # 簡易的に散布図
            fig_cycle.add_trace(go.Scatter(
                x=df['tr_yoy'], y=df['roe_yoy'] if 'roe_yoy' in df.columns else df['netprofit_margin'],
                mode='markers+lines',
                marker=dict(size=8, color=df.index, colorscale='Viridis', showscale=False),
                line=dict(width=1, color='rgba(255,255,255,0.2)'),
                name='成長相関'
            ))
            fig_cycle.update_layout(
                height=300, template='plotly_dark', margin=dict(l=0,r=0,t=20,b=0),
                xaxis_title="売上成長率 (%)", yaxis_title="ROE改善度 / 利益率"
            )
        st.plotly_chart(fig_cycle, use_container_width=True)
        st.caption("売上成長と利益の連動性。軌跡が円を描く場合は景気循環の影響大")

    # インフレ耐性と在庫品質
    st.write("🔍 **詳細ドリルダウン: 耐性と回転**")
    cc1, cc2 = st.columns(2)
    
    with cc1:
        # インフレ耐性: 粗利率の維持能力
        avg_gm = df['grossprofit_margin'].mean() if 'grossprofit_margin' in df.columns else 0
        current_gm = df['grossprofit_margin'].iloc[-1] if 'grossprofit_margin' in df.columns else 0
        diff = current_gm - avg_gm
        
        st.write("**💪 コスト価格転嫁力 (Inf-Def Resilience)**")
        res_status = "強 (価格決定権あり)" if diff > 0 else "弱 (コスト圧迫傾向)"
        st.markdown(f"判定: <span style='font-size:1.2rem; font-weight:700; color:{'#00c9a7' if diff > 0 else '#ff4b4b'};'>{res_status}</span>", unsafe_allow_html=True)
        st.caption(f"30年平均粗利率({avg_gm:.1f}%) と 現在({current_gm:.1f}%) の乖離分析")

    with cc2:
        # 在庫の質: 売上成長 vs 在庫周転日数 (代用指標: 売上成長)
        st.write("**⚠️ 在庫の質・回転 (Asset Mobility)**")
        if 'tr_yoy' in df.columns:
            recent_tr_grow = df['tr_yoy'].iloc[-4:].mean() 
            if recent_tr_grow < -10:
                st.error("警告: 売上成長が急減速しています" if lang == "ja" else "Warning: Growth deccelerating")
            elif recent_tr_grow > 10:
                st.success("良好: 売上が順調に拡大しています" if lang == "ja" else "Good: Strong growth")
            else:
                st.info("中立: 安定した推移です" if lang == "ja" else "Neutral: Stable trend")
        st.caption(f"最新の売上成長率に基づく営業クオリティ")

def render_investor_view(df: pd.DataFrame, latest: pd.Series, lang: str):
    """投資家視点"""
    c1, c2, c3 = st.columns(3)
    c1.metric("EPS (最新)" if lang == "ja" else "EPS (Latest)", f"{latest.get('eps', 0):.2f}", f"{latest.get('basic_eps_yoy', 0):.1f}%")
    c2.metric("ROE (%)", f"{latest.get('roe', 0):.1f}%")
    c3.metric("純利益率 (%)" if lang == "ja" else "Net Margin (%)", f"{latest.get('netprofit_margin', 0):.1f}%")
    
    # EPS成長トレンド
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df['end_date_str'], y=df['eps'], name='EPS', fill='tozeroy', line_color='#60a5fa'))
    fig.update_layout(height=200, template='plotly_dark', margin=dict(l=0,r=0,t=0,b=0), xaxis_visible=False)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("EPS(1株当たり利益)の時系列推移" if lang == "ja" else "EPS Time-series Trend")

def render_creditor_view(df: pd.DataFrame, latest: pd.Series, lang: str):
    """債権者視点"""
    c1, c2, c3 = st.columns(3)
    c1.metric("負債比率" if lang == "ja" else "Debt Ratio", f"{latest.get('debt_to_assets', 0):.1f}%")
    c2.metric("流動比率" if lang == "ja" else "Current Ratio", f"{latest.get('current_ratio', 0):.2f}")
    c3.metric("速動比率" if lang == "ja" else "Quick Ratio", f"{latest.get('quick_ratio', 0):.1f}")
    
    # 負債比率推移
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df['end_date_str'], y=df['debt_to_assets'], name='負債比率', marker_color='#94a3b8'))
    fig.add_hline(y=50, line_dash="dash", line_color="red", annotation_text="警戒域(50%)" if lang == "ja" else "Alert (50%)")
    fig.update_layout(height=200, template='plotly_dark', margin=dict(l=0,r=0,t=0,b=0), xaxis_visible=False)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("資産負債率(%)の推移と安全性域" if lang == "ja" else "Debt-to-Assets Ratio Trend & Safety Zone")

def render_management_view(df: pd.DataFrame, latest: pd.Series, lang: str):
    """経営者視点"""
    c1, c2, c3 = st.columns(3)
    c1.metric("総資産回転率" if lang == "ja" else "Asset Turn", f"{latest.get('assets_turn', 0):.2f}x")
    c2.metric("売掛金回転率" if lang == "ja" else "AR Turn", f"{latest.get('ar_turn', 0):.2f}x")
    c3.metric("R&D比率" if lang == "ja" else "R&D Ratio", f"{(latest.get('rd_exp', 0) / (latest.get('total_revenue', 1) or 1) * 100):.1f}%")
    
    # 効率性指標 (回転率)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df['end_date_str'], y=df['ca_turn'], name='流動資産回転率' if lang == "ja" else 'Current Asset Turn'))
    fig.add_trace(go.Scatter(x=df['end_date_str'], y=df['fa_turn'], name='固定資産回転率' if lang == "ja" else 'Fixed Asset Turn'))
    fig.update_layout(height=200, template='plotly_dark', margin=dict(l=0,r=0,t=0,b=0), xaxis_visible=False)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("資産回転率：経営の効率性（高いほど良）" if lang == "ja" else "Asset Turnover: Efficiency (Higher is Better)")

def render_acquirer_view(df: pd.DataFrame, latest: pd.Series, lang: str):
    """M&A・買収者視点"""
    c1, c2, c3 = st.columns(3)
    # EBITDA (億元)
    ebitda_bn = latest.get('ebitda', 0) / 1e8 if latest.get('ebitda') else 0
    c1.metric("EBITDA", f"{ebitda_bn:.1f} 億" if lang == "ja" else f"{ebitda_bn:.1f} BN")
    c2.metric("FCFF (1株)", f"{latest.get('fcff_ps', 0):.2f}")
    c3.metric("有形資産/負債比" if lang == "ja" else "Tangible/Debt Ratio", f"{latest.get('tangibleasset_to_netdebt', 0):.1f}%" if latest.get('tangibleasset_to_netdebt') else "N/A")
    
    # 自由キャッシュフロー(FCFF)推移
    fig = go.Figure()
    fig.add_trace(go.Bar(x=df['end_date_str'], y=df['fcff'], name='FCFF', marker_color='#10b981'))
    fig.update_layout(height=200, template='plotly_dark', margin=dict(l=0,r=0,t=0,b=0), xaxis_visible=False)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("企業所得自由キャッシュフロー(FCFF)の推移" if lang == "ja" else "Free Cash Flow to Firm (FCFF) Trend")

def render_quality_check(df: pd.DataFrame, latest: pd.Series, lang: str):
    """品質チェック"""
    c1, c2, c3 = st.columns(3)
    
    # 非経常損益比率
    extra_ratio = (latest.get('extra_item', 0) or 0) / (abs(latest.get('n_income', 1)) or 1) * 100
    status = ("良好" if lang == "ja" else "Good") if abs(extra_ratio) < 15 else ("要注意" if lang == "ja" else "Watch")
    color = "green" if abs(extra_ratio) < 15 else "orange"
    
    with c1:
        st.write("**⚠️ 非経常損益比率**" if lang == "ja" else "**⚠️ Non-recurring Ratio**")
        st.markdown(f"<span style='color:{color}; font-size:1.5rem; font-weight:700;'>{status} ({extra_ratio:.1f}%)</span>", unsafe_allow_html=True)
        st.caption("利益のうち本業以外が占める割合" if lang == "ja" else "Portion of non-core profit")

    # 利益の現金化能力 (OCF / Net Income)
    with c2:
        st.write("**💸 現金化能力 (OCF比率)**" if lang == "ja" else "**💸 Cash Conversion (OCF %)**")
        st.markdown(f"<span style='color:white; font-size:1.5rem; font-weight:700;'>{latest.get('q_ocf_to_sales', 0):.1f}%</span>", unsafe_allow_html=True)
        st.caption("売上のうち現金で回収できている割合" if lang == "ja" else "OCF to Sales ratio")

    # 杜邦分析（ROE分解）の簡易表示
    with c3:
        st.write("**🧩 ROEデコンポジション**" if lang == "ja" else "**🧩 ROE Decomposition**")
        margin = latest.get('netprofit_margin', 0) or 0
        turn = latest.get('assets_turn', 0) or 0
        lev = latest.get('assets_to_eqt', 1) or 1
        st.markdown(f"<small>{'純利率' if lang == 'ja' else 'Margin'} {margin:.1f}% × {'回転率' if lang=='ja' else 'Turn'} {turn:.2f} × {'ﾚﾊﾞﾚｯｼﾞ' if lang=='ja' else 'Lev'} {lev:.1f}</small>", unsafe_allow_html=True)
        st.caption("ROEを3要素に分解してボトルネックを特定" if lang == "ja" else "Identifying bottleneck via DuPont Analysis")
