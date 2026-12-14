import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from strom_dashboard.metrics import (
    daily_trade_value_eur,
    eur_mwh_to_cent_kwh,
    generation_mw,
    import_value_eur,
    latest_row_at_or_before,
    price_assessment,
    same_slot_average,
)


class MetricsTests(unittest.TestCase):
    def test_latest_row_ignores_future_values(self) -> None:
        frame = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(
                    ["2026-12-14T10:00:00+01:00", "2026-12-14T10:15:00+01:00"]
                ),
                "load": [100.0, 200.0],
            }
        )
        row = latest_row_at_or_before(
            frame,
            datetime(2026, 12, 14, 10, 5, tzinfo=ZoneInfo("Europe/Berlin")),
            ("load",),
        )
        self.assertIsNotNone(row)
        self.assertEqual(row["load"], 100.0)

    def test_generation_sum_excludes_load_and_cross_border_trade(self) -> None:
        row = pd.Series(
            {
                "wind_onshore": 300.0,
                "fossil_gas": 100.0,
                "load": 450.0,
                "cross_border_electricity_trading": -50.0,
            }
        )
        self.assertEqual(
            generation_mw(
                row,
                [
                    "wind_onshore",
                    "fossil_gas",
                    "load",
                    "cross_border_electricity_trading",
                ],
            ),
            400.0,
        )

    def test_import_value_uses_only_positive_quarter_hour_flow(self) -> None:
        self.assertEqual(import_value_eur(2.0, 100.0), 50_000.0)
        self.assertEqual(import_value_eur(-2.0, 100.0), 0.0)

    def test_spot_price_conversion_from_eur_mwh_to_cent_kwh(self) -> None:
        self.assertAlmostEqual(eur_mwh_to_cent_kwh(254.2), 25.42)
        self.assertIsNone(eur_mwh_to_cent_kwh(None))

    def test_daily_trade_value_separates_import_cost_and_export_revenue(self) -> None:
        timestamps = pd.to_datetime(
            ["2026-12-14T10:00:00+01:00", "2026-12-14T10:15:00+01:00"]
        )
        trading = pd.DataFrame(
            {"timestamp": timestamps, "france": [2.0, -1.0], "sum": [2.0, -1.0]}
        )
        prices = pd.DataFrame(
            {"timestamp": timestamps, "day_ahead_price": [100.0, 200.0]}
        )
        self.assertEqual(
            daily_trade_value_eur(
                trading,
                prices,
                datetime(2026, 12, 14).date(),
                ["france", "sum"],
            ),
            (50_000.0, 50_000.0),
        )

    def test_same_slot_average_uses_only_prior_matching_quarter_hours(self) -> None:
        frame = pd.DataFrame(
            {
                "timestamp": pd.to_datetime(
                    [
                        "2026-12-12T10:30:00+01:00",
                        "2026-12-13T10:30:00+01:00",
                        "2026-12-13T10:45:00+01:00",
                        "2026-12-14T10:30:00+01:00",
                    ]
                ),
                "day_ahead_price": [100.0, 200.0, 900.0, 500.0],
            }
        )
        average = same_slot_average(
            frame,
            datetime(2026, 12, 14, 10, 30, tzinfo=ZoneInfo("Europe/Berlin")),
            7,
        )
        self.assertEqual(average, 150.0)

    def test_price_assessment_uses_absolute_floor_and_percentage_threshold(self) -> None:
        self.assertEqual(
            price_assessment(120.0, 100.0)[0],
            "Teurer als der Durchschnitt",
        )
        self.assertEqual(
            price_assessment(80.0, 100.0)[0],
            "Günstiger als der Durchschnitt",
        )
        self.assertEqual(
            price_assessment(102.0, 100.0)[0],
            "Nahe am Durchschnitt",
        )

if __name__ == "__main__":
    unittest.main()
