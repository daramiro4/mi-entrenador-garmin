"""Modalidades de la sesión del plan (rodillo, gimnasio, calle): build_plan_workout y su vista previa."""
import unittest

from api.workout_builder import (
    MAX_SERIE_GIMNASIO_MIN,
    PlanWorkoutError,
    build_plan_workout,
    strip_private,
    summarize_plan_workout,
)

FTP = 215
LAP = "lap.button"


def _walk(workout):
    """Pasos ejecutables con las repeticiones de su grupo."""
    for step in workout["workoutSegments"][0]["workoutSteps"]:
        if step["type"] == "RepeatGroupDTO":
            for sub in step["workoutSteps"]:
                yield sub, step["numberOfIterations"]
        else:
            yield step, 1


def _timed_seconds(workout):
    return sum(s["endConditionValue"] * r for s, r in _walk(workout) if s["endCondition"]["conditionTypeKey"] == "time")


def _build(modality, session_type, **kw):
    return build_plan_workout(modality, session_type, "2026-12-30", ftp_watts=kw.pop("ftp", FTP), **kw)


def _preview(modality, session_type, **kw):
    workout, chips, warnings, note = _build(modality, session_type, **kw)
    return summarize_plan_workout(workout, modality, chips, warnings, note)


class RodilloTest(unittest.TestCase):
    def test_z2_is_power_by_time_with_spice(self):
        workout, chips, warnings, _ = _build("rodillo", "z2", duration_minutes=60)
        steps = list(_walk(workout))
        self.assertTrue(all(s["endCondition"]["conditionTypeKey"] == "time" for s, _ in steps))
        self.assertTrue(all(s["targetType"]["workoutTargetTypeKey"] == "power.zone" for s, _ in steps))
        bursts = [s for s, r in steps if s["endConditionValue"] == 30]
        self.assertEqual(len(bursts), 1)  # 4 × 30″ dentro de un grupo
        self.assertEqual(_timed_seconds(workout), 3600)
        self.assertEqual(warnings, [])
        self.assertEqual(chips[:2], ["Potencia", "Sin LAP"])

    def test_z2_longer_than_cap_is_trimmed_with_warning(self):
        workout, _, warnings, _ = _build("rodillo", "z2", duration_minutes=75)
        self.assertEqual(workout["estimatedDurationInSecs"], 3600)
        self.assertEqual(_timed_seconds(workout), 3600)
        self.assertEqual(len(warnings), 1)
        self.assertIn("Se recorta a 60 min", warnings[0])
        # el picante sigue entero: se recorta la Z2 continua
        reps = [r for s, r in _walk(workout) if s["endConditionValue"] == 30]
        self.assertEqual(reps, [4])

    def test_cap_from_settings(self):
        workout, _, warnings, _ = _build("rodillo", "z2", duration_minutes=60, max_minutes=45)
        self.assertEqual(workout["estimatedDurationInSecs"], 45 * 60)
        self.assertIn("Se recorta a 45 min", warnings[0])

    def test_quality_fits_cap(self):
        workout, _, warnings, _ = _build("rodillo", "quality", planned_tss=120, max_minutes=40)
        self.assertLessEqual(workout["estimatedDurationInSecs"], 40 * 60)
        self.assertEqual(_timed_seconds(workout), workout["estimatedDurationInSecs"])
        self.assertEqual(warnings, [])

    def test_ramp_test_only_in_rodillo(self):
        workout, *_ = _build("rodillo", "quality", ramp_test=True)
        self.assertTrue(workout["workoutName"].startswith("Test de rampa"))
        for modality in ("gimnasio", "calle"):
            with self.assertRaises(PlanWorkoutError) as ctx:
                _build(modality, "quality", ramp_test=True)
            self.assertIn("solo se puede hacer en rodillo", str(ctx.exception))

    def test_ramp_preview_is_one_row(self):
        p = _preview("rodillo", "quality", ramp_test=True)
        self.assertEqual([s["name"] for s in p["steps"]], ["Calentamiento", "Rampa", "Enfriamiento"])


class GimnasioTest(unittest.TestCase):
    def test_no_power_anywhere(self):
        for session_type, kw in (("z2", {"duration_minutes": 75}), ("quality", {"planned_tss": 60})):
            workout, *_ = build_plan_workout("gimnasio", session_type, "2026-12-30", **kw)  # sin FTP
            for step, _ in _walk(workout):
                self.assertEqual(step["targetType"]["workoutTargetTypeKey"], "heart.rate.zone")
                self.assertNotIn("targetValueOne", step)
                self.assertEqual(step["endCondition"]["conditionTypeKey"], "time")

    def test_z2_series_of_at_most_8_minutes_with_2_minutes_z1(self):
        workout, chips, warnings, note = _build("gimnasio", "z2", duration_minutes=75)
        group = workout["workoutSegments"][0]["workoutSteps"][1]
        serie, recovery = group["workoutSteps"]
        self.assertLessEqual(serie["endConditionValue"], MAX_SERIE_GIMNASIO_MIN * 60)
        self.assertEqual(serie["zoneNumber"], 2)
        self.assertEqual((recovery["endConditionValue"], recovery["zoneNumber"]), (120, 1))
        self.assertEqual(_timed_seconds(workout), 75 * 60)
        self.assertNotIn(30, [s["endConditionValue"] for s, _ in _walk(workout)])  # sin picante de 30″
        self.assertEqual(note["head"], "Sin picante.")
        self.assertEqual(chips[0], "Pulso")

    def test_quality_series_within_limit(self):
        workout, *_ = _build("gimnasio", "quality", planned_tss=60)
        works = [s for s, _ in _walk(workout) if s["stepType"]["stepTypeKey"] == "interval"]
        self.assertTrue(all(s["endConditionValue"] <= MAX_SERIE_GIMNASIO_MIN * 60 for s in works))
        self.assertEqual(works[0]["zoneNumber"], 4)

    def test_preview_has_hr_zone_not_watts(self):
        p = _preview("gimnasio", "z2", duration_minutes=60)
        self.assertTrue(all("target_hr_zone" in s and "target_low_watts" not in s for s in p["steps"]))


class CalleTest(unittest.TestCase):
    def test_only_rests_end_on_lap(self):
        for session_type, kw in (("z2", {"duration_minutes": 75}), ("quality", {"planned_tss": 60})):
            workout, *_ = _build("calle", session_type, **kw)
            for step, _ in _walk(workout):
                is_lap = step["endCondition"]["conditionTypeKey"] == LAP
                self.assertEqual(is_lap, step["stepType"]["stepTypeKey"] == "recovery", step)
                self.assertEqual(step["targetType"]["workoutTargetTypeKey"] in ("power.zone", "no.target"), True)
            self.assertTrue(any(s["endCondition"]["conditionTypeKey"] == LAP for s, _ in _walk(workout)))

    def test_no_duration_cap(self):
        workout, _, warnings, _ = _build("calle", "z2", duration_minutes=150)
        self.assertEqual(workout["estimatedDurationInSecs"], 150 * 60)
        self.assertEqual(warnings, [])

    def test_lap_rests_precede_each_serie(self):
        workout, *_ = _build("calle", "quality", planned_tss=60)
        group = workout["workoutSegments"][0]["workoutSteps"][1]
        rest, serie = group["workoutSteps"]
        self.assertEqual(rest["endCondition"]["conditionTypeKey"], LAP)
        self.assertIn("LAP", rest["description"])
        self.assertEqual(serie["endConditionValue"], 120)

    def test_preview_marks_lap_and_approximate(self):
        p = _preview("calle", "quality", planned_tss=60)
        self.assertTrue(p["approximate"])
        lap_rows = [s for s in p["steps"] if s["end"] == "lap"]
        self.assertEqual(len(lap_rows), 1)
        self.assertIsNone(lap_rows[0]["duration_minutes"])
        self.assertEqual(p["chips"][1], "LAP en descansos")


class CommonTest(unittest.TestCase):
    def test_invalid_modality(self):
        for modality in (None, "", "cinta"):
            with self.assertRaises(PlanWorkoutError):
                build_plan_workout(modality, "z2", "d", ftp_watts=FTP, duration_minutes=60)

    def test_power_modalities_need_ftp(self):
        for modality in ("rodillo", "calle"):
            with self.assertRaises(PlanWorkoutError):
                build_plan_workout(modality, "z2", "d", duration_minutes=60)

    def test_preview_rows_have_name_detail_zone(self):
        for modality in ("rodillo", "gimnasio", "calle"):
            p = _preview(modality, "z2", duration_minutes=60)
            self.assertEqual(p["modality"], modality)
            for row in p["steps"]:
                self.assertTrue(row["name"] and row["detail"])
                self.assertIn(row["zone"], range(1, 7))
                self.assertIn(row["end"], ("time", "lap"))
            self.assertEqual(len(p["chips"]), 3)
            self.assertIn("head", p["note"])

    def test_strip_private_removes_preview_keys(self):
        workout, *_ = _build("calle", "z2", duration_minutes=60)
        self.assertNotIn("_preview", repr(strip_private(workout)))
        self.assertIn("_preview", repr(workout))


if __name__ == "__main__":
    unittest.main()
