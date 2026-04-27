import streamlit as st

def render_strategy_header(strategy: dict):
    """
    戦略のメタデータを美しく、わかりやすく表示する。
    """
    name = strategy.get("name", "Unknown Strategy")
    description = strategy.get("description", "No description provided.")
    
    # スタイル定義
    st.markdown(f"""
    <div style="
        background-color: #1e293b; 
        padding: 1.5rem; 
        border-radius: 0.75rem; 
        border-left: 5px solid #00c9a7;
        margin-bottom: 2rem;
    ">
        <div style="display: flex; align-items: center; margin-bottom: 0.5rem;">
            <span style="
                background-color: #00c9a7; 
                color: #0e1117; 
                padding: 0.2rem 0.6rem; 
                border-radius: 0.4rem; 
                font-size: 0.7rem; 
                font-weight: bold; 
                margin-right: 0.8rem;
                text-transform: uppercase;
            ">Strategy</span>
            <h2 style="margin: 0; color: #fafafa; font-size: 1.5rem;">{name}</h2>
        </div>
        <p style="color: #94a3b8; font-size: 1rem; margin-top: 0.5rem; line-height: 1.5;">{description}</p>
    </div>
    """, unsafe_allow_html=True)
    
    # パラメータ等の詳細
    with st.expander("🛠 戦略パラメータの詳細を確認"):
        col1, col2, col3 = st.columns(3)
        
        feature_params = strategy.get("feature_params", {})
        with col1:
            st.markdown("**📊 特徴量設定**")
            for k, v in feature_params.items():
                st.caption(f"{k}: `{v}`")
                
        model_params = strategy.get("model_params", {})
        with col2:
            st.markdown("**🤖 モデル設定**")
            for k, v in model_params.items():
                st.caption(f"{k}: `{v}`")
                
        backtest_params = strategy.get("backtest_params", {})
        if backtest_params:
            with col3:
                st.markdown("**🧪 バックテスト設定**")
                for k, v in backtest_params.items():
                    st.caption(f"{k}: `{v}`")
