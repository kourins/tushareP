"""
Settings View
Configuration for strategies and LLM models
"""

import streamlit as st
import yaml
import json
from pathlib import Path
import sys

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from src.views.components.layouts import section_header, subsection_header
from src.views.components.cards import render_info_card


def load_llm_config():
    """Load LLM configuration"""
    config_path = project_root.parent / "shared_config" / "llm_models.yaml"
    
    if not config_path.exists():
        return None
    
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def save_llm_config(config: dict):
    """Save LLM configuration"""
    config_path = project_root.parent / "shared_config" / "llm_models.yaml"
    
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, allow_unicode=True, default_flow_style=False)


def load_strategy_configs():
    """Load all strategy configurations"""
    strategies_dir = project_root / "config" / "strategies"
    
    if not strategies_dir.exists():
        return {}
    
    strategies = {}
    
    for file in strategies_dir.glob("*.json"):
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
                strategies[file.stem] = data
        except Exception as e:
            st.warning(f"戦略ファイルの読み込みに失敗しました：{file.name} - {str(e)}")
    
    return strategies


def render_llm_settings():
    """Render LLM configuration settings"""
    subsection_header("LLM モデル設定", icon="🤖")
    
    st.markdown(
        """
    <p style="color: #94a3b8; font-size: 0.9rem; margin-bottom: 1rem;">
        yukizou で使用する LLM モデルを設定します。ローカル Ollama サーバーまたはクラウド API を利用できます。
    </p>
    """,
        unsafe_allow_html=True,
    )
    
    config = load_llm_config()
    
    if config is None:
        st.error("LLM 設定ファイルが見つかりません。")
        return
    
    # Cloud Models
    st.markdown("### ☁️ クラウドモデル")
    
    for i, model in enumerate(config.get("cloud_models", [])):
        with st.expander(
            f"{model.get('id', 'Unknown')} - {model.get('description', '')}",
            expanded=False,
        ):
            col1, col2 = st.columns([3, 1])
            
            with col1:
                st.write(f"**Provider:** {model.get('provider', 'N/A')}")
                st.write(f"**Description:** {model.get('description', 'N/A')}")
            
            with col2:
                enabled = st.checkbox(
                    "有効",
                    value=model.get("enabled", False),
                    key=f"cloud_model_{i}",
                )
                
                if enabled != model.get("enabled", False):
                    model["enabled"] = enabled
                    st.rerun()
    
    # Local Models
    st.markdown("### 🏠 ローカルモデル (Ollama)")
    
    for i, model in enumerate(config.get("local_models", [])):
        with st.expander(
            f"{model.get('id', 'Unknown')} - {model.get('description', '')}",
            expanded=False,
        ):
            col1, col2 = st.columns([3, 1])
            
            with col1:
                st.write(f"**Provider:** {model.get('provider', 'N/A')}")
                st.write(f"**Model:** {model.get('model_name', 'N/A')}")
                st.write(f"**API URL:** {model.get('api_url', 'N/A')}")
                st.write(f"**Description:** {model.get('description', 'N/A')}")
            
            with col2:
                enabled = st.checkbox(
                    "有効",
                    value=model.get("enabled", False),
                    key=f"local_model_{i}",
                )
                
                if enabled != model.get("enabled", False):
                    model["enabled"] = enabled
                    st.rerun()
    
    # Save button
    st.divider()
    
    if st.button("設定を保存", type="primary"):
        save_llm_config(config)
        st.success("設定を保存しました！")


def render_strategy_settings():
    """Render strategy configuration settings"""
    subsection_header("戦略設定", icon="📊")
    
    st.markdown(
        """
    <p style="color: #94a3b8; font-size: 0.9rem; margin-bottom: 1rem;">
        AI 異常検知戦略のパラメータを設定します。
    </p>
    """,
        unsafe_allow_html=True,
    )
    
    strategies = load_strategy_configs()
    
    if not strategies:
        st.warning("戦略設定ファイルが見つかりません。")
        return
    
    selected_strategy = st.selectbox(
        "編集する戦略を選択",
        options=list(strategies.keys()),
        key="strategy_select",
    )
    
    if selected_strategy:
        strategy_data = strategies[selected_strategy]
        
        # Display strategy info
        col1, col2 = st.columns([2, 1])
        
        with col1:
            st.markdown(f"### {strategy_data.get('name', selected_strategy)}")
            st.write(strategy_data.get("description", "No description"))
        
        with col2:
            st.metric("バージョン", strategy_data.get("version", "N/A"))
        
        st.divider()
        
        # Editable parameters
        st.markdown("### 🛠 パラメータ編集")
        
        # Feature params
        with st.expander("📊 特徴量設定", expanded=True):
            feature_params = strategy_data.get("feature_params", {})
            
            for key, value in feature_params.items():
                if isinstance(value, int):
                    new_value = st.number_input(
                        key,
                        value=value,
                        key=f"feature_{key}",
                    )
                    feature_params[key] = new_value
                elif isinstance(value, float):
                    new_value = st.number_input(
                        key,
                        value=value,
                        format="%.4f",
                        key=f"feature_{key}",
                    )
                    feature_params[key] = new_value
                else:
                    st.text_input(
                        key,
                        value=str(value),
                        key=f"feature_{key}",
                    )
        
        # Model params
        with st.expander("🤖 モデル設定", expanded=False):
            model_params = strategy_data.get("model_params", {})
            
            for key, value in model_params.items():
                if isinstance(value, int):
                    new_value = st.number_input(
                        key,
                        value=value,
                        key=f"model_{key}",
                    )
                    model_params[key] = new_value
                elif isinstance(value, float):
                    new_value = st.number_input(
                        key,
                        value=value,
                        format="%.4f",
                        key=f"model_{key}",
                    )
                    model_params[key] = new_value
                else:
                    st.text_input(
                        key,
                        value=str(value),
                        key=f"model_{key}",
                    )
        
        # Signal params
        with st.expander("🔔 シグナル設定", expanded=False):
            signal_params = strategy_data.get("signal_params", {})
            
            for key, value in signal_params.items():
                st.json({key: value})
        
        # Save button
        st.divider()
        
        col1, col2 = st.columns([3, 1])
        
        with col1:
            st.info("変更は一時的です。永続化するには JSON ファイルを直接編集してください。")
        
        with col2:
            if st.button("保存", type="primary", use_container_width=True):
                # Save to file
                strategy_path = project_root / "config" / "strategies" / f"{selected_strategy}.json"
                
                with open(strategy_path, "w", encoding="utf-8") as f:
                    json.dump(strategy_data, f, indent=2, ensure_ascii=False)
                
                st.success("保存しました！")


def render_app_settings():
    """Render application settings"""
    subsection_header("アプリケーション設定", icon="⚙️")
    
    st.markdown(
        """
    <p style="color: #94a3b8; font-size: 0.9rem; margin-bottom: 1rem;">
        yukizou ダッシュボードの表示設定をカスタマイズします。
    </p>
    """,
        unsafe_allow_html=True,
    )
    
    # Theme selection
    st.selectbox(
        "テーマ",
        options=["ダーク (推奨)", "ライト"],
        index=0,
        key="theme_select",
    )
    
    # Default page
    st.selectbox(
        "起動時ページ",
        options=["🏠 Dashboard", "🤖 AI 異常検知", "📈 銘柄 Explorer"],
        index=0,
        key="default_page_select",
    )
    
    # Data refresh interval
    st.selectbox(
        "データ更新間隔",
        options=["手動", "5 分", "15 分", "30 分", "1 時間"],
        index=0,
        key="refresh_interval_select",
    )
    
    st.info("これらの設定は現在開発中です。")


def render_settings_view():
    """Render the main settings view"""
    
    st.markdown(
        """
    <div style="margin-bottom: 1.5rem;">
        <h1 style="color: #fafafa; margin: 0;">⚙️ Settings</h1>
        <p style="color: #94a3b8; margin: 0.5rem 0 0 0; font-size: 0.95rem;">
            戦略、LLM モデル、アプリケーション設定を管理します。
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
    
    st.divider()
    
    # Settings tabs
    tab1, tab2, tab3 = st.tabs(
        ["🤖 LLM モデル", "📊 戦略設定", "⚙️ アプリ設定"]
    )
    
    with tab1:
        render_llm_settings()
    
    with tab2:
        render_strategy_settings()
    
    with tab3:
        render_app_settings()
