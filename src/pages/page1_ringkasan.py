"""Halaman 1: Ringkasan Nasional."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.charts import (
    get_indicator_category_series,
    render_chart_filters,
    render_chart_with_story,
    render_insight_banner,
    render_thematic_map_section,
    style_plotly_figure,
)
from src.data_loader import (
    CATEGORY_COLORS,
    CATEGORY_ORDER,
    INDICATOR_COLS,
    INDICATOR_SHORT,
    classify_stunting_pct,
    format_pct_val,
)
from src.ui_theme import render_kpi_card


def _compute_kpi_values(
    df_filtered: pd.DataFrame,
    focus_year: int,
    col_pct: str,
) -> tuple[float, float | None]:
    curr = df_filtered[df_filtered["tahun"] == focus_year]
    prev = df_filtered[df_filtered["tahun"] == focus_year - 1]
    curr_val = float(curr[col_pct].mean())
    if prev.empty:
        return curr_val, None
    prev_val = float(prev[col_pct].mean())
    return curr_val, curr_val - prev_val


def render(df_all: pd.DataFrame, df_filtered: pd.DataFrame, selected_years: list[int], selected_provinces: list[str]) -> None:
    avail_years = sorted(df_filtered["tahun"].unique().tolist(), reverse=True)

    # Baris atas: Judul & Tahun Fokus di kiri, Insight Utama di kanan (seperti layout referensi)
    col_hdr_left, col_hdr_right = st.columns([1.05, 1.25])
    with col_hdr_left:
        st.subheader("Ringkasan Nasional Status Gizi Balita")
        if len(avail_years) > 1:
            focus_year = st.selectbox(
                "Tahun Fokus Ringkasan",
                options=avail_years,
                index=0,
                help="KPI dan komposisi wilayah di halaman ini menampilkan tahun fokus yang dipilih.",
            )
        else:
            focus_year = avail_years[0]
            st.caption(f"Tahun Fokus Ringkasan: **{focus_year}**")

    df_year = df_filtered[df_filtered["tahun"] == focus_year].copy()

    # Insight utama otomatis dari data terfilter pada tahun fokus
    mean_stunt = float(df_year["stunting_pct"].mean())
    n_prov = df_year["provinsi"].nunique()
    if n_prov > 1:
        prov_means = df_year.groupby("provinsi", observed=True)["stunting_pct"].mean().sort_values(ascending=False)
        top_prov, top_val = prov_means.index[0], float(prov_means.iloc[0])
        low_prov, low_val = prov_means.index[-1], float(prov_means.iloc[-1])
        insight = (
            f"Pada {focus_year}, rata-rata stunting tercatat {format_pct_val(mean_stunt)}, "
            f"tertinggi di Provinsi {top_prov} ({format_pct_val(top_val)}) dan terendah di {low_prov} ({format_pct_val(low_val)})."
        )
    else:
        prov_name = df_year["provinsi"].iloc[0]
        top_row = df_year.sort_values("stunting_pct", ascending=False).iloc[0]
        low_row = df_year.sort_values("stunting_pct", ascending=True).iloc[0]
        insight = (
            f"Pada {focus_year} di Provinsi {prov_name}, rata-rata stunting tercatat {format_pct_val(mean_stunt)}, "
            f"tertinggi di {top_row['kabupaten_kota']} ({format_pct_val(top_row['stunting_pct'])}) "
            f"dan terendah di {low_row['kabupaten_kota']} ({format_pct_val(low_row['stunting_pct'])})."
        )

    with col_hdr_right:
        render_insight_banner(insight)

    # 4 Kartu KPI Kustom Berwarna dengan Ikon Minimalis
    kpis = [
        ("stunting_pct", "Rata-rata Stunting", "#9F3A4B", "stunting"),
        ("underweight_pct", "Rata-rata Underweight", "#0F766E", "underweight"),
        ("wasting_pct", "Rata-rata Wasting", "#B45309", "wasting"),
        ("overweight_pct", "Rata-rata Overweight", "#6D28D9", "overweight"),
    ]
    cols = st.columns(4)
    for col_ui, (col_name, label, accent, icon_key) in zip(cols, kpis):
        val, diff = _compute_kpi_values(df_filtered, focus_year, col_name)
        with col_ui:
            render_kpi_card(
                title=label,
                value_str=format_pct_val(val),
                diff=diff,
                prev_year=focus_year - 1,
                accent_color=accent,
                icon_key=icon_key,
            )

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # Baris Grafik: Pie/Donut Chart + Bar Chart Kab/Kota Tertinggi & Terendah
    col_left, col_right = st.columns([1, 1.15])

    with col_left:
        if "p1_donut_mode" not in st.session_state:
            st.session_state["p1_donut_mode"] = False

        c_btn, c_flt = st.columns([0.9, 1.35])
        with c_btn:
            btn_label = (
                "Beralih ke Pie Chart"
                if st.session_state["p1_donut_mode"]
                else "Beralih ke Donut Chart"
            )
            if st.button(btn_label, key="toggle_pie_donut", width="stretch"):
                st.session_state["p1_donut_mode"] = not st.session_state["p1_donut_mode"]
        with c_flt:
            df_pie, pie_years, _, ind_pie = render_chart_filters(
                df_all=df_all,
                df_default=df_year,
                key_prefix="p1_pie_flt",
                single_year=True,
                default_year=focus_year,
                default_indicator="stunting",
            )

        is_donut = st.session_state["p1_donut_mode"]
        chart_type_name = "Donut Chart" if is_donut else "Pie Chart"
        pie_year = pie_years[0]
        ind_pie_name = INDICATOR_SHORT[str(ind_pie)]

        if df_pie.empty:
            st.info("Tidak ada data untuk kombinasi filter Pie/Donut Chart ini.")
        else:
            pie_cats = get_indicator_category_series(df_pie, str(ind_pie))
            cat_counts = (
                pie_cats.value_counts()
                .reindex(CATEGORY_ORDER, fill_value=0)
                .reset_index()
            )
            cat_counts.columns = ["Kategori", "Jumlah Wilayah"]
            total_regions = int(cat_counts["Jumlah Wilayah"].sum())

            fig_pie = px.pie(
                cat_counts,
                names="Kategori",
                values="Jumlah Wilayah",
                color="Kategori",
                color_discrete_map=CATEGORY_COLORS,
                category_orders={"Kategori": CATEGORY_ORDER},
                hole=0.45 if is_donut else 0.0,
            )
            fig_pie.update_traces(
                textposition="inside",
                textinfo="percent+label",
                hovertemplate="<b>%{label}</b><br>Jumlah Wilayah: %{value} kab/kota<br>Proporsi: %{percent}<extra></extra>",
                sort=False,
            )
            style_plotly_figure(
                fig_pie,
                title=f"{chart_type_name}: Komposisi {ind_pie_name} per Kategori ({pie_year})",
                height=440,
                show_legend=True,
            )

            def explain_pie() -> str:
                dominant = cat_counts.sort_values("Jumlah Wilayah", ascending=False).iloc[0]
                high_risk = int(
                    cat_counts[cat_counts["Kategori"].isin(["Tinggi", "Sangat Tinggi"])]["Jumlah Wilayah"].sum()
                )
                low_risk = int(
                    cat_counts[cat_counts["Kategori"] == "Rendah"]["Jumlah Wilayah"].sum()
                )
                high_share = (high_risk / total_regions * 100.0) if total_regions else 0.0
                return (
                    f"Dari {total_regions} kabupaten/kota pada {pie_year} untuk indikator {ind_pie_name}, kategori terbanyak adalah "
                    f"{dominant['Kategori']} sebanyak {int(dominant['Jumlah Wilayah'])} wilayah. "
                    f"Sebanyak {high_risk} wilayah ({format_pct_val(high_share)}) berada pada kategori Tinggi atau Sangat Tinggi (>= 20%), "
                    f"sedangkan kategori Rendah (< 10%) berjumlah {low_risk} wilayah."
                )

            render_chart_with_story(
                fig_pie,
                why_text=(
                    f"{chart_type_name} efektif untuk menampilkan proporsi bagian-terhadap-keseluruhan "
                    "dari 4 kategori tingkat prevalensi pada satu tahun fokus."
                ),
                explain_fn=explain_pie,
                button_key="p1_pie",
            )

    with col_right:
        c_lbl, c_flt_r = st.columns([0.95, 1.35])
        with c_lbl:
            st.html(
                "<div style='min-height:38px;display:flex;align-items:center;'>"
                "<span style='background:rgba(255,255,255,0.88);border:1px solid #F0D6DC;border-radius:999px;"
                "padding:5px 12px;font-size:12px;font-weight:700;color:#7B1B36;'>"
                "📊 5 Tertinggi &amp; 5 Terendah</span></div>"
            )
        with c_flt_r:
            df_ext, ext_years, _, ind_ext = render_chart_filters(
                df_all=df_all,
                df_default=df_year,
                key_prefix="p1_ext_flt",
                single_year=True,
                default_year=focus_year,
                default_indicator="stunting",
            )

        ext_year = ext_years[0]
        ext_col = f"{ind_ext}_pct"
        ext_name = INDICATOR_SHORT[str(ind_ext)]

        if df_ext.empty:
            st.info("Tidak ada data untuk kombinasi filter Bar Chart ekstrem ini.")
        else:
            df_ext = df_ext.copy()
            df_ext["_cat_ext"] = get_indicator_category_series(df_ext, str(ind_ext))
            sorted_kab = df_ext.sort_values(ext_col, ascending=False)
            top_5 = sorted_kab.head(5).copy()
            low_5 = sorted_kab.tail(5).copy()

            extreme_df = pd.concat([top_5, low_5], ignore_index=True).drop_duplicates(subset=["id_wilayah"])
            extreme_df["label_wilayah"] = extreme_df["kabupaten_kota"] + " (" + extreme_df["provinsi"] + ")"
            extreme_df = extreme_df.sort_values(ext_col, ascending=True)

            fig_ext = go.Figure()
            for cat in CATEGORY_ORDER:
                sub = extreme_df[extreme_df["_cat_ext"] == cat]
                if sub.empty:
                    continue
                fig_ext.add_trace(
                    go.Bar(
                        x=sub[ext_col],
                        y=sub["label_wilayah"],
                        orientation="h",
                        name=cat,
                        marker_color=CATEGORY_COLORS[cat],
                        customdata=sub[["provinsi", "stunting_pct", "underweight_pct", "wasting_pct"]],
                        hovertemplate=(
                            "<b>%{y}</b><br>"
                            + ext_name
                            + ": %{x:.1f}%<br>"
                            "Stunting: %{customdata[1]:.1f}% · Underweight: %{customdata[2]:.1f}%<br>"
                            "Wasting: %{customdata[3]:.1f}%<extra></extra>"
                        ),
                    )
                )
            fig_ext.update_layout(
                barmode="stack",
                yaxis=dict(categoryorder="array", categoryarray=extreme_df["label_wilayah"].tolist()),
            )
            style_plotly_figure(
                fig_ext,
                title=f"Bar Chart: Kabupaten/Kota {ext_name} Tertinggi & Terendah ({ext_year})",
                x_title=f"Prevalensi {ext_name} (%)",
                y_title="Kabupaten / Kota",
                height=440,
                show_legend=True,
            )

            def explain_ext() -> str:
                hi = sorted_kab.iloc[0]
                lo = sorted_kab.iloc[-1]
                gap = float(hi[ext_col] - lo[ext_col])
                return (
                    f"Pada {ext_year}, prevalensi {ext_name.lower()} tertinggi berada di "
                    f"{hi['kabupaten_kota']} ({hi['provinsi']}) sebesar {format_pct_val(hi[ext_col])}, "
                    f"sedangkan yang terendah berada di {lo['kabupaten_kota']} ({lo['provinsi']}) sebesar {format_pct_val(lo[ext_col])}. "
                    f"Selisih kesenjangan antara wilayah tertinggi dan terendah mencapai {format_pct_val(gap)}."
                )

            render_chart_with_story(
                fig_ext,
                why_text=(
                    "Bar chart horizontal dipilih karena mempermudah perbandingan panjang batang antar wilayah ekstrem "
                    "sekaligus menjaga label nama kabupaten/kota tetap terbaca utuh."
                ),
                explain_fn=explain_ext,
                button_key="p1_extremes",
            )

    # Peta Tematik Indonesia pada Halaman Ringkasan
    st.divider()
    prov_map_df = (
        df_year.groupby("provinsi", as_index=False)
        .agg(
            stunting_pct=("stunting_pct", "mean"),
            underweight_pct=("underweight_pct", "mean"),
            wasting_pct=("wasting_pct", "mean"),
            overweight_pct=("overweight_pct", "mean"),
            jumlah_kab=("id_wilayah", "nunique"),
        )
    )
    prov_map_df["kategori"] = pd.Categorical(
        prov_map_df["stunting_pct"].apply(classify_stunting_pct),
        categories=CATEGORY_ORDER,
        ordered=True,
    )
    render_thematic_map_section(
        prov_df=prov_map_df,
        scope_label=f"Tahun {focus_year}",
        key_prefix="p1",
        indicator_cols=INDICATOR_COLS,
        indicator_short=INDICATOR_SHORT,
        heading="Peta Tematik Sebaran Gizi Balita",
        height=460,
        df_all=df_all,
        df_default=df_year,
        default_year=focus_year,
    )
