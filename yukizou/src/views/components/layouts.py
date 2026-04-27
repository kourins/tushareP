"""
Layout Components
Page layouts, grids, and structural components
"""

import streamlit as st
from typing import Optional, List, Union
from contextlib import contextmanager


@contextmanager
def page_container():
    """
    Context manager for a full-width page container.
    
    Usage:
        with page_container():
            st.write("Content here")
    """
    with st.container():
        st.markdown(
            """
        <style>
        .page-container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 0 1rem;
        }
        </style>
        <div class="page-container">
        """,
            unsafe_allow_html=True,
        )
        yield
        st.markdown("</div>", unsafe_allow_html=True)


@contextmanager
def card_grid(cols: int = 3, gap: str = "medium"):
    """
    Context manager for a grid of cards.
    
    Args:
        cols: Number of columns
        gap: Gap between cards ("small", "medium", "large")
    
    Usage:
        with card_grid(cols=3):
            render_kpi_card(...)
            render_kpi_card(...)
    """
    columns = st.columns(cols, gap=gap)
    for col in columns:
        with col:
            yield


def section_header(
    title: str,
    subtitle: Optional[str] = None,
    icon: str = "📊",
    show_divider: bool = True,
) -> None:
    """
    Render a styled section header.
    
    Args:
        title: Main title
        subtitle: Optional subtitle
        icon: Emoji icon
        show_divider: Whether to show a divider below
    """
    st.markdown(
        f"""
    <div style="margin: 1.5rem 0 1rem 0;">
        <h2 style="color: #fafafa; margin: 0; display: flex; align-items: center; gap: 0.5rem;">
            {icon} {title}
        </h2>
        {f'<p style="color: #94a3b8; margin: 0.5rem 0 0 0; font-size: 0.95rem;">{subtitle}</p>' if subtitle else ''}
    </div>
    """,
        unsafe_allow_html=True,
    )
    
    if show_divider:
        st.divider()


def subsection_header(
    title: str,
    icon: str = "📌",
    show_divider: bool = False,
) -> None:
    """
    Render a styled subsection header.
    
    Args:
        title: Subsection title
        icon: Emoji icon
        show_divider: Whether to show a divider below
    """
    st.markdown(
        f"""
    <h3 style="color: #fafafa; margin: 1.25rem 0 0.75rem 0; display: flex; align-items: center; gap: 0.5rem;">
        {icon} {title}
    </h3>
    """,
        unsafe_allow_html=True,
    )
    
    if show_divider:
        st.divider()


def render_card(
    title: str,
    content: str,
    icon: str = "📦",
) -> None:
    """
    Render a simple content card.
    
    Args:
        title: Card title
        content: Card content (supports Markdown/HTML)
        icon: Emoji icon
    """
    st.markdown(
        f"""
    <div class="yukizou-card">
        <div class="yukizou-card-header">
            <h4 class="yukizou-card-title">{icon} {title}</h4>
        </div>
        <div style="color: #e2e8f0; line-height: 1.6;">
        {content}
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )


def render_empty_state(
    title: str,
    message: str,
    icon: str = "📭",
    action_label: Optional[str] = None,
    action_callback: Optional[callable] = None,
) -> None:
    """
    Render an empty state message.
    
    Args:
        title: Empty state title
        message: Descriptive message
        icon: Emoji icon
        action_label: Optional action button label
        action_callback: Optional callback for action button
    """
    st.markdown(
        f"""
    <div style="
        text-align: center;
        padding: 3rem 1rem;
        background-color: #161b28;
        border: 1px dashed #2d3748;
        border-radius: 10px;
        margin: 2rem 0;
    ">
        <div style="font-size: 3rem; margin-bottom: 1rem;">{icon}</div>
        <h3 style="color: #fafafa; margin: 0 0 0.5rem 0;">{title}</h3>
        <p style="color: #94a3b8; margin: 0;">{message}</p>
    </div>
    """,
        unsafe_allow_html=True,
    )
    
    if action_label and action_callback:
        col = st.columns(1)
        with col[0]:
            if st.button(action_label, use_container_width=True):
                action_callback()


def render_loading_state(
    message: str = "読み込み中...",
) -> None:
    """
    Render a loading state with spinner.
    
    Args:
        message: Loading message
    """
    with st.spinner(message):
        st.empty()


def render_error_state(
    title: str,
    message: str,
    icon: str = "❌",
) -> None:
    """
    Render an error state message.
    
    Args:
        title: Error title
        message: Error description
        icon: Emoji icon
    """
    st.markdown(
        f"""
    <div style="
        text-align: center;
        padding: 2rem 1rem;
        background-color: rgba(255, 82, 82, 0.1);
        border: 1px solid #ff5252;
        border-radius: 10px;
        margin: 2rem 0;
    ">
        <div style="font-size: 2.5rem; margin-bottom: 1rem;">{icon}</div>
        <h3 style="color: #ff5252; margin: 0 0 0.5rem 0;">{title}</h3>
        <p style="color: #e2e8f0; margin: 0;">{message}</p>
    </div>
    """,
        unsafe_allow_html=True,
    )


def render_tab_container(
    tab_names: List[str],
    icons: Optional[List[str]] = None,
) -> list:
    """
    Render a styled tab container.
    
    Args:
        tab_names: List of tab names
        icons: Optional list of emoji icons for each tab
    
    Returns:
        List of tab objects
    """
    if icons:
        tab_labels = [f"{icon} {name}" for icon, name in zip(icons, tab_names)]
    else:
        tab_labels = tab_names
    
    return st.tabs(tab_labels)


def sidebar_section(
    title: str,
    icon: str = "📁",
) -> None:
    """
    Render a section header in the sidebar.
    
    Args:
        title: Section title
        icon: Emoji icon
    """
    st.sidebar.markdown(
        f"""
    <div style="
        color: #00c9a7;
        font-weight: 700;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin: 1.5rem 0 0.5rem 0;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    ">
        {icon} {title}
    </div>
    """,
        unsafe_allow_html=True,
    )


def sidebar_nav_button(
    label: str,
    page_key: str,
    icon: str = "📄",
    active: bool = False,
) -> bool:
    """
    Render a navigation button in the sidebar.
    
    Args:
        label: Button label
        page_key: Session state key for the page
        icon: Emoji icon
        active: Whether this button is currently active
    
    Returns:
        True if button was clicked
    """
    button_type = "primary" if active else "secondary"
    
    clicked = st.sidebar.button(
        f"{icon} {label}",
        key=f"nav_{page_key}",
        use_container_width=True,
        type=button_type,
    )
    
    if clicked:
        st.session_state["current_page"] = page_key
    
    return clicked
