"""Halaman 2: Tren Antar Tahun."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.charts import (
    format_scope_years,
    render_chart_filters,
    render_chart_with_story,
    render_insight_banner,
    style_plotly_figure,
)
from src.data_loader import (
    INDICATOR_COLS,
    INDICATOR_LABELS,
    INDICATOR_SHORT,
    NEUTRAL_ACCENT,
    NEUTRAL_PRIMARY,
    format_pct_val,
)


def render(df_all: pd.DataFrame, df_filtered: pd.DataFrame, selected_years: list[int], selected_provinces: list[str]) -> None:
    st.header("Tren Indikator Gizi Balita Antar Tahun")

    col_ctrl1, col_ctrl2 = st.columns([1.2, 1])
    with col_ctrl1:
        indikator = st.selectbox(
            "Pilih Indikator",
            options=INDICATOR_COLS,
            format_func=lambda c: INDICATOR_LABELS[c],
            index=0,
        )
    with col_ctrl2:
        mode_garis = st.radio(
            "Tampilan Grafik Garis",
            options=["Rata-rata Wilayah Terfilter", "Bandingkan Per Provinsi"],
            horizontal=True,
        )

    col_pct = f"{indikator}_pct"
    ind_name = INDICATOR_SHORT[indikator]

    yearly_agg = (
        df_filtered.groupby("tahun", observed=True)[col_pct]
        .mean()
        .reset_index()
        .sort_values("tahun")
    )

    # Insight utama otomatis
    if len(yearly_agg) >= 2:
        first_yr, first_val = int(yearly_agg.iloc[0]["tahun"]), float(yearly_agg.iloc[0][col_pct])
        last_yr, last_val = int(yearly_agg.iloc[-1]["tahun"]), float(yearly_agg.iloc[-1][col_pct])
        diff = last_val - first_val
        arah = "turun" if diff < 0 else ("naik" if diff > 0 else "stabil")
        peak_row = yearly_agg.sort_values(col_pct, ascending=False).iloc[0]
        insight = (
            f"Selama periode {first_yr}–{last_yr}, rata-rata {ind_name.lower()} {arah} sebesar "
            f"{abs(diff):.1f} poin persentase (dari {format_pct_val(first_val)} menjadi {format_pct_val(last_val)}), "
            f"dengan puncak tertinggi pada tahun {int(peak_row['tahun'])} ({format_pct_val(peak_row[col_pct])}).".replace(".", ",", 1)
        )
    else:
        only_yr = int(yearly_agg.iloc[0]["tahun"])
        only_val = float(yearly_agg.iloc[0][col_pct])
        insight = (
            f"Pada tahun {only_yr}, rata-rata {ind_name.lower()} di wilayah terpilih tercatat {format_pct_val(only_val)} "
            "(pilih lebih dari satu tahun di sidebar untuk melihat tren)."
        )
    render_insight_banner(insight)

    # Grafik 1: Grafik Garis (Line Chart)
    df_line_src, line_years, _, line_ind = render_chart_filters(
        df_all=df_all,
        df_default=df_filtered,
        key_prefix="p2_line_flt",
        default_indicator=indikator,
    )
    line_col_pct = f"{line_ind}_pct"
    line_ind_name = INDICATOR_SHORT[str(line_ind)]

    if df_line_src.empty:
        st.info("Tidak ada data untuk kombinasi filter grafik garis saat ini.")
    elif mode_garis == "Rata-rata Wilayah Terfilter":
        line_yearly = (
            df_line_src.groupby("tahun", observed=True)[line_col_pct]
            .mean()
            .reset_index()
            .sort_values("tahun")
        )
        fig_line = go.Figure()
        fig_line.add_trace(
            go.Scatter(
                x=line_yearly["tahun"],
                y=line_yearly[line_col_pct],
                mode="lines+markers",
                name=f"Rata-rata {line_ind_name}",
                line=dict(color=NEUTRAL_ACCENT, width=3),
                marker=dict(size=8, color=NEUTRAL_PRIMARY),
                hovertemplate="<b>Tahun %{x}</b><br>Rata-rata " + line_ind_name + ": %{y:.2f}%<extra></extra>",
            )
        )
        fig_line.update_xaxes(dtick=1)
        style_plotly_figure(
            fig_line,
            title=f"Grafik Garis (Kurva): Tren Rata-rata {line_ind_name} ({format_scope_years(line_years)})",
            x_title="Tahun",
            y_title=f"Prevalensi {line_ind_name} (%)",
            height=420,
            show_legend=False,
        )

        def explain_line() -> str:
            if len(line_yearly) < 2:
                return f"Hanya satu tahun ({int(line_yearly.iloc[0]['tahun'])}) yang dipilih dengan nilai rata-rata {format_pct_val(line_yearly.iloc[0][line_col_pct])}."
            hi = line_yearly.sort_values(line_col_pct, ascending=False).iloc[0]
            lo = line_yearly.sort_values(line_col_pct, ascending=True).iloc[0]
            start_v = float(line_yearly.iloc[0][line_col_pct])
            end_v = float(line_yearly.iloc[-1][line_col_pct])
            return (
                f"Rata-rata {line_ind_name.lower()} bergerak dari {format_pct_val(start_v)} pada {int(line_yearly.iloc[0]['tahun'])} "
                f"menjadi {format_pct_val(end_v)} pada {int(line_yearly.iloc[-1]['tahun'])}. "
                f"Nilai tertinggi terjadi pada {int(hi['tahun'])} ({format_pct_val(hi[line_col_pct])}) dan terendah pada {int(lo['tahun'])} ({format_pct_val(lo[line_col_pct])})."
            )

        render_chart_with_story(
            fig_line,
            why_text=(
                "Grafik garis (kurva) dipilih karena sumbu mendatar merupakan waktu yang berurutan (2013–2025), "
                "sehingga arah tren dan titik balik perubahan mudah diamati."
            ),
            explain_fn=explain_line,
            button_key="p2_line",
        )
    else:
        avail_provs = sorted(df_line_src["provinsi"].unique().tolist())
        default_provs = (
            df_line_src.groupby("provinsi")[line_col_pct]
            .mean()
            .sort_values(ascending=False)
            .head(5)
            .index.tolist()
        )
        chosen_provs = st.multiselect(
            "Pilih Provinsi untuk Dibandingkan (disarankan maksimal 8 agar garis terbaca jelas)",
            options=avail_provs,
            default=default_provs,
        )
        if not chosen_provs:
            st.warning("Pilih minimal satu provinsi untuk menampilkan grafik garis per provinsi.")
        else:
            prov_yearly = (
                df_line_src[df_line_src["provinsi"].isin(chosen_provs)]
                .groupby(["tahun", "provinsi"], observed=True)[line_col_pct]
                .mean()
                .reset_index()
                .sort_values(["provinsi", "tahun"])
            )
            fig_line = px.line(
                prov_yearly,
                x="tahun",
                y=line_col_pct,
                color="provinsi",
                markers=True,
                color_discrete_sequence=px.colors.qualitative.Vivid,
            )
            fig_line.update_traces(
                hovertemplate="<b>%{fullData.name}</b><br>Tahun: %{x}<br>" + line_ind_name + ": %{y:.2f}%<extra></extra>"
            )
            fig_line.update_xaxes(dtick=1)
            style_plotly_figure(
                fig_line,
                title=f"Grafik Garis (Kurva): Tren {line_ind_name} per Provinsi ({format_scope_years(line_years)})",
                x_title="Tahun",
                y_title=f"Prevalensi {line_ind_name} (%)",
                height=450,
                show_legend=True,
            )

            def explain_line_prov() -> str:
                prov_avg = prov_yearly.groupby("provinsi")[line_col_pct].mean().sort_values(ascending=False)
                top_p, top_v = prov_avg.index[0], float(prov_avg.iloc[0])
                bot_p, bot_v = prov_avg.index[-1], float(prov_avg.iloc[-1])
                return (
                    f"Dari {len(chosen_provs)} provinsi yang dibandingkan, rata-rata {line_ind_name.lower()} tertinggi selama periode terpilih "
                    f"dimiliki {top_p} ({format_pct_val(top_v)}) dan terendah {bot_p} ({format_pct_val(bot_v)}). "
                    "Perhatikan bahwa beberapa tahun berturut-turut menunjukkan garis mendatar akibat nilai identik pada sebagian wilayah."
                )

            render_chart_with_story(
                fig_line,
                why_text=(
                    "Grafik garis (kurva) dipilih karena sumbu mendatar merupakan waktu yang berurutan (2013–2025), "
                    "sehingga arah tren dan titik balik perubahan mudah diamati."
                ),
                explain_fn=explain_line_prov,
                button_key="p2_line",
            )

    st.divider()

    # Grafik 2: Heatmap Provinsi x Tahun
    df_heat_src, _, _, heat_ind = render_chart_filters(
        df_all=df_all,
        df_default=df_filtered,
        key_prefix="p2_heat_flt",
        default_indicator=indikator,
    )
    heat_col_pct = f"{heat_ind}_pct"
    heat_ind_name = INDICATOR_SHORT[str(heat_ind)]

    if df_heat_src.empty:
        st.info("Tidak ada data untuk kombinasi filter Heatmap saat ini.")
    else:
        pivot = (
            df_heat_src.groupby(["provinsi", "tahun"], observed=True)[heat_col_pct]
            .mean()
            .unstack("tahun")
        )
        # Urutkan provinsi berdasarkan rata-rata periode menurun agar provinsi rawan di atas
        pivot = pivot.loc[pivot.mean(axis=1).sort_values(ascending=True).index]

        fig_heat = go.Figure(
            data=go.Heatmap(
                z=pivot.values,
                x=[str(y) for y in pivot.columns],
                y=pivot.index.tolist(),
                colorscale="YlOrRd",
                colorbar=dict(title=f"{heat_ind_name} (%)"),
                hovertemplate="<b>%{y}</b><br>Tahun: %{x}<br>" + heat_ind_name + ": %{z:.1f}%<extra></extra>",
            )
        )
        dynamic_height = max(420, min(900, 22 * len(pivot) + 120))
        style_plotly_figure(
            fig_heat,
            title=f"Heatmap: Sebaran {heat_ind_name} Menurut Provinsi dan Tahun (%)",
            x_title="Tahun",
            y_title="Provinsi",
            height=dynamic_height,
            show_legend=False,
        )

        def explain_heat() -> str:
            stacked = pivot.stack()
            max_idx = stacked.idxmax()
            min_idx = stacked.idxmin()
            return (
                f"Pada matriks provinsi × tahun untuk {heat_ind_name.lower()}, sel tertinggi tercatat di {max_idx[0]} pada tahun {max_idx[1]} "
                f"({format_pct_val(float(stacked.loc[max_idx]))}), sedangkan terendah di {min_idx[0]} pada tahun {min_idx[1]} "
                f"({format_pct_val(float(stacked.loc[min_idx]))}). Provinsi di bagian atas peta panas cenderung konsisten memiliki warna lebih pekat."
            )

        render_chart_with_story(
            fig_heat,
            why_text=(
                "Heatmap efektif merangkum kombinasi provinsi × tahun dalam satu tampilan matriks warna "
                "tanpa tumpang tindih garis."
            ),
            explain_fn=explain_heat,
            button_key="p2_heatmap",
        )

