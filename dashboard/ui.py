from contextlib import contextmanager
import streamlit as st


VIEW_CHART = "chart"
VIEW_DATA = "data"


def view_toggle(key: str, default: str = VIEW_CHART) -> str:
    """Icon-only toggle between chart and data views. Returns 'chart' or 'data'."""
    options = [VIEW_CHART, VIEW_DATA]
    labels = {VIEW_CHART: ":material/bar_chart:", VIEW_DATA: ":material/table_view:"}
    selection = st.segmented_control(
        " ",
        options=options,
        format_func=lambda o: labels[o],
        default=default,
        key=f"view_{key}",
        label_visibility="collapsed",
    )
    return selection or default


@contextmanager
def section(title: str, key: str, side_ratio: int = 1, main_ratio: int = 3):
    """
    Yields (side_col, main_col, view) so the caller can:
      - put filters + the icon toggle in side_col
      - render either a chart or a table in main_col based on `view`

    Usage:
        with section("שיעור ביטול לפי מחוז", key="drop_by_mahoz") as (side, main, view):
            with side:
                # filters
                min_n = st.slider(...)
            with main:
                if view == "chart":
                    st.plotly_chart(...)
                else:
                    st.dataframe(...)
    """
    st.markdown(f"##### {title}")
    side, main = st.columns([side_ratio, main_ratio])
    with side:
        yield_view_placeholder = st.container()
    view = None
    with side:
        # rendered after the yield: caller places filters first, then we place toggle at the bottom
        pass
    # We need a two-pass approach: run the with-block, but caller might place widgets
    # before the toggle. Simplest: place the toggle at the top of side_col.
    with side:
        view = view_toggle(key)
        st.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)
    try:
        yield side, main, view
    finally:
        pass


def rtl_slider(label, min_value, max_value, value, step=1, key=None):
    """A slider that reads right-to-left: the smallest value sits on the right.

    st.slider is left-to-right only (min on the left), which looks reversed in
    this Hebrew layout, and mirroring it with CSS flips the picture but not the
    mouse.  A select_slider over the values in descending order is drawn the
    right way and still drags correctly.  `value` may be a number or a
    (low, high) tuple; the result has the same shape.
    """
    opts = set(range(min_value, max_value + 1, step)) | {min_value, max_value}
    if isinstance(value, tuple):
        opts |= set(value)
        default = (value[1], value[0])
    else:
        opts.add(value)
        default = value
    options = sorted(opts, reverse=True)
    picked = st.select_slider(label, options=options, value=default, key=key)
    if isinstance(picked, tuple):
        return tuple(sorted(picked))
    return picked


def styled_dataframe(df, **kwargs):
    """Wrapper for st.dataframe with consistent defaults."""
    kwargs.setdefault("use_container_width", True)
    kwargs.setdefault("hide_index", True)
    return st.dataframe(df, **kwargs)


def download_button(df, filename: str, key: str = None):
    st.download_button(
        "הורדת CSV",
        df.to_csv(index=False).encode("utf-8-sig"),
        filename,
        "text/csv",
        key=key,
    )


def wrap_text(text, max_chars: int = 12) -> str:
    if not isinstance(text, str) or len(text) <= max_chars:
        return text
    words = text.split()
    if not words:
        return text
    lines, current = [], ""
    for w in words:
        candidate = f"{current} {w}".strip() if current else w
        if len(candidate) <= max_chars or not current:
            current = candidate
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    return "<br>".join(lines)


def wrap_x_labels(fig, max_chars: int = 12):
    """Insert <br> into long string x-axis categories so labels stay horizontal."""
    seen, order = set(), []
    for tr in fig.data:
        xs = getattr(tr, "x", None)
        if xs is None:
            continue
        for v in xs:
            if isinstance(v, str) and v not in seen:
                seen.add(v)
                order.append(v)
    if not order:
        return fig
    fig.update_xaxes(
        tickmode="array",
        tickvals=order,
        ticktext=[wrap_text(v, max_chars) for v in order],
    )
    return fig


# ---------------------------------------------------------------------------
# Variable glossary.  Keyed by COLUMN, not by label: the same word ("סטטוס")
# points to different columns in different tabs.  Wording follows the
# legend sheet (מקראה) of df_flat_anon_211026.xlsx.
# ---------------------------------------------------------------------------
VARIABLE_HELP = {
    "mahoz": ("מחוז", "המחוז שבו מתנהל התיק: באר שבע, חיפה, ירושלים או תל אביב."),
    "gender_label": ("מגדר", "מגדר החייב (גבר / אישה). 10 תיקים ללא מגדר בתיק אינם מוצגים בגרפי המגדר."),
    "year": ("שנת פתיחה", "השנה שבה ניתן צו פתיחת ההליכים (2020–2022)."),
    "age_bin": ("קבוצת גיל", "גיל החייב ביום פתיחת ההליך, בקבוצות של 10 שנים. \"לא ידוע\" — אין גיל בתיק."),
    "sector_label": ("מגזר", "האם החייב מהמגזר הערבי."),
    "siyua_label": ("סיוע משפטי", "האם התיק הוא תיק של הסיוע המשפטי (החייב מיוצג על ידי הסיוע המשפטי)."),
    "nechut_label": ("נכות כללית", "האם החייב מקבל קצבת נכות כללית."),
    "last_payment_bin": ("צו לפתיחת הליכים",
                         "גובה התשלום החודשי בצו התשלומים האחרון שנקבע לחייב — ולא בצו הראשון. "
                         "הצו יכול להשתנות במהלך ההליך, ולכן זה הסכום העדכני ביותר."),
    "income_salery_bin": ("קבוצת שכר", "הכנסות החייב ממשכורת (₪), בקבוצות. \"up to 0\" — אין הכנסה ממשכורת."),
    "outcome": ("סטטוס",
                "מצב התיק לפי סיבת הסגירה המתוקנת: הפטר, הפטר לאלתר, "
                "ביטול לפני צו שיקום (נשירה), ביטול לאחר צו שיקום, או תיק פתוח — עם צו שיקום או עדיין בשלב הביניים."),
    "status_d_15032026": ("סטטוס במערכת",
                          "סטטוס התיק במערכת ביום שליפת הנתונים (15.3.2026), לפני התיקון. "
                          "רוב התיקים הסגורים מופיעים בו רק כ\"סגור\"."),
    "duration_stage1_months": ("משך שלב ביניים",
                               "חודשים מצו פתיחת הליכים ועד צו שיקום או הפטר. לא כולל תיקים שבוטלו "
                               "לפני צו שיקום ותיקים שעדיין בשלב הביניים."),
    "is_dropout": ("שיעור נשירה",
                   "תיקים שבוטלו לפני צו שיקום, מתוך כל התיקים בסינון."),
    "is_closed": ("סגורים",
                  "תיקים שסטטוס המערכת שלהם הוא סגור, הפטר, הפטר לאלתר או ביטול."),
    "cases_2020": ("תיקים (נאמן)",
                   "מספר תיקי הנאמן מ־2020 ואילך — התיקים שעליהם מחושב שיעור הנשירה של הנאמן."),
    "dropout_rate_2020": ("שיעור נשירה (נאמן)",
                          "שיעור הביטולים מתוך תיקי הנאמן מ־2020 ואילך, כפי שמופיע בקובץ הנאמנים — "
                          "אותו מדד שבמצגת."),
    "pct_150": ("% תשלום ₪150", "אחוז התיקים של הנאמן עם צו תשלומים של 150 ₪."),
    "pct_arab": ("% ערבים", "אחוז התיקים של הנאמן שבהם החייב מהמגזר הערבי."),
    "pct_siyua": ("% סיוע משפטי", "אחוז התיקים של הנאמן שהם תיקי סיוע משפטי."),
}


def explain(column):
    """Short caption explaining the variable behind a picker's current choice."""
    entry = VARIABLE_HELP.get(column)
    if entry:
        st.caption(f"ℹ️ **{entry[0]}** — {entry[1]}")


def glossary():
    """Collapsible list of every variable the report uses."""
    with st.expander("📖 מילון משתנים — מה כל משתנה אומר"):
        st.markdown("\n".join(f"- **{name}** — {text}" for name, text in VARIABLE_HELP.values()))
