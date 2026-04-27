"""
yukizou Dashboard - AI Financial Analysis Central
Rebuilt with modern design system and component architecture
"""

import streamlit as st
import pandas as pd
from pathlib import Path
import sys
from datetime import datetime, timedelta

# Add project root to path
project_root = Path(__file__).resolve().parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

# Import component library
from src.views.components.styles import inject_css
from src.views.components.layouts import (
    page_container,
    section_header,
    sidebar_section,
    sidebar_nav_button,
)

# Page configuration
st.set_page_config(
    page_title="⛄️ yukizou Dashboard",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject design system CSS
inject_css()


def init_session_state():
    """Initialize session state variables"""
    defaults = {
        "current_page": "dashboard",
        "selected_code": None,
        "selected_date": datetime.now() - timedelta(days=7),
        "refresh_key": 0,
    }
    
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def render_sidebar():
    """Render sidebar navigation"""
    # Branding
    st.sidebar.markdown(
        """
    <div style="padding: 1rem 0 1.5rem 0;">
        <h1 style="color: #00c9a7; margin: 0; font-size: 1.75rem;">⛄️ yukizou</h1>
        <p style="color: #64748b; font-size: 0.8rem; margin: 0.25rem 0 0 0;">
            AI Financial Analysis Central
        </p>
    </div>
    """,
        unsafe_allow_html=True,
    )
    
    st.sidebar.divider()
    
    # Navigation buttons
    nav_items = [
        ("🏠 Dashboard", "dashboard"),
        ("🤖 AI 異常検知", "anomaly"),
        ("📈 銘柄 Explorer", "explorer"),
        ("🧪 シミュレーション", "simulation"),
        ("🔬 Backtest Lab", "backtest"),
        ("⚙️ Settings", "settings"),
    ]
    
    for label, page_key in nav_items:
        icon = label.split()[0]
        label_text = " ".join(label.split()[1:])
        
        active = st.session_state["current_page"] == page_key
        if sidebar_nav_button(label_text, page_key, icon, active):
            st.rerun()
    
    st.sidebar.divider()
    
    # Quick stats
    with st.sidebar.expander("📊 クイック stats"):
        st.markdown(
            """
        <div style="font-size: 0.85rem; color: #94a3b8;">
            <p>最終更新日：2026-04-02</p>
            <p>対象銘柄数：--</p>
            <p>アクティブシグナル：--</p>
        </div>
        """,
            unsafe_allow_html=True,
        )


def render_header():
    """Render page header with date picker"""
    col1, col2 = st.columns([3, 1])
    
    with col1:
        page_titles = {
            "dashboard": "🏠 Dashboard",
            "anomaly": "🤖 AI 異常検知",
            "explorer": "📈 銘柄 Explorer",
            "simulation": "🧪 シミュレーション",
            "backtest": "🔬 Backtest Lab",
            "settings": "⚙️ Settings",
        }
        
        title = page_titles.get(st.session_state["current_page"], "yukizou")
        st.markdown(
            f"""
        <div style="margin-bottom: 1.5rem;">
            <h1 style="color: #fafafa; margin: 0; font-size: 2rem;">{title}</h1>
        </div>
        """,
            unsafe_allow_html=True,
        )
    
    with col2:
        selected_date = st.date_input(
            "基準日",
            value=st.session_state["selected_date"],
            key="header_date_picker",
        )
        st.session_state["selected_date"] = selected_date


def render_dashboard():
    """Render the main dashboard overview page"""
    from src.views.dashboard import render_dashboard_view
    render_dashboard_view()


def render_anomaly():
    """Render AI anomaly detection view"""
    from src.views.anomaly import render_anomaly_view
    render_anomaly_view()


def render_explorer():
    """Render stock explorer view"""
    from src.views.explorer import render_explorer_view
    render_explorer_view()


def render_simulation():
    """Render simulation view"""
    from src.views.simulation import render_simulation_view
    render_simulation_view()


def render_backtest():
    """Render backtest lab view"""
    from src.views.backtest import render_backtest_view
    render_backtest_view()


def render_settings():
    """Render settings page"""
    from src.views.settings import render_settings_view
    render_settings_view()


def main():
    """Main application entry point"""
    # Initialize session state
    init_session_state()
    
    # Render sidebar
    render_sidebar()
    
    # Render main content area
    page = st.session_state["current_page"]
    
    # Header (except for settings page)
    if page != "settings":
        render_header()
    
    # Page routing
    if page == "dashboard":
        render_dashboard()
    elif page == "anomaly":
        render_anomaly()
    elif page == "explorer":
        render_explorer()
    elif page == "simulation":
        render_simulation()
    elif page == "backtest":
        render_backtest()
    elif page == "settings":
        render_settings()
    else:
        st.warning(f"Unknown page: {page}")


if __name__ == "__main__":
    main()
