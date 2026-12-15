from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Callable

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from strom_dashboard.api import (
    BERLIN_TZ,
    EnergyChartsError,
    EnergySeries,
    get_cross_border,
    get_current_price,
    get_frequency_window,
    get_price_history,
    get_public_power,
)
from strom_dashboard.metrics import (
    NON_GENERATION_SERIES,
    daily_trade_value_eur,
    eur_mwh_to_cent_kwh,
    generation_mw,
    import_value_eur,
    latest_row_at_or_before,
    price_assessment,
    same_slot_average,
)

GERMAN_SERIES_NAMES = {
    "hydro_run_of_river": "Laufwasserkraft",
    "biomass": "Biomasse",
    "fossil_brown_coal_lignite": "Braunkohle",
    "fossil_hard_coal": "Steinkohle",
    "fossil_oil": "Mineralöl",
    "fossil_coal_derived_gas": "Kohlegase",
    "fossil_gas": "Erdgas",
    "geothermal": "Geothermie",
    "hydro_water_reservoir": "Wasserkraft (Speicher)",
    "hydro_pumped_storage": "Pumpspeicher",
    "others": "Sonstige",
    "waste": "Abfall",
    "wind_offshore": "Wind offshore",
    "wind_onshore": "Wind onshore",
    "solar": "Solar",
}


st.set_page_config(
    page_title="Stromlage Deutschland",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    :root {
        --ink: #eaf3fb;
        --muted: #9cb1c5;
        --mint: #55e3c2;
        --line: rgba(143, 190, 211, .16);
    }
    .stApp {
        background:
            radial-gradient(ellipse at 78% -8%, rgba(54, 194, 179, .13), transparent 34rem),
            radial-gradient(ellipse at 0% 40%, rgba(60, 130, 205, .08), transparent 32rem),
            #07111f;
        color: var(--ink);
    }
    .block-container {padding: 2.2rem 2.5rem 4rem; max-width: 1640px;}
    [data-testid="stHeader"] {
        background: rgba(7, 17, 31, .62);
        backdrop-filter: blur(16px);
    }
    [data-testid="stToolbar"] {right: 1.5rem;}
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1b2c, #091522);
        border-right: 1px solid var(--line);
    }
    [data-testid="stSidebar"] > div {background: transparent;}
    h2, h3 {
        color: var(--ink);
        font-weight: 700;
        letter-spacing: -.025em;
    }
    h2 {margin-top: 1.3rem;}
    .hero-shell {
        position: relative;
        isolation: isolate;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 2rem;
        overflow: hidden;
        margin: 0 0 1.5rem;
        padding: clamp(1.5rem, 3vw, 2.6rem);
        border: 1px solid rgba(135, 205, 217, .2);
        border-radius: 28px;
        background: linear-gradient(112deg, rgba(17, 39, 59, .97), rgba(10, 24, 40, .9));
        box-shadow: 0 22px 65px rgba(0, 0, 0, .24), inset 0 1px rgba(255, 255, 255, .035);
        animation: rise-in .65s cubic-bezier(.2, .75, .25, 1) both;
    }
    .hero-shell::after {
        position: absolute;
        z-index: -1;
        top: -11rem;
        right: -5rem;
        width: 30rem;
        height: 30rem;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(51, 202, 180, .2), rgba(55, 143, 202, .06) 42%, transparent 70%);
        content: "";
        pointer-events: none;
    }
    .hero-copy {position: relative; z-index: 1;}
    .eyebrow {
        display: flex;
        align-items: center;
        gap: .65rem;
        margin-bottom: .7rem;
        color: #8debd9;
        font-size: .72rem;
        font-weight: 750;
        letter-spacing: .18em;
        text-transform: uppercase;
    }
    .page-title {
        margin: 0;
        color: #f3f8fc;
        font-size: clamp(2.4rem, 5vw, 4.1rem);
        font-weight: 760;
        letter-spacing: -.065em;
        line-height: 1;
    }
    .page-subtitle {
        max-width: 42rem;
        margin: .85rem 0 0;
        color: #afc2d2;
        font-size: 1.02rem;
        line-height: 1.6;
    }
    .hero-side {
        position: relative;
        z-index: 1;
        display: flex;
        flex: 0 0 auto;
        align-items: center;
        gap: .85rem;
        padding: .9rem 1.1rem;
        border: 1px solid rgba(134, 196, 209, .2);
        border-radius: 16px;
        background: rgba(7, 19, 32, .55);
        color: #c4d6e4;
        font-size: .78rem;
        font-weight: 650;
        letter-spacing: .04em;
    }
    .live-dot {
        width: .56rem;
        height: .56rem;
        flex: 0 0 auto;
        border-radius: 50%;
        background: var(--mint);
        box-shadow: 0 0 0 4px rgba(85, 227, 194, .12), 0 0 16px rgba(85, 227, 194, .8);
        animation: dot-breathe 2.4s ease-in-out infinite;
    }
    .section-kicker {color: var(--muted); margin-top: -.5rem; margin-bottom: .8rem; line-height: 1.7;}
    [data-testid="stMetric"] {
        min-height: 108px;
        padding: 1rem 1.05rem;
        border: 1px solid var(--line);
        border-radius: 18px;
        background: linear-gradient(145deg, rgba(19, 41, 61, .94), rgba(11, 26, 42, .94));
        box-shadow: 0 10px 28px rgba(0, 0, 0, .14), inset 0 1px rgba(255, 255, 255, .035);
        transition: transform .24s ease, border-color .24s ease, box-shadow .24s ease;
        animation: rise-in .55s cubic-bezier(.2, .75, .25, 1) both;
    }
    [data-testid="stMetric"]:hover {
        transform: translateY(-4px);
        border-color: rgba(85, 227, 194, .42);
        box-shadow: 0 16px 36px rgba(0, 0, 0, .24), 0 0 24px rgba(55, 200, 178, .08);
    }
    [data-testid="stMetricLabel"] {color: #a9bfd1; font-size: .82rem; font-weight: 650;}
    [data-testid="stMetricValue"] {
        color: #f1f8fb;
        font-size: clamp(1.35rem, 2vw, 1.85rem);
        font-weight: 720;
    }
    [data-testid="stMetricDelta"] {font-size: .8rem;}
    [data-testid="stPlotlyChart"] {
        border: 1px solid rgba(136, 182, 203, .12);
        border-radius: 20px;
        background: linear-gradient(145deg, rgba(14, 29, 46, .48), rgba(8, 20, 34, .3));
        box-shadow: 0 14px 38px rgba(0, 0, 0, .13);
        transition: border-color .25s ease, box-shadow .25s ease;
    }
    [data-testid="stPlotlyChart"]:hover {
        border-color: rgba(102, 201, 242, .27);
        box-shadow: 0 18px 42px rgba(0, 0, 0, .2), 0 0 26px rgba(102, 201, 242, .05);
    }
    [data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 16px;
        background: rgba(11, 25, 40, .68);
    }
    [data-testid="stAlert"] {border-radius: 16px; border: 1px solid rgba(240, 191, 107, .22);}
    [data-testid="stMarkdownContainer"] p {line-height: 1.65;}
    [data-testid="stCaptionContainer"] {color: #8ea5b8;}
    [data-testid="stSelectbox"] [data-baseweb="select"] > div {
        border-color: var(--line);
        border-radius: 12px;
        background: rgba(12, 27, 43, .9);
    }
    button[kind="secondary"] {
        border: 1px solid var(--line);
        border-radius: 12px;
        transition: transform .2s ease, border-color .2s ease, background .2s ease;
    }
    button[kind="secondary"]:hover {
        transform: translateY(-1px);
        border-color: rgba(85, 227, 194, .45);
        background: rgba(85, 227, 194, .08);
    }
    .source-note {font-size: .8rem; color: #8ea5b8;}
    @keyframes rise-in {
        from {opacity: 0; transform: translateY(12px);}
        to {opacity: 1; transform: translateY(0);}
    }
    @keyframes dot-breathe {
        0%, 100% {box-shadow: 0 0 0 4px rgba(85, 227, 194, .1), 0 0 12px rgba(85, 227, 194, .55);}
        50% {box-shadow: 0 0 0 7px rgba(85, 227, 194, .04), 0 0 19px rgba(85, 227, 194, .9);}
    }
    @media (max-width: 760px) {
        .block-container {padding: 1.2rem 1rem 3rem;}
        .hero-shell {align-items: flex-start; flex-direction: column; border-radius: 22px;}
        .hero-side {font-size: .7rem;}
        [data-testid="stMetric"] {min-height: 94px; padding: .8rem;}
    }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            scroll-behavior: auto !important;
            animation-duration: .01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: .01ms !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=900, show_spinner=False)
def cached_power(day: date) -> EnergySeries:
    return get_public_power(day)


@st.cache_data(ttl=900, show_spinner=False)
def cached_flows(endpoint: str, day: date) -> EnergySeries:
    return get_cross_border(endpoint, day)


@st.cache_data(ttl=900, show_spinner=False)
def cached_price_history(start: date, end: date) -> EnergySeries:
    return get_price_history(start, end)


@st.cache_data(ttl=900, show_spinner=False)
def cached_current_price() -> EnergySeries:
    return get_current_price()


@st.cache_data(ttl=900, show_spinner=False)
def cached_frequency() -> EnergySeries:
    return get_frequency_window()


def fmt(value: float | int | None, digits: int = 0) -> str:
    if value is None or pd.isna(value):
        return "–"
    return f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_time(value: object) -> str:
    if value is None or pd.isna(value):
        return "kein Zeitstempel"
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize(BERLIN_TZ)
    else:
        timestamp = timestamp.tz_convert(BERLIN_TZ)
    return timestamp.strftime("%d.%m.%Y %H:%M")


def series_age_label(series: EnergySeries, now: pd.Timestamp) -> str:
    if series.available_until is None:
        return "Datenzeit unbekannt"
    age = now - series.available_until.tz_convert(BERLIN_TZ)
    if age.total_seconds() < 0:
        return f"verfügbar bis {fmt_time(series.available_until)}"
    minutes = int(age.total_seconds() // 60)
    if minutes < 1:
        return f"Stand {fmt_time(series.available_until)}"
    if minutes < 60:
        return f"Stand {fmt_time(series.available_until)} · {minutes} Min. alt"
    hours, remainder = divmod(minutes, 60)
    return f"Stand {fmt_time(series.available_until)} · {hours} Std. {remainder} Min. alt"


def timestamp_age_label(value: object, now: pd.Timestamp) -> str:
    if value is None or pd.isna(value):
        return "Zeitpunkt unbekannt"
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize(BERLIN_TZ)
    else:
        timestamp = timestamp.tz_convert(BERLIN_TZ)
    age = now - timestamp
    if age.total_seconds() < 0:
        return f"Zeitpunkt {fmt_time(timestamp)} liegt in der Zukunft"
    minutes = int(age.total_seconds() // 60)
    if minutes < 1:
        return f"{fmt_time(timestamp)} · aktuell"
    if minutes < 60:
        return f"{fmt_time(timestamp)} · {minutes} Min. alt"
    hours, remainder = divmod(minutes, 60)
    return f"{fmt_time(timestamp)} · {hours} Std. {remainder} Min. alt"


def safe_load(
    label: str,
    loader: Callable[[], EnergySeries],
    errors: dict[str, str],
) -> EnergySeries | None:
    try:
        return loader()
    except EnergyChartsError as exc:
        errors[label] = str(exc)
        return None


def generation_chart(power: EnergySeries) -> go.Figure | None:
    excluded = NON_GENERATION_SERIES
    production_ids = [
        series_id
        for series_id in power.series_names
        if series_id not in excluded and series_id in power.frame.columns
    ]
    if not production_ids:
        return None

    data = power.frame[["timestamp", *production_ids]].melt(
        id_vars="timestamp",
        var_name="series_id",
        value_name="Leistung (MW)",
    )
    data = data.dropna(subset=["Leistung (MW)"])
    if data.empty:
        return None
    data["Energieträger"] = data["series_id"].map(
        lambda series_id: GERMAN_SERIES_NAMES.get(
            series_id,
            power.series_names.get(series_id, series_id),
        )
    )
    total_generation = data.groupby("timestamp")["Leistung (MW)"].transform("sum")
    data["Anteil an Gesamterzeugung (%)"] = (
        data["Leistung (MW)"].div(total_generation.where(total_generation.ne(0))) * 100
    )
    energy_order = data["Energieträger"].drop_duplicates().tolist()
    area_figure = px.area(
        data,
        x="timestamp",
        y="Leistung (MW)",
        color="Energieträger",
        custom_data=["Anteil an Gesamterzeugung (%)"],
        category_orders={"Energieträger": energy_order},
        title="Erzeugung nach Energieträger",
    )
    area_figure.update_traces(
        hoveron="points",
        hovertemplate=(
            "<b>%{fullData.name}</b><br>"
            "%{x|%d.%m.%Y %H:%M}<br>"
            "Leistung: %{y:,.0f} MW<br>"
            "Anteil an Gesamterzeugung: %{customdata[0]:.1f}%<extra></extra>"
        ),
    )
    wide = (
        data.pivot(
            index="timestamp",
            columns="Energieträger",
            values="Leistung (MW)",
        )
        .reindex(columns=energy_order)
        .sort_index()
    )
    if len(wide.index) < 2:
        area_figure.update_layout(
            legend_title_text="",
            hovermode="closest",
            legend=dict(traceorder="reversed"),
            margin=dict(l=0, r=0, t=55, b=0),
            xaxis_title=None,
            yaxis_title="MW",
        )
        return area_figure

    share_by_source = data.pivot(
        index="timestamp",
        columns="Energieträger",
        values="Anteil an Gesamterzeugung (%)",
    ).reindex(index=wide.index, columns=energy_order)
    geometry_values = wide.fillna(0.0)
    lower_by_source = geometry_values.cumsum(axis=1) - geometry_values
    upper_by_source = geometry_values.cumsum(axis=1)
    timestamps = list(wide.index)
    source_traces = {trace.name: trace for trace in area_figure.data}
    figure = go.Figure(layout=area_figure.layout)

    # Split fills at slot midpoints because Plotly fill hover has no point index.
    for source in energy_order:
        source_trace = source_traces[source]
        lower = lower_by_source[source].to_numpy(dtype=float)
        upper = upper_by_source[source].to_numpy(dtype=float)
        values = wide[source].to_numpy(dtype=float)
        shares = share_by_source[source].to_numpy(dtype=float)

        for index, timestamp in enumerate(timestamps):
            if pd.isna(values[index]):
                continue

            if index == 0:
                interval = timestamps[1] - timestamp
                left_time = timestamp - interval / 2
                lower_left = lower[index] - (lower[index + 1] - lower[index]) / 2
                upper_left = upper[index] - (upper[index + 1] - upper[index]) / 2
            else:
                left_time = timestamps[index - 1] + (
                    timestamp - timestamps[index - 1]
                ) / 2
                lower_left = (lower[index - 1] + lower[index]) / 2
                upper_left = (upper[index - 1] + upper[index]) / 2

            if index == len(timestamps) - 1:
                interval = timestamp - timestamps[index - 1]
                right_time = timestamp + interval / 2
                lower_right = lower[index] + (lower[index] - lower[index - 1]) / 2
                upper_right = upper[index] + (upper[index] - upper[index - 1]) / 2
            else:
                right_time = timestamp + (timestamps[index + 1] - timestamp) / 2
                lower_right = (lower[index] + lower[index + 1]) / 2
                upper_right = (upper[index] + upper[index + 1]) / 2

            if max(upper_left - lower_left, upper_right - lower_right) <= 0:
                continue

            tooltip = (
                f"<b>{source}</b><br>"
                f"Messzeitpunkt: {fmt_time(timestamp)}<br>"
                f"Leistung: {fmt(values[index])} MW<br>"
                f"Anteil an Gesamterzeugung: {fmt(shares[index], 1)}%"
            )
            figure.add_trace(
                go.Scatter(
                    x=[left_time, right_time, right_time, left_time],
                    y=[lower_left, lower_right, upper_right, upper_left],
                    mode="lines",
                    line=dict(color=source_trace.line.color, width=0),
                    fill="toself",
                    fillcolor=source_trace.fillcolor,
                    hoveron="fills",
                    hoverinfo="text",
                    text=tooltip,
                    name=source,
                    legendgroup=source,
                    showlegend=False,
                )
            )

    for source in energy_order:
        source_trace = source_traces[source]
        figure.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                marker=dict(
                    color=source_trace.line.color,
                    symbol="square",
                    size=10,
                ),
                name=source,
                legendgroup=source,
                hoverinfo="skip",
                showlegend=True,
            )
        )

    figure.update_layout(
        legend_title_text="",
        hovermode="closest",
        legend=dict(traceorder="reversed", groupclick="togglegroup"),
        margin=dict(l=0, r=0, t=55, b=0),
        xaxis_title=None,
        yaxis_title="MW",
    )
    return figure


def price_chart(prices: EnergySeries, today: date) -> go.Figure | None:
    if prices.frame.empty or "day_ahead_price" not in prices.frame:
        return None
    today_data = prices.frame.loc[prices.frame["timestamp"].dt.date == today].dropna(
        subset=["day_ahead_price"]
    )
    if today_data.empty:
        return None
    figure = go.Figure()
    now = pd.Timestamp.now(tz=BERLIN_TZ)
    current_points = today_data.loc[today_data["timestamp"] <= now]
    future_points = today_data.loc[today_data["timestamp"] >= now.floor("15min")]
    if not current_points.empty:
        figure.add_trace(
            go.Scatter(
                x=current_points["timestamp"],
                y=current_points["day_ahead_price"],
                mode="lines+markers",
                name="Vergangene Intervalle",
                line=dict(color="#40c4a0", width=2.5),
                marker=dict(size=4),
                hovertemplate="%{x|%H:%M} · %{y:.2f} €/MWh<extra></extra>",
            )
        )
    if not future_points.empty:
        figure.add_trace(
            go.Scatter(
                x=future_points["timestamp"],
                y=future_points["day_ahead_price"],
                mode="lines+markers",
                name="Day-ahead · noch ausstehend",
                line=dict(color="#40c4a0", width=2.5, dash="dash"),
                marker=dict(size=4, symbol="circle-open"),
                hovertemplate="%{x|%H:%M} · %{y:.2f} €/MWh<extra></extra>",
            )
        )
    figure.update_layout(
        title="Tagesverlauf · Viertelstundenpreise",
        hovermode="x unified",
        margin=dict(l=0, r=0, t=55, b=0),
        xaxis_title=None,
        yaxis_title="EUR/MWh",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    figure.add_vline(x=now, line_dash="dot", line_color="#e7a74f", opacity=0.65)
    figure.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#dce8f1",
    )
    return figure


def frequency_chart(frequency: EnergySeries) -> go.Figure | None:
    if frequency.frame.empty or "frequency" not in frequency.frame:
        return None
    data = frequency.frame.dropna(subset=["frequency"])
    if data.empty:
        return None
    figure = px.line(
        data,
        x="timestamp",
        y="frequency",
        labels={"frequency": "Hz", "timestamp": "Zeit"},
        title="Netzfrequenz · letzte 15 Minuten",
    )
    figure.add_hline(y=50, line_dash="dash", line_color="#e7a74f")
    figure.update_traces(line_color="#5aa9e6")
    figure.update_layout(
        margin=dict(l=0, r=0, t=55, b=0),
        xaxis_title=None,
        yaxis_title="Hz",
    )
    return figure


def make_flow_table(
    trading_row: pd.Series | None,
    physical_row: pd.Series | None,
    names: dict[str, str],
    spot_price: float | None,
) -> pd.DataFrame:
    if trading_row is None:
        return pd.DataFrame()
    rows: list[dict[str, object]] = []
    for country_id, country_name in names.items():
        if country_id == "sum":
            continue
        traded_gw = trading_row.get(country_id)
        if pd.isna(traded_gw):
            continue
        physical_gw = physical_row.get(country_id) if physical_row is not None else None
        import_value = import_value_eur(traded_gw, spot_price) if spot_price is not None else None
        direction = "Import" if float(traded_gw) > 0 else "Export"
        rows.append(
            {
                "Land": COUNTRY_NAMES_DE.get(country_id, country_name),
                "Handel": direction,
                "Geplant (MW)": float(traded_gw) * 1000,
                "Physischer Fluss (MW)": (
                    float(physical_gw) * 1000 if pd.notna(physical_gw) else None
                ),
                "Importwert je 15 Min. (€)": import_value,
            }
        )
    if not rows:
        return pd.DataFrame()
    result = pd.DataFrame(rows)
    return result.sort_values("Geplant (MW)", ascending=False).reset_index(drop=True)


COUNTRY_COORDINATES = {
    "denmark": (9.5, 55.8),
    "netherlands": (5.4, 52.3),
    "belgium": (4.8, 50.8),
    "luxembourg": (6.1, 49.8),
    "france": (7.5, 48.4),
    "switzerland": (8.5, 47.1),
    "austria": (13.0, 47.6),
    "czech_republic": (14.5, 49.8),
    "poland": (16.4, 52.3),
}
COUNTRY_NAMES_DE = {
    "denmark": "Dänemark",
    "netherlands": "Niederlande",
    "belgium": "Belgien",
    "luxembourg": "Luxemburg",
    "france": "Frankreich",
    "switzerland": "Schweiz",
    "austria": "Österreich",
    "czech_republic": "Tschechien",
    "poland": "Polen",
    "norway": "Norwegen",
    "sweden": "Schweden",
}
COUNTRY_CODES = {
    "denmark": "DK",
    "netherlands": "NL",
    "belgium": "BE",
    "luxembourg": "LU",
    "france": "FR",
    "switzerland": "CH",
    "austria": "AT",
    "czech_republic": "CZ",
    "poland": "PL",
}


def flow_map_chart(
    trading_row: pd.Series | None,
    physical_row: pd.Series | None,
    series_names: dict[str, str],
) -> go.Figure:
    figure = go.Figure()
    central_lon, central_lat = 10.45, 51.16
    hover_text: list[str] = []
    labels: list[str] = []
    latitudes: list[float] = []
    longitudes: list[float] = []
    marker_colors: list[str] = []
    marker_sizes: list[float] = []

    for country_id, (longitude, latitude) in COUNTRY_COORDINATES.items():
        if country_id not in series_names:
            continue
        scheduled_gw = (
            trading_row.get(country_id)
            if trading_row is not None
            else None
        )
        physical_gw = (
            physical_row.get(country_id)
            if physical_row is not None
            else None
        )
        importing = pd.notna(scheduled_gw) and float(scheduled_gw) > 0
        exporting = pd.notna(scheduled_gw) and float(scheduled_gw) < 0
        flow_color = "#54d6a5" if importing else "#f0a36d" if exporting else "#70869a"
        scheduled_mw = float(scheduled_gw) * 1000 if pd.notna(scheduled_gw) else None
        physical_mw = float(physical_gw) * 1000 if pd.notna(physical_gw) else None
        direction = (
            "Import nach Deutschland"
            if importing
            else "Export aus Deutschland"
            if exporting
            else "Ausgeglichener Fluss"
        )
        labels.append(
            f"{COUNTRY_CODES[country_id]}<br>"
            f"{fmt(abs(scheduled_mw)) if scheduled_mw is not None else '–'}"
        )
        latitudes.append(latitude)
        longitudes.append(longitude)
        marker_colors.append(flow_color)
        marker_sizes.append(
            9 + min(abs(scheduled_mw or 0) / 1500, 10)
        )
        physical_label = (
            f"{fmt(physical_mw)} MW" if physical_mw is not None else "keine Messung"
        )
        hover_text.append(
            f"<b>{COUNTRY_NAMES_DE[country_id]}</b><br>{direction}"
            f"<br>Geplant: {fmt(scheduled_mw) if scheduled_mw is not None else '–'} MW"
            f"<br>Physisch: {physical_label}"
        )
        if scheduled_mw is not None:
            width = 1.2 + min(abs(scheduled_mw) / 1000, 3.2)
            figure.add_trace(
                go.Scattergeo(
                    lon=[central_lon, longitude],
                    lat=[central_lat, latitude],
                    mode="lines",
                    line=dict(color=flow_color, width=width),
                    opacity=0.52,
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

    if latitudes:
        figure.add_trace(
            go.Scattergeo(
                lon=longitudes,
                lat=latitudes,
                mode="markers+text",
                text=labels,
                textposition="top center",
                textfont=dict(size=9, color="#dce8f1"),
                hovertext=hover_text,
                hoverinfo="text",
                marker=dict(
                    size=marker_sizes,
                    color=marker_colors,
                    line=dict(color="#e1edf5", width=1),
                    opacity=0.95,
                ),
                showlegend=False,
            )
        )

    figure.add_trace(
        go.Scattergeo(
            lon=[central_lon],
            lat=[central_lat],
            mode="markers+text",
            text=["DE"],
            textposition="bottom center",
            textfont=dict(size=13, color="#ffffff", family="Arial Black"),
            hovertext=["Deutschland · Stromsystem"],
            hoverinfo="text",
            marker=dict(
                size=23,
                color="#3e9ee8",
                symbol="circle",
                line=dict(color="#d8efff", width=2),
            ),
            showlegend=False,
        )
    )
    figure.update_geos(
        scope="europe",
        projection_type="mercator",
        center=dict(lon=10.4, lat=51.1),
        lataxis_range=[45.5, 57.5],
        lonaxis_range=[3.0, 19.5],
        showland=True,
        landcolor="#1a2a3a",
        showocean=True,
        oceancolor="#101b28",
        showcountries=True,
        countrycolor="#3a4b5c",
        showcoastlines=True,
        coastlinecolor="#45596c",
        bgcolor="rgba(0,0,0,0)",
        resolution=50,
    )
    figure.update_layout(
        height=480,
        margin=dict(l=0, r=0, t=8, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#dce8f1",
        showlegend=False,
        geo=dict(
            showframe=False,
            fitbounds=False,
        ),
    )
    return figure


def current_import_totals(
    trading_row: pd.Series | None,
    country_ids: list[str],
) -> tuple[float, float]:
    if trading_row is None:
        return 0.0, 0.0
    scheduled_import = 0.0
    scheduled_export = 0.0
    for country_id in country_ids:
        if country_id == "sum":
            continue
        flow = trading_row.get(country_id)
        if pd.isna(flow):
            continue
        scheduled_import += max(float(flow), 0.0) * 1000
        scheduled_export += max(-float(flow), 0.0) * 1000
    return scheduled_import, scheduled_export


def render_dashboard() -> None:
    now = pd.Timestamp.now(tz=BERLIN_TZ)
    today = now.date()
    lookback_days = int(st.session_state.get("lookback_days", 30))
    price_start = today - timedelta(days=90)
    errors: dict[str, str] = {}

    with st.spinner("Aktuelle Energiedaten werden geladen …"):
        power = safe_load("Erzeugung und Verbrauch", lambda: cached_power(today), errors)
        trading = safe_load(
            "Geplante Länderflüsse", lambda: cached_flows("cbet", today), errors
        )
        physical = safe_load(
            "Physische Länderflüsse", lambda: cached_flows("cbpf", today), errors
        )
        price_history = safe_load(
            "Börsenpreisverlauf",
            lambda: cached_price_history(price_start, today),
            errors,
        )
        current_price_data = safe_load(
            "Aktueller Börsenpreis", cached_current_price, errors
        )
        frequency = safe_load("Netzfrequenz", cached_frequency, errors)

    if errors:
        for source, message in errors.items():
            st.warning(f"**{source}:** {message}")

    price_row = None
    current_price: float | None = None
    if current_price_data is not None:
        price_row = latest_row_at_or_before(
            current_price_data.frame,
            now,
            ("day_ahead_price",),
        )
        if price_row is not None and pd.notna(price_row.get("day_ahead_price")):
            current_price = float(price_row["day_ahead_price"])

    price_timestamp = price_row["timestamp"] if price_row is not None else None
    average_price = None
    if price_history is not None and price_timestamp is not None:
        average_price = same_slot_average(
            price_history.frame,
            price_timestamp,
            lookback_days,
        )

    power_row = (
        latest_row_at_or_before(power.frame, now, ("load",))
        if power is not None
        else None
    )
    generation = None
    load = None
    own_share = None
    if power is not None and power_row is not None:
        generation_ids = [
            series_id
            for series_id in power.series_names
            if series_id in power.frame.columns
        ]
        generation = generation_mw(power_row, generation_ids)
        load_value = power_row.get("load")
        if pd.notna(load_value):
            load = float(load_value)
        if generation is not None and load and load > 0:
            own_share = generation / load * 100
    renewables_share = None
    if power_row is not None and pd.notna(power_row.get("renewable_share_of_load")):
        renewables_share = float(power_row["renewable_share_of_load"])

    trading_row = (
        latest_row_at_or_before(trading.frame, now, ("sum",))
        if trading is not None
        else None
    )
    physical_row = (
        latest_row_at_or_before(physical.frame, now, ("sum",))
        if physical is not None
        else None
    )
    net_flow_gw = (
        float(trading_row["sum"])
        if trading_row is not None and pd.notna(trading_row.get("sum"))
        else None
    )
    country_ids = list(trading.series_names) if trading is not None else []
    imported_mw, exported_mw = current_import_totals(trading_row, country_ids)
    hourly_import_cost = (
        imported_mw * current_price if current_price is not None else None
    )
    daily_import_cost = None
    daily_export_revenue = None
    if trading is not None and price_history is not None:
        daily_import_cost, daily_export_revenue = daily_trade_value_eur(
            trading.frame,
            price_history.frame,
            today,
            country_ids,
        )

    frequency_row = (
        latest_row_at_or_before(frequency.frame, now, ("frequency",))
        if frequency is not None
        else None
    )
    frequency_value = (
        float(frequency_row["frequency"])
        if frequency_row is not None and pd.notna(frequency_row.get("frequency"))
        else None
    )

    if power is not None and power_row is not None:
        if now - pd.Timestamp(power_row["timestamp"]) > pd.Timedelta(hours=1):
            st.warning(
                "Erzeugungs- und Verbrauchswerte sind älter als eine Stunde. "
                "Die Kennzahlen zeigen den letzten verfügbaren Messzeitpunkt."
            )
    metrics = st.columns(5)
    metrics[0].metric(
        "Netzfrequenz",
        f"{fmt(frequency_value, 3)} Hz" if frequency_value is not None else "–",
        help=(
            "1-Sekunden-Messung. Sollwert: 50 Hz; üblicher "
            "Frequenzqualitätsbereich: 49,95–50,05 Hz."
        ),
    )
    metrics[0].markdown(
        "**Netzfrequenz:** Schwingungen des Wechselstromnetzes pro Sekunde. "
        "Sollwert 50 Hz; Qualitätsbereich 49,95–50,05 Hz."
    )
    metrics[1].metric(
        "Verbrauch",
        f"{fmt(load)} MW" if load is not None else "–",
        help="Letzter verfügbarer Messwert des deutschen Stromverbrauchs.",
    )
    metrics[1].markdown(
        "**Verbrauch:** elektrische Leistung, die gerade in Deutschland genutzt wird."
    )
    metrics[2].metric(
        "Erzeugung",
        f"{fmt(generation)} MW" if generation is not None else "–",
        help="Summe der verfügbaren Erzeugungsarten, ohne Verbrauch und Grenzflüsse.",
    )
    metrics[2].markdown(
        "**Erzeugung:** Summe der Leistung aus den erfassten Kraftwerken und Anlagen."
    )
    net_flow_label = (
        "Nettoimport"
        if net_flow_gw is not None and net_flow_gw > 0
        else "Nettoexport"
        if net_flow_gw is not None and net_flow_gw < 0
        else "Nettofluss"
    )
    metrics[3].metric(
        net_flow_label,
        f"{fmt(abs(net_flow_gw) * 1000)} MW" if net_flow_gw is not None else "–",
        help="Geplanter kommerzieller Handel. Positive API-Werte sind Importe.",
    )
    metrics[3].markdown(
        "**Nettoimport/-export:** geplanter Handel über alle Grenzen; "
        "Import bedeutet Strom nach Deutschland, Export Strom ins Ausland."
    )
    metrics[4].metric(
        "Erneuerbare",
        f"{fmt(renewables_share, 1)} %" if renewables_share is not None else "–",
        help="Anteil erneuerbarer Energien am deutschen Stromverbrauch.",
    )
    metrics[4].markdown(
        "**Erneuerbare:** Anteil des Verbrauchs, der durch erneuerbare Quellen "
        "wie Wind, Sonne und Wasserkraft gedeckt wird."
    )
    if own_share is not None:
        st.progress(
            min(max(own_share, 0.0), 100.0) / 100,
            text=f"Eigenproduktion deckt {fmt(own_share, 1)} % des Verbrauchs",
        )
        st.markdown(
            "**Eigenproduktion:** Verhältnis von Erzeugung zu Verbrauch. "
            "Über 100 % heißt, dass mehr Strom erzeugt als verbraucht wird."
        )
        if own_share > 100:
            st.caption(
                "Die Eigenproduktion übersteigt den Verbrauch; die Überschussleistung "
                "kann exportiert oder anderweitig bilanziert werden."
            )
    if renewables_share is not None:
        st.progress(
            min(max(renewables_share, 0.0), 100.0) / 100,
            text=f"Erneuerbare decken {fmt(renewables_share, 1)} % des Verbrauchs",
        )
        st.markdown(
            "**Anteil erneuerbarer Energien:** erneuerbare Leistung geteilt "
            "durch den gesamten Stromverbrauch."
        )

    data_time = (
        timestamp_age_label(power_row["timestamp"], now)
        if power_row is not None
        else "keine aktuellen Erzeugungsdaten"
    )
    st.caption(f"Erzeugung und Verbrauch: {data_time}")
    st.markdown(
        "**Datenstand:** Zeitpunkt der letzten verfügbaren Messung. "
        "„x Min./Std. alt“ zeigt, wie viel Zeit seit dieser Messung vergangen ist."
    )

    map_column, cost_column = st.columns([1.55, 1], gap="large")
    with map_column:
        st.subheader("Strom über Deutschlands Grenzen")
        st.markdown(
            '<p class="section-kicker">Handelsfluss = vereinbarter Stromhandel; '
            'physischer Fluss = tatsächlich gemessene Leistung auf den Leitungen. '
            '<span style="color:#54d6a5">grün: Import</span> · '
            '<span style="color:#f0a36d">orange: Export</span>. '
            'MW (Megawatt) misst Leistung; die Linien zeigen Handelswege, '
            'keine exakten Leitungsverläufe. Länderwerte beim Überfahren.</p>',
            unsafe_allow_html=True,
        )
        if trading is not None:
            figure = flow_map_chart(
                trading_row,
                physical_row,
                trading.series_names,
            )
            st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})
            if trading_row is not None:
                st.caption(
                    "Handelsdaten: "
                    f"{timestamp_age_label(trading_row['timestamp'], now)}"
                )
            st.caption(
                "Die Karte zeigt Deutschlands neun direkte Nachbarländer; "
                "weitere Marktverbindungen sind in der Detailtabelle enthalten."
            )
            if physical_row is not None:
                st.caption(
                    "Physische Messwerte: "
                    f"{timestamp_age_label(physical_row['timestamp'], now)}"
                )
                if now - pd.Timestamp(physical_row["timestamp"]) > pd.Timedelta(hours=1):
                    st.info(
                        "Die Messwerte der physischen Flüsse sind verzögert; "
                        "die Kartenfarbe zeigt deshalb den geplanten Handel."
                    )
        else:
            st.info("Die Länderflüsse sind momentan nicht verfügbar.")

    with cost_column:
        st.subheader("Was kostet Strom?")
        st.metric(
            "Day-ahead-Börsenpreis",
            f"{fmt(current_price, 2)} €/MWh" if current_price is not None else "–",
            help="Großhandelspreis der Gebotszone DE-LU, nicht der Haushaltsstromtarif.",
        )
        st.markdown(
            "**Day-ahead:** am Vortag gehandelter Preis für Stromlieferung am "
            "jeweiligen Folgetag. **Gebotszone DE-LU** ist das gemeinsame "
            "Preisgebiet für Deutschland und Luxemburg. €/MWh = Euro pro "
            "Megawattstunde."
        )
        price_cent_kwh = eur_mwh_to_cent_kwh(current_price)
        st.metric(
            "Börsenpreis umgerechnet",
            f"{fmt(price_cent_kwh, 2)} ct/kWh" if price_cent_kwh is not None else "–",
            help=(
                "Umrechnung des Day-ahead-Preises: €/MWh ÷ 10 = ct/kWh. "
                "Das ist nur der Großhandelspreis, kein Endkundenpreis."
            ),
        )
        st.markdown(
            "**ct/kWh:** Cent pro Kilowattstunde, eine gebräuchliche Einheit "
            "für Haushaltsstrom. Die Umrechnung ändert nicht den Großhandelspreis "
            "in einen Haushaltstarif."
        )
        st.metric(
            "Importe zum aktuellen Preis",
            f"{fmt(hourly_import_cost)} €/h" if hourly_import_cost is not None else "–",
            help="Geplante Importe mit deutschem Börsenpreis bewertet; Schätzwert.",
        )
        st.markdown(
            "**Importe zum aktuellen Preis:** geschätzter Wert der geplanten "
            "Importleistung pro Stunde; €/h bedeutet Euro je Stunde. "
            "Das ist kein tatsächlich abgerechneter Betrag."
        )
        net_trade_value = (
            daily_import_cost - daily_export_revenue
            if daily_import_cost is not None and daily_export_revenue is not None
            else None
        )
        st.metric(
            "Netto-Handelswert seit Mitternacht",
            f"{fmt(net_trade_value)} €" if net_trade_value is not None else "–",
            help="Importkosten zum Börsenpreis abzüglich geschätzter Exporterlöse.",
        )
        st.markdown(
            "**Netto-Handelswert:** geschätzte Importkosten minus geschätzte "
            "Erlöse aus Exporten seit Tagesbeginn."
        )
        if current_price_data is not None:
            st.caption(f"Börsenpreis: {series_age_label(current_price_data, now)}")
        st.markdown(
            "**Spotmarkt:** kurzfristiger Großhandel für Stromlieferungen. "
            "Die angezeigten Importkosten sind eine Schätzung aus geplanten "
            "Handelsflüssen und Börsenpreisen, keine Abrechnung."
        )
        if price_history is not None and price_history.license:
            st.caption(
                f"Quelle/Lizenz: {price_history.license}. "
                "CC BY 4.0 erlaubt Weiterverwendung mit Namensnennung."
            )

    if current_price is not None and average_price is not None:
        assessment, difference = price_assessment(current_price, average_price)
        st.subheader("Ist Strom gerade teuer oder günstig?")
        price_metrics = st.columns(3)
        price_metrics[0].metric("Einordnung", assessment)
        price_metrics[0].markdown(
            "**Einordnung:** Vergleich des aktuellen Börsenpreises mit dem "
            "Durchschnitt desselben Tageszeitraums."
        )
        price_metrics[1].metric(
            f"{lookback_days}-Tage-Mittel, gleicher Zeitslot",
            f"{fmt(average_price, 2)} €/MWh",
        )
        price_metrics[1].markdown(
            "**Gleicher Zeitslot:** Durchschnitt der Preise zur selben "
            "Viertelstunde an den gewählten vergangenen Tagen."
        )
        price_metrics[2].metric("Abweichung", f"{fmt(difference, 2)} €/MWh")
        price_metrics[2].markdown(
            "**Abweichung:** aktueller Preis minus Vergleichsdurchschnitt; "
            "ein positiver Wert bedeutet teurer."
        )
    elif current_price is not None:
        st.info("Für den aktuellen Viertelstunden-Zeitslot liegen noch keine Vergleichswerte vor.")

    st.subheader("Börsenpreis heute")
    st.markdown(
        '<p class="section-kicker">Viertelstundenpreis = Preis für ein '
        '15-Minuten-Lieferintervall. Day-ahead-Preise werden am Vortag festgelegt; '
        'die gestrichelte Linie zeigt noch ausstehende Lieferintervalle. '
        'EUR/MWh bedeutet Euro pro Megawattstunde.</p>',
        unsafe_allow_html=True,
    )
    if price_history is not None:
        figure = price_chart(price_history, today)
        if figure is not None:
            st.plotly_chart(figure, width="stretch")
        else:
            st.info("Für heute ist noch kein Preisverlauf verfügbar.")
    if current_price is not None and average_price is not None:
        st.caption(
            f"Aktueller Zeitslot gegenüber den letzten {lookback_days} Tagen: "
            f"{fmt(difference, 2)} €/MWh."
        )

    generation_column, frequency_column = st.columns([1.5, 1], gap="large")
    with generation_column:
        st.subheader("Woraus wird Strom erzeugt?")
        st.markdown(
            "**Energieträger** bezeichnet die Quelle wie Wind, Solar oder Gas. "
            "Die farbigen Flächen zeigen deren Leistung (MW), nach Quelle "
            "zusammengefasst; der Anteil an der Gesamterzeugung erscheint beim "
            "Überfahren."
        )
        if power is not None:
            figure = generation_chart(power)
            if figure is not None:
                st.plotly_chart(figure, width="stretch")
            else:
                st.info("Für heute sind noch keine Erzeugungswerte verfügbar.")
            if power.available_until is not None:
                st.markdown(
                    "Werte sind je Energieträger zusammengefasst; es gibt keine "
                    "Live-Daten einzelner Kraftwerksblöcke. Letzter Zeitraum: "
                    f"{fmt_time(power.available_until)}."
                )
    with frequency_column:
        st.subheader("Netzfrequenz")
        st.markdown(
            "**Hz (Hertz)** bedeutet Schwingungen pro Sekunde. "
            "Die gestrichelte Linie markiert den Sollwert von 50 Hz. "
            "Im europäischen Verbundnetz gilt 49,95–50,05 Hz als "
            "Frequenzqualitätsbereich; kleine Abweichungen werden automatisch "
            "durch Regelreserven ausgeglichen."
        )
        st.markdown(
            "**Bei starkem Absinken:** Im Bereich von etwa 49–48 Hz können "
            "Schutzsysteme stufenweise Verbraucher vom Netz trennen "
            "(Lastabwurf), um einen größeren Ausfall zu verhindern. Das ist ein "
            "ernster Netznotfall, aber keine feste Schwelle, ab der automatisch "
            "ein Blackout beginnt: Entscheidend sind Verlauf und Stabilität des "
            "gesamten Netzes. "
            "[EU-Regelung 2017/2196, Artikel 15]"
            "(https://eur-lex.europa.eu/eli/reg/2017/2196/oj). "
            "Der Qualitätsbereich folgt der "
            "[EU-Regelung 2017/1485, Artikel 127]"
            "(https://eur-lex.europa.eu/eli/reg/2017/1485/oj)."
        )
        if frequency is not None:
            figure = frequency_chart(frequency)
            if figure is not None:
                st.plotly_chart(figure, width="stretch")
            else:
                st.info("Für die Frequenz ist derzeit kein Messwert verfügbar.")
        if frequency_row is not None:
            st.caption(
                f"Messung: {timestamp_age_label(frequency_row['timestamp'], now)}"
            )

    st.subheader("Länderflüsse als Tabelle")
    st.markdown(
        "**Land** ist der Handelspartner. **Handel** gibt Import oder Export an. "
        "**Geplant (MW)** ist die vereinbarte Leistung; **Physischer Fluss (MW)** "
        "ist die gemessene Leistung. **Importwert je 15 Min. (€)** schätzt den "
        "Wert eines Importintervalls zum Börsenpreis."
    )
    st.markdown(
        "**Nicht benachbarte Länder:** Der europäische Strommarkt ist vernetzt. "
        "Stromhandel kann über gekoppelte Märkte auch mit weiter entfernten Ländern "
        "vereinbart werden; die Energie kann dabei durch andere Länder transitieren. "
        "Der Handelswert bezeichnet also keine direkte Leitung zwischen Deutschland "
        "und diesem Land. Der tatsächliche Strom verteilt sich nach den Eigenschaften "
        "des Netzes und kann deshalb von der Handelsvereinbarung abweichen."
    )
    if trading is not None:
        table = make_flow_table(
            trading_row,
            physical_row,
            trading.series_names,
            current_price,
        )
        if table.empty:
            st.info("Für den aktuellen Zeitraum sind keine Länderwerte verfügbar.")
        else:
            display = table.copy()
            for column in ("Geplant (MW)", "Physischer Fluss (MW)"):
                display[column] = display[column].map(
                    lambda value: fmt(value) if pd.notna(value) else "–"
                )
            display["Importwert je 15 Min. (€)"] = display[
                "Importwert je 15 Min. (€)"
            ].map(lambda value: fmt(value, 2) if pd.notna(value) else "–")
            table_height = 38 + (len(display) * 35)
            st.dataframe(
                display,
                hide_index=True,
                width="stretch",
                height=table_height,
                column_config={
                    "Land": st.column_config.TextColumn(
                        "Land", help="Nachbarland oder weiterer Handelspartner."
                    ),
                    "Handel": st.column_config.TextColumn(
                        "Handel", help="Import = Strom nach Deutschland; Export = Strom ins Ausland."
                    ),
                    "Geplant (MW)": st.column_config.TextColumn(
                        "Geplant (MW)",
                        help="Vereinbarte Handelsleistung in Megawatt."
                    ),
                    "Physischer Fluss (MW)": st.column_config.TextColumn(
                        "Physischer Fluss (MW)",
                        help="Auf den Leitungen gemessene Leistung in Megawatt."
                    ),
                    "Importwert je 15 Min. (€)": st.column_config.TextColumn(
                        "Importwert je 15 Min. (€)",
                        help="Geschätzter Wert der Importe in einem 15-Minuten-Intervall."
                    ),
                },
            )
    else:
        st.info("Länderflüsse sind momentan nicht verfügbar.")
    st.caption(
        "Positive Handelswerte = Import nach Deutschland, negative Werte = Export. "
        "Physische Flüsse und kommerzielle Handelswerte sind unterschiedliche Messgrößen."
    )

    st.markdown(
        '<p class="source-note">Daten: Energy-Charts (Fraunhofer ISE), Börsenpreise '
        'aus SMARD/Bundesnetzagentur. Datenstände unterscheiden sich je Quelle; '
        'verzögerte Werte werden gekennzeichnet. Die Kartenlinien zeigen geplante '
        'Handelsflüsse, keine exakten Leitungsverläufe.</p>',
        unsafe_allow_html=True,
    )


st.markdown(
    '<section class="hero-shell">'
    '<div class="hero-copy">'
    '<div class="eyebrow"><span class="live-dot"></span> Energie · Markt · Deutschland</div>'
    '<h1 class="page-title">Stromlage Deutschland</h1>'
    '<p class="page-subtitle">Erzeugung, Verbrauch, Netz und Preise – '
    'verständlich auf einen Blick.</p>'
    '</div>'
    '<div class="hero-side"><span class="live-dot"></span>'
    '<span>Aktualisierung alle 15 Minuten</span></div>'
    '</section>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Einstellungen")
    st.selectbox(
        "Durchschnitt vergleichen mit",
        options=(7, 30, 90),
        format_func=lambda days: f"{days} Tagen (gleicher Viertelstunden-Zeitslot)",
        index=1,
        key="lookback_days",
    )
    st.markdown(
        "Legt fest, wie viele vergangene Tage für den Preisvergleich "
        "zur gleichen Viertelstunde herangezogen werden."
    )
    if st.button("Jetzt aktualisieren", width="stretch"):
        st.cache_data.clear()
        st.rerun()
    st.caption("Automatische Aktualisierung alle 15 Minuten, solange das Dashboard geöffnet ist.")
    st.divider()
    st.markdown(
        "**Hinweise**\n"
        "- Börsenpreis = Großhandelspreis, kein Endkundenpreis.\n"
        "- Datenquellen veröffentlichen Werte teilweise verzögert.\n"
        "- Importwerte sind eine Spotpreis-Schätzung."
    )


@st.fragment(run_every="15m")
def dashboard_fragment() -> None:
    render_dashboard()


dashboard_fragment()
