from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd
import requests


API_BASE_URL = "https://api.energy-charts.info"
BERLIN_TZ = "Europe/Berlin"
REQUEST_TIMEOUT = (5, 30)


class EnergyChartsError(RuntimeError):
    """Ein API-Aufruf oder eine API-Antwort konnte nicht verarbeitet werden."""


@dataclass(frozen=True)
class EnergySeries:
    frame: pd.DataFrame
    generated_at: pd.Timestamp | None
    available_until: pd.Timestamp | None
    unit: str | None
    license: str | None
    series_names: dict[str, str]


def _request_json(endpoint: str, params: dict[str, str] | None = None) -> dict[str, Any]:
    url = f"{API_BASE_URL}/v2/{endpoint}"
    try:
        response = requests.get(
            url,
            params=params,
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": "StromDashboard/1.0 (personal energy overview)"},
        )
    except requests.RequestException as exc:
        raise EnergyChartsError(f"Verbindung zur Energy-Charts-API fehlgeschlagen: {exc}") from exc

    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After", "unbekannt")
        raise EnergyChartsError(
            f"API-Anfragelimit erreicht. Bitte in {retry_after} Sekunden erneut versuchen."
        )
    if not response.ok:
        detail = response.text[:300].strip()
        raise EnergyChartsError(
            f"Energy-Charts-API antwortet mit HTTP {response.status_code}: {detail}"
        )

    try:
        payload = response.json()
    except requests.exceptions.JSONDecodeError as exc:
        raise EnergyChartsError("Die Energy-Charts-API hat kein gueltiges JSON geliefert.") from exc

    if not isinstance(payload, dict):
        raise EnergyChartsError("Unerwartetes Antwortformat der Energy-Charts-API.")
    if payload.get("detail"):
        raise EnergyChartsError(f"Energy-Charts-API: {payload['detail']}")
    return payload


def _timestamp(value: str | None) -> pd.Timestamp | None:
    if not value:
        return None
    parsed = pd.Timestamp(value)
    if parsed.tzinfo is None:
        return parsed.tz_localize(BERLIN_TZ)
    return parsed


def _to_series(payload: dict[str, Any]) -> EnergySeries:
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise EnergyChartsError("Die API-Antwort enthaelt keine Zeitreihe.")

    records: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("timestamp"):
            continue
        values = row.get("values")
        if not isinstance(values, dict):
            continue
        records.append({"timestamp": row["timestamp"], **values})

    frame = pd.DataFrame.from_records(records)
    if frame.empty:
        frame = pd.DataFrame(
            {"timestamp": pd.Series(dtype=f"datetime64[ns, {BERLIN_TZ}]")}
        )
    else:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], utc=True).dt.tz_convert(
            BERLIN_TZ
        )
        frame = frame.sort_values("timestamp").reset_index(drop=True)

    names = {
        item["id"]: item.get("name", item["id"])
        for item in payload.get("series", [])
        if isinstance(item, dict) and item.get("id")
    }

    return EnergySeries(
        frame=frame,
        generated_at=_timestamp(payload.get("generated_at")),
        available_until=_timestamp(payload.get("available_until")),
        unit=payload.get("unit"),
        license=payload.get("license") or payload.get("license_info"),
        series_names=names,
    )


def get_public_power(day: date) -> EnergySeries:
    payload = _request_json(
        "public_power",
        {"country": "de", "start": day.isoformat(), "end": day.isoformat()},
    )
    return _to_series(payload)


def get_cross_border(endpoint: str, day: date) -> EnergySeries:
    if endpoint not in {"cbpf", "cbet"}:
        raise ValueError(f"Unbekannter Grenzfluss-Endpunkt: {endpoint}")
    payload = _request_json(
        endpoint,
        {"country": "de", "start": day.isoformat(), "end": day.isoformat()},
    )
    return _to_series(payload)


def get_price_history(start: date, end: date) -> EnergySeries:
    payload = _request_json(
        "price",
        {"bzn": "DE-LU", "start": start.isoformat(), "end": end.isoformat()},
    )
    return _to_series(payload)


def get_current_price() -> EnergySeries:
    payload = _request_json("price_current", {"bzn": "DE-LU"})
    return _to_series(payload)


def get_frequency_window() -> EnergySeries:
    end = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    start = end - timedelta(minutes=15)
    payload = _request_json(
        "frequency",
        {
            "region": "DE-Freiburg",
            "start": start.isoformat().replace("+00:00", "Z"),
            "end": end.isoformat().replace("+00:00", "Z"),
        },
    )
    return _to_series(payload)
