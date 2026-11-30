import streamlit as st
import pandas as pd
import plotly.express as px

from data_loader import empty_state
from ui import section, styled_dataframe, wrap_x_labels, explain


DIMENSIONS = {
    "מחוז": "mahoz",
    "מגדר": "gender_label",
    "שנת פתיחה": "year",
    "קבוצת גיל": "age_bin",
    "מגזר": "sector_label",
    "סיוע משפטי": "siyua_label",
    "נכות כללית": "nechut_label",
    "צו לפתיחת הליכים": "last_payment_bin",
    "קבוצת שכר": "income_salery_bin",
}


def render(df: pd.DataFrame, df_neemanim: pd.DataFrame):
    st.subheader("נשירה — מי יוצא מההליך לפני צו שיקום")
    st.caption(
        "נשירה מוגדרת כתיקים שלא הגיעו לצו שיקום. "
        "התיקים כוללים ביטול לפני צו שיקום ולא נגישים לצו תשלומים ארוך־טווח."
    )

    if df.empty:
        empty_state()
        return

    n_total = len(df)
    n_drop = int(df["is_dropout"].sum())
    rate_all = (n_drop / n_total * 100) if n_total else 0
    n_post = int(df["is_post_shikum_cancel"].sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("סך תיקים (בפילטר)", f"{n_total:,}")
    c2.metric("נשירה (ביטול לפני צו שיקום)", f"{n_drop:,}")
    c3.metric("שיעור נשירה", f"{rate_all:.1f}%")
    c4.metric("ביטול לאחר צו שיקום", f"{n_post:,}")

    st.markdown("---")

    with section("שיעור נשירה לפי חתך", key="dr_by_dim") as (side, main, view):
        with side:
            dim_label = st.selectbox("פילוח לפי", list(DIMENSIONS.keys()), key="dr_dim")
            explain(DIMENSIONS.get(dim_label))
        dim = DIMENSIONS[dim_label]
        agg = (
            df.groupby(dim)
            .agg(תיקים=("num_tik", "count"), נשירות=("is_dropout", "sum"))
            .reset_index()
            .rename(columns={dim: dim_label})
        )
        agg["שיעור נשירה %"] = (agg["נשירות"] / agg["תיקים"] * 100).round(1)
        agg = agg.sort_values("שיעור נשירה %", ascending=False)
        with main:
            if agg.empty:
                st.caption("אין נתונים.")
            elif view == "chart":
                fig = px.bar(agg, x=dim_label, y="שיעור נשירה %",
                             text="שיעור נשירה %", color="שיעור נשירה %",
                             hover_data=["תיקים", "נשירות"],
                             color_continuous_scale="Reds")
                fig.update_layout(height=300, xaxis_title="", coloraxis_showscale=False)
                wrap_x_labels(fig)
                st.plotly_chart(fig, use_container_width=True)
            else:
                styled_dataframe(agg, column_config={
                    "שיעור נשירה %": st.column_config.ProgressColumn(
                        "שיעור נשירה %", format="%.1f%%", min_value=0, max_value=100),
                })

    st.markdown("---")

    with section("Heatmap דו־מימדי — שיעור נשירה", key="dr_hm") as (side, main, view):
        with side:
            d1 = st.selectbox("ציר Y", list(DIMENSIONS.keys()), index=0, key="dr_hm1")
            explain(DIMENSIONS.get(d1))
            d2 = st.selectbox("ציר X", list(DIMENSIONS.keys()), index=1, key="dr_hm2")
            explain(DIMENSIONS.get(d2))
        with main:
            if d1 == d2:
                st.caption("בחר שני מימדים שונים.")
            else:
                # Rates per cell plus a "סה\"כ" row/column (the rate of each
                # category over the other dimension) and the overall rate in
                # the corner, so every cell can be compared to its total.
                sub = df[[DIMENSIONS[d1], DIMENSIONS[d2], "is_dropout"]].dropna()
                pivot = pd.crosstab(
                    sub[DIMENSIONS[d1]], sub[DIMENSIONS[d2]],
                    values=sub["is_dropout"].astype(float), aggfunc="mean",
                    margins=True, margins_name="סה\"כ",
                ).mul(100).round(1) if not sub.empty else pd.DataFrame()
                if not pivot.empty:
                    pivot.index = pivot.index.astype(str)
                    pivot.columns = pivot.columns.astype(str)
                    pivot.index.name, pivot.columns.name = d1, d2
                if pivot.empty:
                    st.caption("אין נתונים.")
                elif view == "chart":
                    st.caption("השורה והעמודה \"סה\"כ\" — שיעור הנשירה הכולל של כל קטגוריה; "
                               "בפינה — שיעור הנשירה הכללי.")
                    fig = px.imshow(pivot, text_auto=True, aspect="auto",
                                    color_continuous_scale="Reds",
                                    labels=dict(x=d2, y=d1, color="שיעור נשירה %"))
                    n_rows, n_cols = pivot.shape
                    # Dividers that set the totals apart from the cells.
                    fig.add_hline(y=n_rows - 1.5, line_width=3, line_color="white")
                    fig.add_vline(x=n_cols - 1.5, line_width=3, line_color="white")
                    fig.update_layout(height=max(300, 60 * n_rows + 80))
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.dataframe(pivot, use_container_width=True)
