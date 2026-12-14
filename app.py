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
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 1.6rem; padding-bottom: 2rem;}
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(20, 42, 69, .9), rgba(15, 30, 50, .78));
        border: 1px solid rgba(119, 170, 212, .18);
        padding: 1rem 1.1rem;
        border-radius: 14px;
    }
    [data-testid="stMetricLabel"] {color: #a9bed3;}
    .source-note {font-size: .82rem; color: #a9b5c3;}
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
    figure = px.area(
        data,
        x="timestamp",
        y="Leistung (MW)",
        color="Energieträger",
        title="Erzeugung nach Energieträger",
    )
    figure.update_layout(
        legend_title_text="",
        hovermode="x unified",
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
    figure = px.line(
        today_data,
        x="timestamp",
        y="day_ahead_price",
        markers=True,
        title="Day-ahead-Börsenpreis heute",
        labels={"day_ahead_price": "EUR/MWh", "timestamp": "Uhrzeit"},
    )
    figure.update_traces(line_color="#40c4a0", marker_size=4)
    figure.update_layout(
        hovermode="x unified",
        margin=dict(l=0, r=0, t=55, b=0),
        xaxis_title=None,
        yaxis_title="EUR/MWh",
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
                "Land": country_name,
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

    top = st.columns(4)
    top[0].metric(
        "Netzfrequenz",
        f"{fmt(frequency_value, 3)} Hz" if frequency_value is not None else "–",
        help="1-Sekunden-Messung der kontinentaleuropäischen Netzfrequenz in Freiburg.",
    )
    top[1].metric(
        "Stromverbrauch",
        f"{fmt(load)} MW" if load is not None else "–",
        help="Letzter verfügbarer Messwert; Daten können zeitlich nachlaufen.",
    )
    top[2].metric(
        "Erzeugung Deutschland",
        f"{fmt(generation)} MW" if generation is not None else "–",
        help="Summe der verfügbaren Erzeugungsarten, ohne Verbrauch und Grenzflüsse.",
    )
    top[3].metric(
        "Day-ahead-Preis",
        f"{fmt(current_price, 2)} €/MWh" if current_price is not None else "–",
        help="Großhandels-Börsenpreis der Gebotszone DE-LU, kein Haushaltsstromtarif.",
    )

    if power is not None and power_row is not None:
        st.caption(
            f"Erzeugung/Verbrauch: {timestamp_age_label(power_row['timestamp'], now)}"
        )
        if now - pd.Timestamp(power_row["timestamp"]) > pd.Timedelta(hours=1):
            st.warning(
                "Erzeugungs- und Verbrauchswerte sind älter als eine Stunde. "
                "Die Kennzahlen zeigen den letzten verfügbaren Messzeitpunkt."
            )
    if current_price_data is not None:
        st.caption(f"Börsenpreis: {series_age_label(current_price_data, now)}")
    if frequency is not None and frequency_row is not None:
        st.caption(
            f"Frequenzmessung: {timestamp_age_label(frequency_row['timestamp'], now)}"
        )

    if generation is not None and load is not None and load > 0:
        first, second, third = st.columns(3)
        first.metric("Eigene Produktion / Verbrauch", f"{fmt(own_share, 1)} %")
        imported_mw = max(net_flow_gw or 0.0, 0.0) * 1000
        exported_mw = max(-(net_flow_gw or 0.0), 0.0) * 1000
        second.metric("Geplante Nettoimporte", f"{fmt(imported_mw)} MW")
        third.metric("Geplante Nettoexporte", f"{fmt(exported_mw)} MW")
        if trading_row is not None:
            st.caption(
                "Geplante Handelsflüsse: "
                f"{timestamp_age_label(trading_row['timestamp'], now)}"
            )
        st.caption(
            "Der Produktionsanteil kann über 100 % liegen, wenn Deutschland im selben "
            "Zeitraum netto exportiert. Handelsflüsse sind nicht dasselbe wie physische Flüsse."
        )

    if current_price is not None and average_price is not None:
        assessment, difference = price_assessment(current_price, average_price)
        st.subheader("Preis im Vergleich zum Durchschnitt")
        first, second, third = st.columns(3)
        first.metric("Einordnung", assessment)
        second.metric(f"{lookback_days}-Tage-Durchschnitt, gleicher Zeitslot", f"{fmt(average_price, 2)} €/MWh")
        third.metric("Abweichung", f"{fmt(difference, 2)} €/MWh")
    elif current_price is not None:
        st.info("Für den aktuellen Viertelstunden-Zeitslot liegen noch keine Vergleichswerte vor.")

    left, right = st.columns([1.25, 1])
    with left:
        st.subheader("Stromerzeugung")
        if power is not None:
            figure = generation_chart(power)
            if figure is not None:
                st.plotly_chart(figure, width="stretch")
            else:
                st.info("Für heute sind noch keine Erzeugungswerte verfügbar.")
            if power.available_until is not None:
                st.caption(
                    "Kraftwerksleistung ist nach Energieträger aggregiert; "
                    "keine Live-Daten einzelner Kraftwerksblöcke. "
                    f"Letzter Datenzeitpunkt: {fmt_time(power.available_until)}."
                )
    with right:
        st.subheader("Börsenpreis heute")
        if price_history is not None:
            figure = price_chart(price_history, today)
            if figure is not None:
                st.plotly_chart(figure, width="stretch")
            else:
                st.info("Für heute ist noch kein Preisverlauf verfügbar.")
        if price_history is not None and price_history.license:
            st.caption(f"Preisquelle/Lizenz: {price_history.license}")

    left, right = st.columns([1, 1])
    with left:
        st.subheader("Netzfrequenz")
        if frequency is not None:
            figure = frequency_chart(frequency)
            if figure is not None:
                st.plotly_chart(figure, width="stretch")
            else:
                st.info("Für die Frequenz ist derzeit kein Messwert verfügbar.")

    with right:
        st.subheader("Importe und Exporte nach Nachbarland")
        if trading is not None:
            table = make_flow_table(
                trading_row,
                physical_row,
                trading.series_names,
                current_price,
            )
            if table.empty:
                st.info("Für den aktuellen Zeitraum sind noch keine Länderflüsse verfügbar.")
            else:
                display = table.copy()
                for column in ("Geplant (MW)", "Physischer Fluss (MW)"):
                    display[column] = display[column].map(
                        lambda value: fmt(value) if pd.notna(value) else "–"
                    )
                display["Importwert je 15 Min. (€)"] = display[
                    "Importwert je 15 Min. (€)"
                ].map(lambda value: fmt(value, 2) if pd.notna(value) else "–")
                st.dataframe(display, hide_index=True, width="stretch")
                if trading_row is not None:
                    st.caption(
                        "Geplante Handelsflüsse: "
                        f"{timestamp_age_label(trading_row['timestamp'], now)}"
                    )
                if physical_row is not None:
                    st.caption(
                        "Physische Flüsse: "
                        f"{timestamp_age_label(physical_row['timestamp'], now)}"
                    )
                    if now - pd.Timestamp(physical_row["timestamp"]) > pd.Timedelta(hours=1):
                        st.warning(
                            "Die physischen Flüsse sind älter als eine Stunde; "
                            "ihre Daten können gegenüber den Handelswerten nachlaufen."
                        )
                st.caption(
                    "Positive Handelswerte = Import, negative = Export. "
                    "Importwert = geplanter Import × deutscher Day-ahead-Preis; "
                    "eine Näherung, keine tatsächliche Abrechnung. "
                    "Physische Flüsse können zeitlich verzögert sein."
                )
        else:
            st.info("Länderflüsse sind momentan nicht verfügbar.")

    st.markdown(
        '<p class="source-note">Daten: Energy-Charts (Fraunhofer ISE), Börsenpreise '
        'aus SMARD/Bundesnetzagentur. Werte können nachträglich korrigiert werden '
        'und werden nach Quellenverfügbarkeit angezeigt.</p>',
        unsafe_allow_html=True,
    )


st.title("⚡ Stromlage Deutschland")
st.markdown(
    "Erzeugung, Verbrauch, Grenzflüsse, Netzfrequenz und Day-ahead-Preise "
    "auf einen Blick."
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
