"""
Design System & Theme Configuration
Centralized CSS and color palette for yukizou dashboard
"""

import streamlit as st


THEME = {
    "colors": {
        "primary": "#00c9a7",
        "primary_dark": "#00a88a",
        "background": "#0b0f19",
        "surface": "#161b28",
        "surface_elevated": "#1e293b",
        "border": "#2d3748",
        "text_primary": "#fafafa",
        "text_secondary": "#94a3b8",
        "text_muted": "#64748b",
        "bullish": "#00c853",
        "bearish": "#ff5252",
        "warning": "#ffb74d",
        "info": "#4fc3f7",
    },
    "spacing": {
        "xs": "0.5rem",
        "sm": "1rem",
        "md": "1.5rem",
        "lg": "2rem",
        "xl": "3rem",
    },
    "border_radius": {
        "sm": "6px",
        "md": "10px",
        "lg": "16px",
    },
    "typography": {
        "h1": "2rem",
        "h2": "1.5rem",
        "h3": "1.25rem",
        "h4": "1rem",
        "body": "0.9rem",
        "small": "0.8rem",
    },
}


def get_theme_colors():
    """Return theme colors for use in components"""
    return THEME["colors"]


def inject_css():
    """
    Inject global CSS styles for the dashboard.
    Includes dark mode, component styling, and layout utilities.
    """
    colors = THEME["colors"]
    spacing = THEME["spacing"]
    radius = THEME["border_radius"]

    st.markdown(
        f"""
    <style>
    /* =========================================
       BASE STYLES
       ========================================= */
    html, body, [data-testid="stApp"] {{
        background-color: {colors['background']};
        color: {colors['text_primary']};
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
    }}

    /* Main container padding */
    .block-container {{
        padding-top: {spacing['lg']} !important;
        padding-bottom: {spacing['md']} !important;
        max-width: 1400px !important;
    }}

    /* Remove default Streamlit footer */
    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    header {{visibility: hidden;}}

    /* =========================================
       TYPOGRAPHY
       ========================================= */
    h1, h2, h3, h4, h5, h6 {{
        color: {colors['text_primary']} !important;
        font-weight: 600 !important;
        margin-bottom: {spacing['sm']} !important;
    }}

    h1 {{ font-size: {THEME['typography']['h1']}; }}
    h2 {{ font-size: {THEME['typography']['h2']}; }}
    h3 {{ font-size: {THEME['typography']['h3']}; }}
    h4 {{ font-size: {THEME['typography']['h4']}; }}

    p, li, span, div {{
        color: {colors['text_secondary']};
    }}

    /* =========================================
       SIDEBAR
       ========================================= */
    [data-testid="stSidebar"] {{
        background-color: {colors['surface']};
        border-right: 1px solid {colors['border']};
    }}

    [data-testid="stSidebar"] * {{
        color: {colors['text_primary']} !important;
    }}

    [data-testid="stSidebar"] [data-testid="stButton"] {{
        background-color: transparent;
        border: 1px solid {colors['border']};
    }}

    [data-testid="stSidebar"] [data-testid="stButton"]:hover {{
        background-color: {colors['surface_elevated']};
        border-color: {colors['primary']};
    }}

    /* =========================================
       BUTTONS
       ========================================= */
    .stButton > button {{
        background-color: {colors['primary']};
        color: {colors['background']} !important;
        border: none;
        border-radius: {radius['sm']};
        padding: 0.5rem 1.5rem;
        font-weight: 600;
        transition: all 0.2s ease;
    }}

    .stButton > button:hover {{
        background-color: {colors['primary_dark']};
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(0, 201, 167, 0.3);
    }}

    .stButton > button:active {{
        transform: translateY(0);
    }}

    /* Secondary button style */
    [data-testid="stWidgetLabel"] + .stButton > button {{
        background-color: transparent;
        border: 1px solid {colors['border']};
        color: {colors['text_primary']} !important;
    }}

    /* =========================================
       METRIC CARDS
       ========================================= */
    [data-testid="stMetric"] {{
        background: linear-gradient(135deg, {colors['surface']} 0%, {colors['surface_elevated']} 100%);
        border: 1px solid {colors['border']};
        border-radius: {radius['md']};
        padding: 1.25rem !important;
        transition: all 0.2s ease;
    }}

    [data-testid="stMetric"]:hover {{
        border-color: {colors['primary']};
        box-shadow: 0 4px 20px rgba(0, 201, 167, 0.15);
    }}

    [data-testid="stMetricLabel"] {{
        color: {colors['text_secondary']} !important;
        font-size: 0.8rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }}

    [data-testid="stMetricValue"] {{
        color: {colors['text_primary']} !important;
        font-size: 1.75rem !important;
        font-weight: 700 !important;
    }}

    [data-testid="stMetricDelta"] {{
        font-size: 0.85rem !important;
        font-weight: 600 !important;
    }}

    [data-testid="stMetricDelta"] svg {{
        visibility: visible !important;
    }}

    /* =========================================
       CARDS & CONTAINERS
       ========================================= */
    .yukizou-card {{
        background-color: {colors['surface']};
        border: 1px solid {colors['border']};
        border-radius: {radius['md']};
        padding: {spacing['md']};
        margin-bottom: {spacing['md']};
        transition: all 0.2s ease;
    }}

    .yukizou-card:hover {{
        border-color: {colors['primary']};
        box-shadow: 0 4px 20px rgba(0, 201, 167, 0.1);
    }}

    .yukizou-card-header {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: {spacing['sm']};
        padding-bottom: {spacing['xs']};
        border-bottom: 1px solid {colors['border']};
    }}

    .yukizou-card-title {{
        color: {colors['text_primary']};
        font-size: {THEME['typography']['h4']};
        font-weight: 600;
        margin: 0;
    }}

    /* =========================================
       DATAFRAMES
       ========================================= */
    [data-testid="stDataFrame"] {{
        background-color: {colors['surface']};
        border: 1px solid {colors['border']};
        border-radius: {radius['sm']};
        overflow: hidden;
    }}

    [data-testid="stDataFrame"] thead tr {{
        background-color: {colors['surface_elevated']};
    }}

    [data-testid="stDataFrame"] th {{
        color: {colors['text_secondary']} !important;
        font-weight: 600;
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        border-bottom: 2px solid {colors['border']};
    }}

    [data-testid="stDataFrame"] td {{
        color: {colors['text_primary']} !important;
        border-bottom: 1px solid {colors['border']};
    }}

    [data-testid="stDataFrame"] tr:hover {{
        background-color: {colors['surface_elevated']};
    }}

    /* =========================================
       TABS
       ========================================= */
    [data-baseweb="tab-list"] {{
        background-color: {colors['surface']};
        border-radius: {radius['sm']};
        padding: 4px;
        gap: 2px;
    }}

    [data-baseweb="tab"] {{
        color: {colors['text_secondary']} !important;
        font-weight: 600;
        font-size: 0.85rem;
        padding: 0.75rem 1.25rem;
        border-radius: {radius['sm']};
        transition: all 0.2s ease;
    }}

    [data-baseweb="tab"]:hover {{
        background-color: {colors['surface_elevated']};
        color: {colors['text_primary']} !important;
    }}

    [aria-selected="true"][data-baseweb="tab"] {{
        color: {colors['text_primary']} !important;
        background-color: {colors['primary']};
        font-weight: 700;
    }}

    /* =========================================
       EXPANDER
       ========================================= */
    [data-testid="stExpander"] {{
        background-color: {colors['surface']};
        border: 1px solid {colors['border']};
        border-radius: {radius['sm']};
        margin-bottom: {spacing['sm']};
    }}

    [data-testid="stExpander"] summary {{
        color: {colors['text_primary']} !important;
        font-weight: 600;
    }}

    /* =========================================
       SELECT BOX & INPUTS
       ========================================= */
    [data-testid="stSelectbox"] [data-testid="stInput"],
    [data-testid="stDateInput"] [data-testid="stInput"],
    [data-testid="stNumberInput"] [data-testid="stInput"] {{
        background-color: {colors['surface']};
        border: 1px solid {colors['border']};
        color: {colors['text_primary']} !important;
        border-radius: {radius['sm']};
    }}

    [data-testid="stSelectbox"] [data-testid="stInput"]:focus,
    [data-testid="stDateInput"] [data-testid="stInput"]:focus {{
        border-color: {colors['primary']};
        box-shadow: 0 0 0 2px rgba(0, 201, 167, 0.2);
    }}

    label[data-testid="stWidgetLabel"] p {{
        color: {colors['text_secondary']} !important;
        font-size: 0.8rem;
        font-weight: 600;
        margin-bottom: -8px !important;
    }}

    /* =========================================
       ALERTS & INFO BOXES
       ========================================= */
    [data-testid="stInfo"], [data-testid="stWarning"], [data-testid="stError"], [data-testid="stSuccess"] {{
        border-radius: {radius['sm']};
        border-left: 4px solid;
    }}

    [data-testid="stInfo"] {{
        background-color: rgba(79, 195, 247, 0.1);
        border-left-color: {colors['info']};
    }}

    [data-testid="stWarning"] {{
        background-color: rgba(255, 183, 77, 0.1);
        border-left-color: {colors['warning']};
    }}

    [data-testid="stError"] {{
        background-color: rgba(255, 82, 82, 0.1);
        border-left-color: {colors['bearish']};
    }}

    [data-testid="stSuccess"] {{
        background-color: rgba(0, 200, 83, 0.1);
        border-left-color: {colors['bullish']};
    }}

    /* =========================================
       PROGRESS BAR
       ========================================= */
    [data-testid="stProgress"] {{
        background-color: {colors['surface']};
        border-radius: {radius['sm']};
    }}

    [data-testid="stProgress"] > div > div {{
        background-color: {colors['primary']};
    }}

    /* =========================================
       DIVIDER
       ========================================= */
    hr {{
        border-color: {colors['border']} !important;
        margin: {spacing['md']} 0;
    }}

    /* =========================================
       CUSTOM UTILITY CLASSES
       ========================================= */
    .text-primary {{ color: {colors['primary']} !important; }}
    .text-bullish {{ color: {colors['bullish']} !important; }}
    .text-bearish {{ color: {colors['bearish']} !important; }}
    .text-muted {{ color: {colors['text_muted']} !important; }}

    .bg-surface {{ background-color: {colors['surface']}; }}
    .bg-elevated {{ background-color: {colors['surface_elevated']}; }}

    .mb-sm {{ margin-bottom: {spacing['sm']} !important; }}
    .mb-md {{ margin-bottom: {spacing['md']} !important; }}
    .mb-lg {{ margin-bottom: {spacing['lg']} !important; }}

    .mt-sm {{ margin-top: {spacing['sm']} !important; }}
    .mt-md {{ margin-top: {spacing['md']} !important; }}

    /* Signal badges */
    .signal-badge {{
        display: inline-block;
        padding: 0.25rem 0.75rem;
        border-radius: {radius['sm']};
        font-size: 0.75rem;
        font-weight: 700;
        text-transform: uppercase;
    }}

    .signal-buy {{
        background-color: rgba(0, 200, 83, 0.2);
        color: {colors['bullish']};
    }}

    .signal-sell {{
        background-color: rgba(255, 82, 82, 0.2);
        color: {colors['bearish']};
    }}

    .signal-neutral {{
        background-color: rgba(148, 163, 184, 0.2);
        color: {colors['text_secondary']};
    }}
    </style>
    """,
        unsafe_allow_html=True,
    )
