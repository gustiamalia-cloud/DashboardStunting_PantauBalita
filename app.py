"""Aplikasi Utama Dashboard PantauBalita."""

from __future__ import annotations

import streamlit as st

from src.chatbot import render_sobat_pantau_launcher
from src.data_loader import compute_data_audit, load_stunting_data
from src.pages import (
    page1_ringkasan,
    page2_tren,
    page3_wilayah,
    page4_hubungan,
    page5_pemodelan,
    page6_tentang,
)
from src.ui_theme import (
    DASHBOARD_TOPBAR_BRAND_HTML,
    inject_global_styles,
    render_hero_banner,
    render_landing_page,
)

st.set_page_config(
    page_title="PantauBalita — Dashboard Visualisasi Data Stunting",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_global_styles()

PAGES = [
    ("ringkasan", "🏠 Ringkasan"),
    ("tren", "📈 Tren Tahunan"),
    ("wilayah", "🗺️ Wilayah"),
    ("hubungan", "🔗 Korelasi"),
    ("pemodelan", "🤖 Model & Cluster"),
    ("tentang", "ℹ️ Tentang Data"),
]


def main() -> None:
    df_all = load_stunting_data()

    # Halaman awal sebelum masuk ke dashboard
    if not st.session_state.get("intro_seen", False):
        audit = compute_data_audit(df_all)
        target_page = render_landing_page(audit)
        render_sobat_pantau_launcher(df_all, df_all)
        if target_page:
            st.session_state["intro_seen"] = True
            st.session_state["active_page"] = target_page
            st.rerun()
        return

    all_years = sorted(df_all["tahun"].unique().tolist())
    all_provinces = sorted(df_all["provinsi"].unique().tolist())
    selected_years = all_years
    selected_provinces = all_provinces
    df_filtered = df_all.copy()

    if "active_page" not in st.session_state:
        st.session_state["active_page"] = PAGES[0][0]

    # Top bar identitas Universitas Teknokrat Indonesia & PantauBalita (tanpa sidebar kiri)
    with st.container(key="dash_topbar"):
        top_left, top_right = st.columns([5.2, 1.15], vertical_alignment="center")
        with top_left:
            st.html(DASHBOARD_TOPBAR_BRAND_HTML)
        with top_right:
            if st.button("🏠 Halaman Awal", key="btn_replay_intro", width="stretch", help="Kembali ke halaman awal PantauBalita"):
                st.session_state["intro_seen"] = False
                st.rerun()

    # Banner Hero + Bar Navigasi Tab Atas yang Seragam
    render_hero_banner(len(selected_years), len(selected_provinces), len(df_filtered))

    with st.container(key="top_nav"):
        nav_cols = st.columns(len(PAGES), gap="small")
        active_key = st.session_state["active_page"]
        for col_nav, (page_key, page_label) in zip(nav_cols, PAGES):
            is_active = page_key == active_key
            if col_nav.button(
                page_label,
                key=f"nav_btn_{page_key}",
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                st.session_state["active_page"] = page_key
                st.rerun()

    active_page = st.session_state["active_page"]
    if active_page == "ringkasan":
        page1_ringkasan.render(df_all, df_filtered, selected_years, selected_provinces)
    elif active_page == "tren":
        page2_tren.render(df_all, df_filtered, selected_years, selected_provinces)
    elif active_page == "wilayah":
        page3_wilayah.render(df_all, df_filtered, selected_years, selected_provinces)
    elif active_page == "hubungan":
        page4_hubungan.render(df_all, df_filtered, selected_years, selected_provinces)
    elif active_page == "pemodelan":
        page5_pemodelan.render(df_all, df_filtered, selected_years, selected_provinces)
    elif active_page == "tentang":
        page6_tentang.render(df_all, df_filtered, selected_years, selected_provinces)

    # Ikon melayang Sobat Pantau di sudut kanan bawah
    render_sobat_pantau_launcher(df_all, df_filtered)


if __name__ == "__main__":
    main()
