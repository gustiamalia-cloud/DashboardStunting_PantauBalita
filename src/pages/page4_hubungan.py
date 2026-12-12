"""Halaman 4: Hubungan Antar Indikator."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import gaussian_kde

from src.charts import (
    format_scope_years,
    get_indicator_category_series,
    render_chart_filters,
    render_chart_with_story,
    render_insight_banner,
    style_plotly_figure,
)
from src.data_loader import (
    CATEGORY_COLORS,
    CATEGORY_ORDER,
    INDICATOR_COLS,
    INDICATOR_LABELS,
    INDICATOR_SHORT,
    NEUTRAL_PRIMARY,
    NEUTRAL_SECONDARY,
    format_pct_val,
)


def render(df_all: pd.DataFrame, df_filtered: pd.DataFrame, selected_years: list[int], selected_provinces: list[str]) -> None:
    st.header("Sebaran dan Hubungan Antar Indikator Gizi")

    pct_cols = [f"{c}_pct" for c in INDICATOR_COLS]
    corr_matrix = df_filtered[pct_cols].corr()
    corr_stunting = corr_matrix["stunting_pct"].drop("stunting_pct")
    strongest_col = corr_stunting.abs().idxmax()
    strongest_r = float(corr_stunting[strongest_col])
    strongest_name = INDICATOR_SHORT[strongest_col.replace("_pct", "")]

    med_stunt = float(df_filtered["stunting_pct"].median())
    mean_stunt = float(df_filtered["stunting_pct"].mean())
    insight = (
        f"Pada data terfilter ({len(df_filtered):,} pengamatan), sebaran stunting memiliki rata-rata {format_pct_val(mean_stunt)} "
        f"(median {format_pct_val(med_stunt)}), dan indikator yang paling berkorelasi dengan stunting adalah "
        f"{strongest_name} (r = {strongest_r:+.2f}).".replace(".", ",", 1)
    )
    render_insight_banner(insight)

    # Baris 1: Histogram + KDE dan Heatmap Korelasi
    col1, col2 = st.columns([1.05, 1])

    with col1:
        df_hist_src, hist_years, _, hist_ind = render_chart_filters(
            df_all=df_all,
            df_default=df_filtered,
            key_prefix="p4_hist_flt",
            default_indicator="stunting",
        )
        hist_col = f"{hist_ind}_pct"
        hist_ind_name = INDICATOR_SHORT[str(hist_ind)]
        vals = df_hist_src[hist_col].dropna().to_numpy()

        if len(vals) == 0:
            st.info("Tidak ada data untuk kombinasi filter Histogram ini.")
        else:
            fig_hist = go.Figure()
            fig_hist.add_trace(
                go.Histogram(
                    x=vals,
                    nbinsx=30,
                    histnorm="probability density",
                    name="Histogram Sebaran",
                    marker_color=NEUTRAL_SECONDARY,
                    opacity=0.72,
                    hovertemplate=f"Rentang {hist_ind_name}: %{{x:.1f}}%<br>Kepadatan: %{{y:.4f}}<extra></extra>",
                )
            )
            if len(vals) >= 3 and np.std(vals) > 0:
                kde = gaussian_kde(vals)
                x_grid = np.linspace(float(vals.min()), float(vals.max()), 250)
                y_kde = kde(x_grid)
                fig_hist.add_trace(
                    go.Scatter(
                        x=x_grid,
                        y=y_kde,
                        mode="lines",
                        name="Kurva Density (KDE)",
                        line=dict(color="#7B2434", width=3),
                        hovertemplate=f"{hist_ind_name}: %{{x:.1f}}%<br>Kepadatan KDE: %{{y:.4f}}<extra></extra>",
                    )
                )
            for thresh, lbl, col_line in [
                (10, "10% (Sedang)", "#EAB308"),
                (20, "20% (Tinggi)", "#F97316"),
                (30, "30% (Sangat Tinggi)", "#DC2626"),
            ]:
                fig_hist.add_vline(
                    x=thresh,
                    line_dash="dash",
                    line_color=col_line,
                    annotation_text=lbl,
                    annotation_position="top right",
                )
            style_plotly_figure(
                fig_hist,
                title=f"Histogram & KDE: Sebaran {hist_ind_name} ({format_scope_years(hist_years)})",
                x_title=f"Prevalensi {hist_ind_name} (%)",
                y_title="Kepadatan Probabilitas (Density)",
                height=440,
                show_legend=True,
            )

            def explain_hist() -> str:
                q25, q50, q75 = np.percentile(vals, [25, 50, 75])
                pct_high = float((vals >= 20.0).mean() * 100.0)
                return (
                    f"Sebaran nilai {hist_ind_name.lower()} terpusat di sekitar median {format_pct_val(q50)} dengan separuh pengamatan berada "
                    f"pada rentang antarkuartil {format_pct_val(q25)} hingga {format_pct_val(q75)}. "
                    f"Sebanyak {format_pct_val(pct_high)} dari {len(vals):,} pengamatan melewati ambang 20%."
                )

            render_chart_with_story(
                fig_hist,
                why_text=(
                    "Histogram dengan kurva density (KDE) menampilkan bentuk distribusi data numerik kontinu (puncak, kemiringan, "
                    "dan sebaran nilai terhadap ambang WHO)."
                ),
                explain_fn=explain_hist,
                button_key="p4_hist",
            )

    with col2:
        df_corr_src, corr_years, _, corr_inds_raw = render_chart_filters(
            df_all=df_all,
            df_default=df_filtered,
            key_prefix="p4_corr_flt",
            multi_indicator=True,
            default_multi_indicators=INDICATOR_COLS,
            indicator_label="Indikator dalam Matriks",
        )
        corr_inds = list(corr_inds_raw) if isinstance(corr_inds_raw, list) else INDICATOR_COLS
        if df_corr_src.empty or len(corr_inds) < 2:
            st.info("Pilih minimal 2 indikator serta tahun/wilayah yang memiliki data untuk menampilkan Heatmap Korelasi.")
        else:
            corr_pct_cols = [f"{c}_pct" for c in corr_inds]
            local_corr = df_corr_src[corr_pct_cols].corr()
            short_names = [INDICATOR_SHORT[c] for c in corr_inds]
            z_vals = local_corr.values
            text_vals = [[f"{v:.2f}" for v in row] for row in z_vals]

            fig_corr = go.Figure(
                data=go.Heatmap(
                    z=z_vals,
                    x=short_names,
                    y=short_names,
                    zmin=-1,
                    zmax=1,
                    colorscale="RdBu_r",
                    text=text_vals,
                    texttemplate="%{text}",
                    textfont=dict(size=12),
                    colorbar=dict(title="Korelasi (r)"),
                    hovertemplate="<b>%{y} vs %{x}</b><br>Korelasi Pearson (r): %{z:.3f}<extra></extra>",
                )
            )
            fig_corr.update_yaxes(autorange="reversed")
            style_plotly_figure(
                fig_corr,
                title=f"Heatmap Korelasi: Hubungan Antar Indikator ({format_scope_years(corr_years)})",
                x_title="Indikator",
                y_title="Indikator",
                height=440,
                show_legend=False,
            )

            def explain_corr() -> str:
                if "stunting_pct" in local_corr.columns and len(corr_inds) > 1:
                    s_corr = local_corr["stunting_pct"].drop("stunting_pct")
                    top_c = s_corr.abs().idxmax()
                    top_n = INDICATOR_SHORT[top_c.replace("_pct", "")]
                    return (
                        f"Pada {len(df_corr_src):,} pengamatan ({format_scope_years(corr_years)}), korelasi terkuat terhadap stunting "
                        f"dimiliki oleh {top_n} (r = {float(s_corr[top_c]):.2f})."
                    )
                return (
                    f"Matriks korelasi menampilkan hubungan linear antara {len(corr_inds)} indikator terpilih "
                    f"pada {len(df_corr_src):,} pengamatan ({format_scope_years(corr_years)})."
                )

            render_chart_with_story(
                fig_corr,
                why_text=(
                    "Heatmap korelasi merangkum kekuatan dan arah hubungan linear antar semua pasangan indikator sekaligus "
                    "dalam satu matriks angka dan warna."
                ),
                explain_fn=explain_corr,
                button_key="p4_corr",
            )

    st.divider()

    # Baris 2: Scatter Plot Dua Indikator Pilihan
    st.subheader("Eksplorasi Scatter Plot Dua Indikator")
    col_sf, col_x, col_y = st.columns([1.15, 1, 1])
    with col_sf:
        df_scat_src, scat_years, _, scat_color_ind = render_chart_filters(
            df_all=df_all,
            df_default=df_filtered,
            key_prefix="p4_scat_flt",
            default_indicator="stunting",
            indicator_label="Indikator Pewarnaan Kategori",
        )
    with col_x:
        ind_x = st.selectbox(
            "Pilih Indikator Sumbu X",
            options=INDICATOR_COLS,
            format_func=lambda c: INDICATOR_LABELS[c],
            index=1,  # Default: underweight
        )
    with col_y:
        ind_y = st.selectbox(
            "Pilih Indikator Sumbu Y",
            options=INDICATOR_COLS,
            format_func=lambda c: INDICATOR_LABELS[c],
            index=0,  # Default: stunting
        )

    if df_scat_src.empty:
        st.info("Tidak ada data untuk kombinasi filter Scatter Plot saat ini.")
        return

    x_col = f"{ind_x}_pct"
    y_col = f"{ind_y}_pct"
    r_xy = float(df_scat_src[x_col].corr(df_scat_src[y_col])) if len(df_scat_src) > 1 else 0.0
    df_scat_plot = df_scat_src.copy()
    df_scat_plot["_kat_warna"] = get_indicator_category_series(df_scat_plot, str(scat_color_ind))
    color_lbl = f"Kategori {INDICATOR_SHORT[str(scat_color_ind)]}"

    fig_scatter = px.scatter(
        df_scat_plot,
        x=x_col,
        y=y_col,
        color="_kat_warna",
        color_discrete_map=CATEGORY_COLORS,
        category_orders={"_kat_warna": CATEGORY_ORDER},
        opacity=0.65,
        hover_data={
            "kabupaten_kota": True,
            "provinsi": True,
            "tahun": True,
            x_col: ":.1f",
            y_col: ":.1f",
            "_kat_warna": True,
        },
        labels={
            x_col: f"{INDICATOR_SHORT[ind_x]} (%)",
            y_col: f"{INDICATOR_SHORT[ind_y]} (%)",
            "_kat_warna": color_lbl,
            "kabupaten_kota": "Kabupaten/Kota",
            "provinsi": "Provinsi",
            "tahun": "Tahun",
        },
    )
    style_plotly_figure(
        fig_scatter,
        title=f"Scatter Plot: {INDICATOR_SHORT[ind_x]} vs {INDICATOR_SHORT[ind_y]} ({format_scope_years(scat_years)}, r = {r_xy:.2f})",
        x_title=f"{INDICATOR_SHORT[ind_x]} (%)",
        y_title=f"{INDICATOR_SHORT[ind_y]} (%)",
        height=470,
        show_legend=True,
    )

    def explain_scatter() -> str:
        arah = "searah (positif)" if r_xy > 0.1 else ("berlawanan arah (negatif)" if r_xy < -0.1 else "sangat lemah")
        return (
            f"Scatter plot antara {INDICATOR_SHORT[ind_x]} dan {INDICATOR_SHORT[ind_y]} menunjukkan pola hubungan {arah} "
            f"dengan koefisien korelasi r = {r_xy:.2f} pada {len(df_scat_plot):,} pengamatan ({format_scope_years(scat_years)})."
        )

    render_chart_with_story(
        fig_scatter,
        why_text=(
            "Scatter plot menampilkan sebaran titik pengamatan individu untuk melihat pola hubungan, kerapatan, "
            "dan pengelompokan kategori kerawanan antara dua variabel numerik."
        ),
        explain_fn=explain_scatter,
        button_key="p4_scatter",
    )

