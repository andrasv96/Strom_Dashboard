from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd


NON_GENERATION_SERIES = {
    "cross_border_electricity_trading",
    "hydro_pumped_storage_consumption",
    "load",
    "residual_load",
    "renewable_share_of_generation",
    "renewable_share_of_load",
    "total_generation",
    "total_load",
}


def latest_row_at_or_before(
    frame: pd.DataFrame,
    moment: datetime | pd.Timestamp,
    required_columns: tuple[str, ...] = (),
) -> pd.Series | None:
    if frame.empty or "timestamp" not in frame.columns:
        return None

    target = pd.Timestamp(moment)
    if target.tzinfo is None:
        target = target.tz_localize("Europe/Berlin")
    else:
        target = target.tz_convert("Europe/Berlin")

    eligible = frame.loc[frame["timestamp"] <= target]
    if required_columns:
        existing = [column for column in required_columns if column in eligible.columns]
        if existing:
            eligible = eligible.dropna(subset=existing, how="all")
    if eligible.empty:
        return None
    return eligible.iloc[-1]


def generation_mw(row: pd.Series, generation_ids: list[str]) -> float | None:
    values: list[float] = []
    for series_id in generation_ids:
        if series_id in NON_GENERATION_SERIES or series_id not in row:
            continue
        value = row[series_id]
        if pd.notna(value):
            values.append(float(value))
    if not values:
        return None
    return sum(values)


def import_value_eur(flow_gw: Any, price_eur_mwh: Any) -> float | None:
    if pd.isna(flow_gw) or pd.isna(price_eur_mwh):
        return None
    imported_mw = max(float(flow_gw), 0.0) * 1000
    return imported_mw * 0.25 * float(price_eur_mwh)


def eur_mwh_to_cent_kwh(price_eur_mwh: Any) -> float | None:
    if pd.isna(price_eur_mwh):
        return None
    return float(price_eur_mwh) / 10


def daily_trade_value_eur(
    trading_frame: pd.DataFrame,
    price_frame: pd.DataFrame,
    day: date,
    country_ids: list[str],
) -> tuple[float | None, float | None]:
    if (
        trading_frame.empty
        or price_frame.empty
        or "timestamp" not in trading_frame
        or "timestamp" not in price_frame
        or "day_ahead_price" not in price_frame
    ):
        return None, None

    flow_ids = [
        country_id
        for country_id in country_ids
        if country_id != "sum" and country_id in trading_frame.columns
    ]
    if not flow_ids:
        return None, None

    flows = trading_frame.loc[
        trading_frame["timestamp"].dt.date == day,
        ["timestamp", *flow_ids],
    ]
    prices = price_frame.loc[
        price_frame["timestamp"].dt.date == day,
        ["timestamp", "day_ahead_price"],
    ]
    joined = flows.merge(prices, on="timestamp", how="inner").dropna(
        subset=["day_ahead_price"]
    )
    if joined.empty:
        return None, None

    country_values = joined[flow_ids]
    imports_gw = country_values.clip(lower=0).sum(axis=1)
    exports_gw = -country_values.clip(upper=0).sum(axis=1)
    prices_eur_mwh = joined["day_ahead_price"]
    import_cost = float((imports_gw * 1000 * 0.25 * prices_eur_mwh).sum())
    export_revenue = float((exports_gw * 1000 * 0.25 * prices_eur_mwh).sum())
    return import_cost, export_revenue


def same_slot_average(
    price_frame: pd.DataFrame,
    current_timestamp: datetime | pd.Timestamp,
    lookback_days: int,
) -> float | None:
    if price_frame.empty or "timestamp" not in price_frame or "day_ahead_price" not in price_frame:
        return None

    current = pd.Timestamp(current_timestamp)
    if current.tzinfo is None:
        current = current.tz_localize("Europe/Berlin")
    else:
        current = current.tz_convert("Europe/Berlin")

    timestamps = price_frame["timestamp"]
    start_date = (current - timedelta(days=lookback_days)).date()
    same_slot = (
        (timestamps.dt.date < current.date())
        & (timestamps.dt.date >= start_date)
        & (timestamps.dt.hour == current.hour)
        & (timestamps.dt.minute // 15 == current.minute // 15)
    )
    values = price_frame.loc[same_slot, "day_ahead_price"].dropna()
    if values.empty:
        return None
    return float(values.mean())


def price_assessment(current_price: float, reference_price: float) -> tuple[str, float]:
    difference = current_price - reference_price
    threshold = max(5.0, abs(reference_price) * 0.10)
    if difference > threshold:
        return "Teurer als der Durchschnitt", difference
    if difference < -threshold:
        return "Günstiger als der Durchschnitt", difference
    return "Nahe am Durchschnitt", difference
