import unittest

from api.activity_series import MAX_CHART_POINTS, extract_series


def details(rows, keys=("sumDuration", "directPower", "directHeartRate", "directBikeCadence")):
    return {
        "metricDescriptors": [{"metricsIndex": i, "key": k} for i, k in enumerate(keys)],
        "activityDetailMetrics": [{"metrics": r} for r in rows],
    }


class ExtractSeriesTest(unittest.TestCase):
    def test_extrae_y_redondea(self):
        s = extract_series(details([[0.0, 120.4, 100.0, 80.0], [1.0, 130.6, 101.0, 81.0]]))
        self.assertEqual(s, {"t": [0, 1], "power": [120, 131], "hr": [100, 101], "cadence": [80, 81]})

    def test_respeta_el_orden_de_los_descriptores(self):
        s = extract_series(details([[150.0, 0.0, 99.0], [160.0, 1.0, 100.0]], keys=("directPower", "sumDuration", "directHeartRate")))
        self.assertEqual(s["power"], [150, 160])
        self.assertEqual(s["t"], [0, 1])
        self.assertNotIn("cadence", s)

    def test_huecos_quedan_como_none(self):
        s = extract_series(details([[0, 100, 90, None], [1, None, 91, None], [2, 110, 92, None]]))
        self.assertEqual(s["power"], [100, None, 110])
        self.assertNotIn("cadence", s)

    def test_sin_datos_o_sin_potencia_ni_pulso(self):
        self.assertIsNone(extract_series(None))
        self.assertIsNone(extract_series({}))
        self.assertIsNone(extract_series(details([[0, None, None, 70], [1, None, None, 71]])))
        self.assertIsNone(extract_series(details([[0, 100, 90, 70]])))

    def test_sin_columna_de_tiempo(self):
        self.assertIsNone(extract_series(details([[100, 90], [110, 91]], keys=("directPower", "directHeartRate"))))

    def test_reduce_series_muy_largas(self):
        rows = [[i, 100, 120, 80] for i in range(MAX_CHART_POINTS * 3 + 5)]
        s = extract_series(details(rows))
        self.assertLessEqual(len(s["t"]), MAX_CHART_POINTS)
        self.assertEqual(len(s["t"]), len(s["power"]))


if __name__ == "__main__":
    unittest.main()
