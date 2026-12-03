import streamlit as st
import pandas as pd
from ui import rtl_slider


# Anonymous identifiers — shown first so each row can be traced back
# (via the private טבלת התממה) without exposing any real identifier.
ID_COLS_DISPLAY = {
    "tik_code": "קוד תיק (T)",
    "neeman": "נאמן משויך (P)",
}

# Columns the data table never shows (requested), plus every column from
# last_payment through tzav_shikum_c in file order (see _hidden_columns).
HIDDEN_COLS = {
    "hayav_code", "neeman_1", "neeman_2",
    "d_tzav_ptichat_halichim", "d_tzav_shikum", "age_ptichat_hlichim",
    "income_salery", "first_payment", "last_payment", "d_last_status",
    "city", "gender", "d_start_tzav_tashlumim", "tzav_shikum",
    "made_dicision", "is_siyua", "first_payment_bin",
    "sibat_sgira_bin", "is_siyua_bin", "recommendation_to_use",
    "sum_months_shikum", "ind_pidyon", "age_retire", "is_arab",
    # Data-correction helpers (legend: "משתנים מקוריים לפני שינויים בדאטה - נתוני עזר")
    "_correction_rule_applied", "_correction_rule_applied_r2",
    "_correction_rule_applied_r3", "_correction_rule_applied_r4", "correction_status",
    "tzav_shikum_orig", "sibat_sgira_orig", "tzav_shikum_new", "sibat_sgira_new",
    "tzav_shikum_new_pre_r2", "sibat_sgira_new_pre_r2",
}
HIDDEN_RANGE = ("last_payment", "tzav_shikum_c")
# ...and every extra column from this one to the end of the table.
HIDDEN_FROM = "start_for_t_pticha_status"


def _hidden_columns(columns) -> set:
    cols = list(columns)
    hidden = set(HIDDEN_COLS)
    if all(c in cols for c in HIDDEN_RANGE):
        i, j = cols.index(HIDDEN_RANGE[0]), cols.index(HIDDEN_RANGE[1])
        hidden.update(cols[i:j + 1])
    if HIDDEN_FROM in cols:
        hidden.update(cols[cols.index(HIDDEN_FROM):])
    return hidden

CASE_COLS_DISPLAY = {
    **ID_COLS_DISPLAY,
    "year": "שנת פתיחה",
    "num_children_minor": "ילדים קטינים",
    "duration_stage1_months": "משך שלב ביניים (חודשים)",
    "mahoz": "מחוז",
    "gender_label": "מגדר",
    "age_bin": "קבוצת גיל",
    "sector_label": "מגזר",
    "siyua_label": "סיוע משפטי",
    "nechut_label": "נכות כללית",
    "status_d_15032026": "סטטוס במערכת",
    "outcome": "סטטוס",
    "sibat_sgira_kidud_c": "סיבת סגירה",
    "income_salery_bin": "קבוצת שכר",
    "last_payment_bin": "צו פתיחת הליכים",
}


def render(df: pd.DataFrame, df_neemanim: pd.DataFrame):
    st.subheader("טבלת נתונים — גישה ישירה")
    st.caption(
        "הפילטרים הגלובליים כבר הופעלו. כאן ניתן למיין, לסנן ולהוריד CSV."
        "מסך זה משמש כמסד־נתונים אינטראקטיבי לצד הגרפים."
    )

    _render_cases(df)


def _render_cases(df: pd.DataFrame):
    if df.empty:
        st.info("אין תיקים לפי הפילטרים הגלובליים.")
        return

    st.markdown("**פילטרים ייעודיים לטבלה**")
    col1, col2, col3 = st.columns(3)

    with col1:
        outcomes = ["הכל"] + sorted(df["outcome"].dropna().unique().tolist())
        sel_out = st.selectbox("סטטוס", outcomes, key="dt_out")
    with col2:
        mahozot = ["הכל"] + sorted(df["mahoz"].dropna().unique().tolist())
        sel_mahoz = st.selectbox("מחוז", mahozot, key="dt_mahoz")
    with col3:
        min_dur, max_dur = 0, 100
        if df["duration_stage1_months"].notna().any():
            max_dur = int(df["duration_stage1_months"].max()) + 1
        dur_range = rtl_slider("טווח משך שלב ביניים (חודשים)", 0, max_dur, (0, max_dur), key="dt_dur")

    sub = df.copy()
    if sel_out != "הכל":
        sub = sub[sub["outcome"] == sel_out]
    if sel_mahoz != "הכל":
        sub = sub[sub["mahoz"] == sel_mahoz]
    sub = sub[(sub["duration_stage1_months"].fillna(-1).between(dur_range[0], dur_range[1])) |
              sub["duration_stage1_months"].isna()]

    show_all = st.toggle("הצג את כל העמודות בקובץ", value=True, key="dt_all_cols")

    st.caption(f"מציג {len(sub):,} תיקים")

    cols = list(CASE_COLS_DISPLAY)
    if show_all:
        # Everything in the frame is already anonymized; "num_tik" is just an
        # alias of tik_code, so skip it to avoid a duplicate column.
        hidden = _hidden_columns(sub.columns)
        cols += [c for c in sub.columns
                 if c not in CASE_COLS_DISPLAY and c != "num_tik" and c not in hidden]
    display = sub[cols].rename(columns=CASE_COLS_DISPLAY)
    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True,
        height=420,
        column_config={
            "משך שלב ביניים (חודשים)": st.column_config.NumberColumn(
                "משך שלב ביניים (חודשים)", format="%.1f"),
        },
    )
