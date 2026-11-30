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
}

# Order runs from success to dropout to open, with matching colours:
# greens = discharge, reds = cancellation, greys = still open.
OUTCOME_ORDER = ["הפטר לאלתר", "הפטר", "ביטול לאחר צו שיקום",
                 "ביטול לפני צו שיקום", "פתוח — צו שיקום", "פתוח — שלב ביניים"]
OUTCOME_COLORS = {
    "הפטר לאלתר": "#2e7d32",
    "הפטר": "#81c784",
    "ביטול לאחר צו שיקום": "#ef9a9a",
    "ביטול לפני צו שיקום": "#c62828",
    "פתוח — צו שיקום": "#5c7cfa",
    "פתוח — שלב ביניים": "#adb5bd",
}


def render(df: pd.DataFrame, df_neemanim: pd.DataFrame):
    st.subheader("מסיימים בהצלחה — מסלולי סיום")
    st.caption(
        "3 מסלולים: הפטר לאלתר (מהיר, ללא יכולת תשלום), "
        "הפטר (בסוף תכנית שיקום), ביטול (נשירה)."
    )

    if df.empty:
        empty_state()
        return

    imm_rate = df["is_immediate_discharge"].mean() * 100
    hef_rate = df["is_hefter"].mean() * 100
    drop_rate = df["is_dropout"].mean() * 100

    c1, c2, c3 = st.columns(3)
    c1.metric("% הפטר לאלתר", f"{imm_rate:.1f}%")
    c2.metric("% הפטר בסוף תכנית", f"{hef_rate:.1f}%")
    c3.metric("% נשירה (לפני צו שיקום)", f"{drop_rate:.1f}%")

    st.markdown("---")

    with section("התפלגות סטטוס לפי מימד", key="cp_dist") as (side, main, view):
        with side:
            dim_label = st.selectbox("פילוח לפי", list(DIMENSIONS.keys()), key="cp_dim")
            explain(DIMENSIONS.get(dim_label))
        dim = DIMENSIONS[dim_label]
        ct = df.groupby([dim, "outcome"]).size().reset_index(name="תיקים")
        totals = ct.groupby(dim)["תיקים"].transform("sum")
        ct["ערך"] = (ct["תיקים"] / totals * 100).round(1)
        ct[dim] = ct[dim].astype(str)
        # Hide labels on thin slices so the bars stay readable.
        ct["תווית"] = ct["ערך"].map(lambda v: f"{v:.0f}%" if v >= 5 else "")
        present = set(ct["outcome"])
        order = [o for o in OUTCOME_ORDER if o in present] + \
                sorted(present - set(OUTCOME_ORDER))
        categories = list(dict.fromkeys(ct[dim]))
        with main:
            if view == "chart":
                fig = px.bar(
                    ct, y=dim, x="ערך", color="outcome", orientation="h",
                    barmode="stack", text="תווית",
                    category_orders={"outcome": order, dim: categories},
                    color_discrete_map=OUTCOME_COLORS,
                    custom_data=["outcome", "ערך", "תיקים"],
                )
                fig.update_traces(
                    textposition="inside", insidetextanchor="middle",
                    textfont=dict(size=12, color="white"),
                    hovertemplate="%{customdata[0]}<br>%{customdata[1]:.1f}% "
                                  "(%{customdata[2]:,} תיקים)<extra></extra>",
                )
                fig.update_layout(
                    height=150 + 42 * len(categories),
                    bargap=0.25, xaxis_title="", yaxis_title="",
                    # Legend under the chart, clear of the plotly toolbar.
                    legend=dict(title="", orientation="h", yanchor="top",
                                y=-0.12, xanchor="center", x=0.5,
                                font=dict(size=12)),
                    margin=dict(t=10, b=10, l=10, r=10),
                )
                fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=False)
                st.plotly_chart(fig, use_container_width=True,
                                config={"displayModeBar": False})
            else:
                pivot = ct.pivot(index=dim, columns="outcome", values="ערך").fillna(0)
                pivot = pivot[[o for o in order if o in pivot.columns]].round(1)
                pivot["תיקים"] = ct.groupby(dim)["תיקים"].sum()
                st.dataframe(pivot, use_container_width=True)

    st.markdown("---")

    imm = df[df["is_immediate_discharge"]]
    hef = df[df["is_hefter"]]

    with section("הפטר לאלתר מול הפטר רגיל — פרופיל", key="cp_cmp") as (side, main, view):
        with side:
            compare_dim_label = st.selectbox("מימד השוואה", list(DIMENSIONS.keys()), key="cp_cmp_dim")
            explain(DIMENSIONS.get(compare_dim_label))
            cmp_mode = st.radio(
                "תצוגה", ["הרכב כל מסלול", "שיעור בתוך הקטגוריה"], key="cp_cmp_mode")
            if cmp_mode == "הרכב כל מסלול":
                st.caption("מתוך כל תיקי המסלול — כמה אחוזים בכל קטגוריה. "
                           "כל צבע מסתכם ל־100%.")
            else:
                st.caption("מתוך כל התיקים בקטגוריה — כמה אחוזים הסתיימו בכל מסלול. "
                           "מראה את הסיכוי לכל מסלול.")
        compare_dim = DIMENSIONS[compare_dim_label]

        def dist(sub, name):
            if sub.empty:
                return pd.DataFrame(columns=[compare_dim_label, "%", "סטטוס", "תיקים"])
            counts = sub[compare_dim].value_counts()
            if cmp_mode == "הרכב כל מסלול":
                base = counts.sum()
            else:
                base = df[compare_dim].value_counts().reindex(counts.index)
            pct = (counts / base * 100).round(1)
            return pd.DataFrame({compare_dim_label: counts.index.astype(str),
                                 "%": pct.values, "סטטוס": name,
                                 "תיקים": counts.values})

        comp = pd.concat([dist(imm, "הפטר לאלתר"), dist(hef, "הפטר")])
        with main:
            if comp.empty:
                st.caption("אין נתונים מ־2 הקטגוריות בפילטר הנוכחי.")
            elif view == "chart":
                fig = px.bar(comp, x=compare_dim_label, y="%", color="סטטוס",
                             barmode="group", text="%", hover_data=["תיקים"])
                fig.update_layout(height=280, yaxis_title="%")
                wrap_x_labels(fig)
                st.plotly_chart(fig, use_container_width=True)
            else:
                pivot = comp.pivot(index=compare_dim_label, columns="סטטוס", values="%").fillna(0)
                st.dataframe(pivot, use_container_width=True)

    st.markdown("---")

    with section("חציוני משך עד סיום", key="cp_dur") as (side, main, view):
        st.caption("מצו פתיחת הליכים ועד תאריך הסטטוס האחרון (מועד הסיום בפועל).")
        dur = df[df["outcome"].isin(["הפטר לאלתר", "הפטר", "ביטול לאחר צו שיקום"])]
        dur = dur[dur["months_to_end"].notna() & (dur["months_to_end"] >= 0)]
        with main:
            if dur.empty:
                st.caption("אין תאריכים לחישוב.")
            else:
                agg = (
                    dur.groupby("outcome")["months_to_end"]
                    .agg(["median", "mean", "count"])
                    .reset_index()
                    .rename(columns={"outcome": "סטטוס", "median": "חציון",
                                     "mean": "ממוצע", "count": "תיקים"})
                )
                agg["חציון"] = agg["חציון"].round(1)
                agg["ממוצע"] = agg["ממוצע"].round(1)
                if view == "chart":
                    fig = px.bar(agg, x="סטטוס", y="חציון", text="חציון", color="סטטוס")
                    fig.update_layout(showlegend=False, height=250,
                                      yaxis_title="חודשים", xaxis_title="")
                    wrap_x_labels(fig)
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    styled_dataframe(agg)
