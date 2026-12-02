import unittest

from api.acwr import compute_acwr, daily_loads

# Actividades reales (fecha, carga) de la base de datos hasta el 1 dic 2026.
REAL = [
    ("2026-11-09", 78.49), ("2026-11-11", 70.28), ("2026-11-12", 20.05), ("2026-11-17", 11.08),
    ("2026-11-17", 43.82), ("2026-11-19", 104.82), ("2026-11-20", 37.01), ("2026-11-21", 39.79),
    ("2026-11-23", 74.37), ("2026-11-25", 31.52), ("2026-11-25", 20.02), ("2026-11-28", 128.55),
    ("2026-12-01", 40.25),
]


def rows(pairs):
    return [{"date": d, "training_load": v} for d, v in pairs]


class ComputeAcwrTest(unittest.TestCase):
    def test_daily_loads_sums_same_day_and_ignores_none(self):
        loads = daily_loads([
            {"date": "2026-11-17", "training_load": 10},
            {"date": "2026-11-17", "training_load": 5.5},
            {"date": "2026-11-18", "training_load": None},
        ])
        self.assertEqual(loads, {"2026-11-17": 15.5})

    def test_real_data_is_not_inflated_by_per_activity_average(self):
        # La media por actividad daba 2,34 con estos datos; sumando por día sale ~0,96 (carga estable).
        result = compute_acwr(rows(REAL), "2026-12-02", "2026-11-09")
        self.assertAlmostEqual(result["acwr_ratio"], 0.96, delta=0.02)
        self.assertEqual(result["recommendation"], "normal")
        self.assertIsNone(result["notes"])

    def test_rest_days_count_as_zero(self):
        # Mismo entreno el día 28 y 14 días de pausa antes: la carga aguda es 1/7 de la del día, no la del día.
        data = rows([("2026-11-10", 70), ("2026-11-20", 70), ("2026-11-27", 70)])
        result = compute_acwr(data, "2026-11-27", "2026-11-10")
        self.assertEqual(result["acute_load"], 10.0)  # 70 / 7
        self.assertEqual(result["chronic_load"], 7.5)  # 210 / 28

    def test_spike_after_a_quiet_month_recommends_rest(self):
        data = rows([("2026-11-02", 30)] + [("2026-11-26", 150), ("2026-11-27", 150), ("2026-11-28", 150)])
        result = compute_acwr(data, "2026-11-28", "2026-10-01")
        self.assertGreater(result["acwr_ratio"], 1.5)
        self.assertEqual(result["recommendation"], "descanso")

    def test_moderate_rise_is_caution(self):
        # acute 100/d, chronic ~ 75/d -> 1.33
        data = rows([("2026-11-02", 1400)] + [(f"2026-11-{d:02d}", 100) for d in range(22, 29)])
        result = compute_acwr(data, "2026-11-28", "2026-10-01")
        self.assertEqual(result["recommendation"], "precaucion")

    def test_short_history_is_not_reliable(self):
        result = compute_acwr(rows([("2026-11-25", 60), ("2026-11-27", 60)]), "2026-11-28", "2026-11-25")
        self.assertIsNone(result["acwr_ratio"])
        self.assertEqual(result["recommendation"], "normal")
        self.assertIn("Historial corto", result["notes"])

    def test_no_activities_is_insufficient_data(self):
        result = compute_acwr([], "2026-11-28", None)
        self.assertIsNone(result["acwr_ratio"])
        self.assertEqual(result["recommendation"], "descanso")

    def test_activities_without_load_count_as_no_data(self):
        result = compute_acwr([{"date": "2026-11-27", "training_load": None}], "2026-11-28", "2026-10-01")
        self.assertEqual(result["recommendation"], "descanso")


if __name__ == "__main__":
    unittest.main()
