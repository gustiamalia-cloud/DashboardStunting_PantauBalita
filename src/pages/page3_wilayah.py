"""Halaman 3: Perbandingan Wilayah."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.charts import (
    format_scope_years,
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
    NEUTRAL_PRIMARY,
    classify_stunting_pct,
    format_pct_val,
)


def _render_thematic_map(
    prov_df: pd.DataFrame,
    scope_label: str,
    df_all: pd.DataFrame,
    df_default: pd.DataFrame,
    default_year: int | None,
) -> None:
    """Menampilkan peta tematik choropleth Indonesia untuk berbagai indikator gizi."""
    render_thematic_map_section(
        prov_df=prov_df,
        scope_label=scope_label,
        key_prefix="p3",
        indicator_cols=INDICATOR_COLS,
        indicator_short=INDICATOR_SHORT,
        height=475,
        df_all=df_all,
        df_default=df_default,
        default_year=default_year,
    )


def render(df_all: pd.DataFrame, df_filtered: pd.DataFrame, selected_years: list[int], selected_provinces: list[str]) -> None:
    st.header("Perbandingan Antar Provinsi dan Kabupaten/Kota")

    avail_years = sorted(df_filtered["tahun"].unique().tolist(), reverse=True)
    col_c1, col_c2 = st.columns([1.2, 1])
    with col_c1:
        agg_mode = st.radio(
            "Dasar Perhitungan Wilayah",
            options=["Tahun Tunggal", "Rata-rata Periode Terfilter"],
            horizontal=True,
        )
    with col_c2:
        focus_year: int | None = None
        if agg_mode == "Tahun Tunggal":
            focus_year = st.selectbox("Pilih Tahun Pembanding", options=avail_years, index=0)
            df_wil_raw = df_filtered[df_filtered["tahun"] == focus_year].copy()
            df_wil = df_wil_raw.copy()
            scope_label = f"Tahun {focus_year}"
        else:
            df_wil_raw = df_filtered.copy()
            df_wil = (
                df_filtered.groupby(["id_wilayah", "kabupaten_kota", "provinsi"], as_index=False)[
                    ["stunting_pct", "underweight_pct", "wasting_pct", "severe_wasting_pct", "overweight_pct"]
                ]
                .mean()
            )
            df_wil["label_stunting"] = pd.Categorical(
                df_wil["stunting_pct"].apply(classify_stunting_pct),
                categories=CATEGORY_ORDER,
                ordered=True,
            )
            scope_label = f"Rata-rata {min(avail_years)}–{max(avail_years)}"

    prov_rank = (
        df_wil.groupby("provinsi", as_index=False)
        .agg(
            stunting_pct=("stunting_pct", "mean"),
            underweight_pct=("underweight_pct", "mean"),
            wasting_pct=("wasting_pct", "mean"),
            overweight_pct=("overweight_pct", "mean"),
            jumlah_kab=("id_wilayah", "nunique"),
        )
        .sort_values("stunting_pct", ascending=False)
    )
    prov_rank["kategori"] = pd.Categorical(
        prov_rank["stunting_pct"].apply(classify_stunting_pct),
        categories=CATEGORY_ORDER,
        ordered=True,
    )

    # Insight utama otomatis
    hi_kab = df_wil.sort_values("stunting_pct", ascending=False).iloc[0]
    lo_kab = df_wil.sort_values("stunting_pct", ascending=True).iloc[0]
    if len(prov_rank) > 1:
        hi_prov = prov_rank.iloc[0]
        lo_prov = prov_rank.iloc[-1]
        insight = (
            f"Pada {scope_label}, rata-rata stunting antarprovinsi berkisar antara {format_pct_val(lo_prov['stunting_pct'])} "
            f"({lo_prov['provinsi']}) hingga {format_pct_val(hi_prov['stunting_pct'])} ({hi_prov['provinsi']}), "
            f"dengan wilayah tertinggi di {hi_kab['kabupaten_kota']} ({format_pct_val(hi_kab['stunting_pct'])})."
        )
    else:
        insight = (
            f"Pada {scope_label} di {prov_rank.iloc[0]['provinsi']}, rata-rata stunting sebesar "
            f"{format_pct_val(prov_rank.iloc[0]['stunting_pct'])} dengan rentang kabupaten/kota dari "
            f"{format_pct_val(lo_kab['stunting_pct'])} ({lo_kab['kabupaten_kota']}) hingga "
            f"{format_pct_val(hi_kab['stunting_pct'])} ({hi_kab['kabupaten_kota']})."
        )
    render_insight_banner(insight)

    # Peta tematik choropleth Indonesia
    _render_thematic_map(prov_rank, scope_label, df_all, df_wil_raw, focus_year)
    st.divider()

    # 1. Bar Chart Peringkat Provinsi
    df_prov_src, prov_years, _, prov_ind = render_chart_filters(
        df_all=df_all,
        df_default=df_wil_raw,
        key_prefix="p3_prov_flt",
        default_indicator="stunting",
    )
    prov_col = f"{prov_ind}_pct"
    prov_ind_name = INDICATOR_SHORT[str(prov_ind)]
    prov_scope = f"Tahun {prov_years[0]}" if len(prov_years) == 1 else f"Rata-rata {format_scope_years(prov_years)}"

    if df_prov_src.empty:
        st.info("Tidak ada data untuk kombinasi filter Bar Chart Provinsi saat ini.")
    else:
        prov_rank_chart = (
            df_prov_src.groupby("provinsi", as_index=False)
            .agg(
                stunting_pct=("stunting_pct", "mean"),
                underweight_pct=("underweight_pct", "mean"),
                wasting_pct=("wasting_pct", "mean"),
                severe_wasting_pct=("severe_wasting_pct", "mean"),
                overweight_pct=("overweight_pct", "mean"),
                jumlah_kab=("id_wilayah", "nunique"),
            )
            .sort_values(prov_col, ascending=False)
        )
        prov_rank_chart["kategori"] = pd.Categorical(
            prov_rank_chart[prov_col].apply(classify_stunting_pct),
            categories=CATEGORY_ORDER,
            ordered=True,
        )
        prov_plot = prov_rank_chart.sort_values(prov_col, ascending=True)
        fig_prov = go.Figure()
        for cat in CATEGORY_ORDER:
            sub = prov_plot[prov_plot["kategori"] == cat]
            if sub.empty:
                continue
            fig_prov.add_trace(
                go.Bar(
                    x=sub[prov_col],
                    y=sub["provinsi"],
                    orientation="h",
                    name=cat,
                    marker_color=CATEGORY_COLORS[cat],
                    customdata=sub[["jumlah_kab", "stunting_pct", "underweight_pct", "wasting_pct"]],
                    hovertemplate=(
                        "<b>%{y}</b><br>"
                        f"Rata-rata {prov_ind_name}: " + "%{x:.1f}%<br>"
                        "Jumlah Kab/Kota: %{customdata[0]}<br>"
                        "Stunting: %{customdata[1]:.1f}% · Underweight: %{customdata[2]:.1f}% · Wasting: %{customdata[3]:.1f}%<extra></extra>"
                    ),
                )
            )
        fig_prov.update_layout(
            yaxis=dict(categoryorder="array", categoryarray=prov_plot["provinsi"].tolist()),
        )
        fig_prov.add_vline(x=20, line_dash="dash", line_color="#64748B", annotation_text="Ambang 20%")
        fig_prov.add_vline(x=30, line_dash="dot", line_color="#DC2626", annotation_text="Ambang 30%")
        bar_height = max(430, min(860, 22 * len(prov_plot) + 120))
        style_plotly_figure(
            fig_prov,
            title=f"Bar Chart: Peringkat Rata-rata {prov_ind_name} per Provinsi ({prov_scope})",
            x_title=f"Rata-rata {prov_ind_name} (%)",
            y_title="Provinsi",
            height=bar_height,
            show_legend=True,
        )

        def explain_prov_bar() -> str:
            n_high = int((prov_rank_chart[prov_col] >= 20.0).sum())
            top_p = prov_rank_chart.iloc[0]
            bot_p = prov_rank_chart.iloc[-1]
            return (
                f"Dari {len(prov_rank_chart)} provinsi pada {prov_scope} ({prov_ind_name}), sebanyak {n_high} provinsi memiliki rata-rata >= 20%. "
                f"Peringkat tertinggi ditempati {top_p['provinsi']} ({format_pct_val(top_p[prov_col])}), "
                f"sedangkan terendah {bot_p['provinsi']} ({format_pct_val(bot_p[prov_col])})."
            )

        render_chart_with_story(
            fig_prov,
            why_text=(
                "Bar chart horizontal dipilih untuk membandingkan peringkat antarprovinsi secara akurat menggunakan panjang batang "
                "dan garis ambang WHO."
            ),
            explain_fn=explain_prov_bar,
            button_key="p3_prov_bar",
        )

    st.divider()

    # 2. Box Plot Sebaran Kabupaten/Kota per Provinsi
    df_box_src, box_years, _, box_ind = render_chart_filters(
        df_all=df_all,
        df_default=df_wil_raw,
        key_prefix="p3_box_flt",
        default_indicator="stunting",
    )
    box_col = f"{box_ind}_pct"
    box_ind_name = INDICATOR_SHORT[str(box_ind)]
    box_scope = f"Tahun {box_years[0]}" if len(box_years) == 1 else f"Rata-rata {format_scope_years(box_years)}"

    if df_box_src.empty:
        st.info("Tidak ada data untuk kombinasi filter Box Plot saat ini.")
    else:
        df_box_agg = (
            df_box_src.groupby(["id_wilayah", "kabupaten_kota", "provinsi"], as_index=False)[box_col].mean()
            if len(box_years) > 1
            else df_box_src
        )
        prov_median_order = (
            df_box_agg.groupby("provinsi")[box_col]
            .median()
            .sort_values(ascending=False)
            .index.tolist()
        )
        fig_box = px.box(
            df_box_agg,
            x="provinsi",
            y=box_col,
            category_orders={"provinsi": prov_median_order},
            color_discrete_sequence=[NEUTRAL_PRIMARY],
            hover_data={"kabupaten_kota": True, box_col: ":.1f"},
            labels={"provinsi": "Provinsi", box_col: f"{box_ind_name} (%)", "kabupaten_kota": "Kabupaten/Kota"},
        )
        fig_box.update_traces(
            marker=dict(opacity=0.65, size=5),
            hovertemplate=f"<b>%{{x}}</b><br>{box_ind_name}: %{{y:.1f}}%<extra></extra>",
        )
        fig_box.update_xaxes(tickangle=-40)
        style_plotly_figure(
            fig_box,
            title=f"Box Plot: Sebaran {box_ind_name} Antar Kabupaten/Kota per Provinsi ({box_scope})",
            x_title="Provinsi (diurutkan berdasarkan median menurun)",
            y_title=f"Prevalensi {box_ind_name} (%)",
            height=490,
            show_legend=False,
        )

        def explain_box() -> str:
            iqr_df = df_box_agg.groupby("provinsi")[box_col].agg(
                q75=lambda s: s.quantile(0.75),
                q25=lambda s: s.quantile(0.25),
                med="median",
            )
            iqr_df["iqr"] = iqr_df["q75"] - iqr_df["q25"]
            widest = iqr_df.sort_values("iqr", ascending=False).iloc[0]
            widest_name = widest.name
            top_med_name = prov_median_order[0]
            top_med_val = float(iqr_df.loc[top_med_name, "med"])
            return (
                f"Box plot menunjukkan ketimpangan internal kabupaten/kota untuk {box_ind_name.lower()} pada {box_scope}. "
                f"Median tertinggi ada di {top_med_name} ({format_pct_val(top_med_val)}), sedangkan variasi antar kabupaten/kota "
                f"(rentang antarkuartil/IQR) terlebar ditemukan di {widest_name} (IQR {format_pct_val(widest['iqr'])})."
            )

        render_chart_with_story(
            fig_box,
            why_text=(
                "Box plot merangkum nilai tengah (median), sebaran kuartil (IQR), dan pencilan (outlier) kabupaten/kota "
                "di dalam masing-masing provinsi sekaligus."
            ),
            explain_fn=explain_box,
            button_key="p3_box",
        )

    st.divider()

    # 3. Top 10 Tertinggi dan Top 10 Terendah (Bar Chart)
    col_t1, col_t2 = st.columns(2)

    with col_t1:
        df_top_src, top_years, _, top_ind = render_chart_filters(
            df_all=df_all,
            df_default=df_wil_raw,
            key_prefix="p3_top10_flt",
            default_indicator="stunting",
        )
        top_col = f"{top_ind}_pct"
        top_ind_name = INDICATOR_SHORT[str(top_ind)]
        top_scope = f"Tahun {top_years[0]}" if len(top_years) == 1 else f"Rata-rata {format_scope_years(top_years)}"

        if df_top_src.empty:
            st.info("Tidak ada data untuk filter 10 Tertinggi ini.")
        else:
            df_top_agg = (
                df_top_src.groupby(["id_wilayah", "kabupaten_kota", "provinsi"], as_index=False)[top_col].mean()
                if len(top_years) > 1
                else df_top_src.copy()
            )
            df_top_agg["_cat"] = get_indicator_category_series(df_top_agg, str(top_ind))
            top10 = df_top_agg.sort_values(top_col, ascending=False).head(10).sort_values(top_col, ascending=True)
            top10["nama"] = top10["kabupaten_kota"] + " (" + top10["provinsi"] + ")"
            fig_top10 = px.bar(
                top10,
                x=top_col,
                y="nama",
                orientation="h",
                color="_cat",
                color_discrete_map=CATEGORY_COLORS,
                category_orders={"_cat": CATEGORY_ORDER},
                labels={top_col: f"{top_ind_name} (%)", "nama": "Kabupaten/Kota", "_cat": "Kategori"},
            )
            fig_top10.update_layout(yaxis=dict(categoryorder="array", categoryarray=top10["nama"].tolist()))
            fig_top10.update_traces(hovertemplate=f"<b>%{{y}}</b><br>{top_ind_name}: %{{x:.1f}}%<extra></extra>")
            style_plotly_figure(
                fig_top10,
                title=f"Bar Chart: 10 Kab/Kota {top_ind_name} Tertinggi ({top_scope})",
                x_title=f"Prevalensi {top_ind_name} (%)",
                y_title="",
                height=420,
                show_legend=True,
            )
            render_chart_with_story(
                fig_top10,
                why_text="Bar chart horizontal menyoroti 10 wilayah prioritas tertinggi secara langsung.",
                explain_fn=lambda: (
                    f"Wilayah {top_ind_name.lower()} paling tinggi adalah {top10.iloc[-1]['kabupaten_kota']} ({top10.iloc[-1]['provinsi']}) "
                    f"sebesar {format_pct_val(top10.iloc[-1][top_col])}. Kesepuluh wilayah teratas memiliki rentang "
                    f"{format_pct_val(top10.iloc[0][top_col])} hingga {format_pct_val(top10.iloc[-1][top_col])}."
                ),
                button_key="p3_top10",
            )

    with col_t2:
        df_bot_src, bot_years, _, bot_ind = render_chart_filters(
            df_all=df_all,
            df_default=df_wil_raw,
            key_prefix="p3_bot10_flt",
            default_indicator="stunting",
        )
        bot_col = f"{bot_ind}_pct"
        bot_ind_name = INDICATOR_SHORT[str(bot_ind)]
        bot_scope = f"Tahun {bot_years[0]}" if len(bot_years) == 1 else f"Rata-rata {format_scope_years(bot_years)}"

        if df_bot_src.empty:
            st.info("Tidak ada data untuk filter 10 Terendah ini.")
        else:
            df_bot_agg = (
                df_bot_src.groupby(["id_wilayah", "kabupaten_kota", "provinsi"], as_index=False)[bot_col].mean()
                if len(bot_years) > 1
                else df_bot_src.copy()
            )
            df_bot_agg["_cat"] = get_indicator_category_series(df_bot_agg, str(bot_ind))
            bot10 = df_bot_agg.sort_values(bot_col, ascending=True).head(10).sort_values(bot_col, ascending=False)
            bot10["nama"] = bot10["kabupaten_kota"] + " (" + bot10["provinsi"] + ")"
            fig_bot10 = px.bar(
                bot10,
                x=bot_col,
                y="nama",
                orientation="h",
                color="_cat",
                color_discrete_map=CATEGORY_COLORS,
                category_orders={"_cat": CATEGORY_ORDER},
                labels={bot_col: f"{bot_ind_name} (%)", "nama": "Kabupaten/Kota", "_cat": "Kategori"},
            )
            fig_bot10.update_layout(yaxis=dict(categoryorder="array", categoryarray=bot10["nama"].tolist()))
            fig_bot10.update_traces(hovertemplate=f"<b>%{{y}}</b><br>{bot_ind_name}: %{{x:.1f}}%<extra></extra>")
            style_plotly_figure(
                fig_bot10,
                title=f"Bar Chart: 10 Kab/Kota {bot_ind_name} Terendah ({bot_scope})",
                x_title=f"Prevalensi {bot_ind_name} (%)",
                y_title="",
                height=420,
                show_legend=True,
            )
            render_chart_with_story(
                fig_bot10,
                why_text="Bar chart horizontal mempermudah identifikasi 10 wilayah dengan capaian terendah.",
                explain_fn=lambda: (
                    f"Wilayah {bot_ind_name.lower()} terendah adalah {bot10.iloc[-1]['kabupaten_kota']} ({bot10.iloc[-1]['provinsi']}) "
                    f"sebesar {format_pct_val(bot10.iloc[-1][bot_col])}. Kesepuluh wilayah terendah berada pada rentang "
                    f"{format_pct_val(bot10.iloc[-1][bot_col])} hingga {format_pct_val(bot10.iloc[0][bot_col])}."
                ),
                button_key="p3_bot10",
            )

    st.divider()

    # 4. Tabel Wilayah yang Bisa Dicari dan Diurutkan
    st.subheader(f"Tabel Data Kabupaten/Kota ({scope_label})")
    search_q = st.text_input(
        "Cari Kabupaten/Kota atau Provinsi",
        placeholder="Ketik nama wilayah, misalnya: Aceh, Bandung, Surabaya...",
    ).strip().lower()

    table_df = df_wil[
        [
            "kabupaten_kota",
            "provinsi",
            "stunting_pct",
            "underweight_pct",
            "wasting_pct",
            "severe_wasting_pct",
            "overweight_pct",
            "label_stunting",
        ]
    ].copy()
    if search_q:
        mask_q = (
            table_df["kabupaten_kota"].str.lower().str.contains(search_q, na=False)
            | table_df["provinsi"].str.lower().str.contains(search_q, na=False)
        )
        table_df = table_df[mask_q]

    table_df = table_df.sort_values("stunting_pct", ascending=False).rename(
        columns={
            "kabupaten_kota": "Kabupaten/Kota",
            "provinsi": "Provinsi",
            "stunting_pct": "Stunting (%)",
            "underweight_pct": "Underweight (%)",
            "wasting_pct": "Wasting (%)",
            "severe_wasting_pct": "Severe Wasting (%)",
            "overweight_pct": "Overweight (%)",
            "label_stunting": "Kategori Kerawanan",
        }
    )

    st.dataframe(
        table_df,
        width="stretch",
        hide_index=True,
        column_config={
            "Stunting (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Underweight (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Wasting (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Severe Wasting (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Overweight (%)": st.column_config.NumberColumn(format="%.1f%%"),
        },
    )
    st.caption(f"Menampilkan {len(table_df)} kabupaten/kota. Klik judul kolom pada tabel untuk mengurutkan.")

