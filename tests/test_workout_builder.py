import unittest

from api.workout_builder import (
    HR_Z2_SECONDS,
    QUALITY_MAX_REPS,
    build_cycling_workout,
    build_hr_workout,
    build_spinning_workout,
    summarize_workout,
)


def _flat(workout):
    return workout["workoutSegments"][0]["workoutSteps"]


class Z2SpiceTest(unittest.TestCase):
    def test_z2_has_bursts_and_keeps_total_duration(self):
        w = build_cycling_workout("z2", 200, "2026-12-01", duration_minutes=60)
        steps = _flat(w)
        self.assertEqual([s["type"] for s in steps], ["ExecutableStepDTO", "RepeatGroupDTO", "ExecutableStepDTO"])
        group = steps[1]
        self.assertEqual(group["numberOfIterations"], 4)
        burst, recovery = group["workoutSteps"]
        self.assertEqual(burst["endConditionValue"], 30)
        self.assertEqual((burst["targetValueOne"], burst["targetValueTwo"]), (240, 260))
        self.assertEqual((recovery["targetValueOne"], recovery["targetValueTwo"]), (130, 150))
        total = steps[0]["endConditionValue"] + steps[2]["endConditionValue"] + 4 * (30 + 210)
        self.assertEqual(total, 3600)
        self.assertEqual(w["estimatedDurationInSecs"], 3600)

    def test_short_z2_is_plain(self):
        w = build_cycling_workout("z2", 200, "2026-12-01", duration_minutes=20)
        self.assertEqual(len(_flat(w)), 1)

    def test_preview_keeps_short_steps(self):
        w = build_cycling_workout("z2", 200, "2026-12-01", duration_minutes=60)
        summary = summarize_workout(w)
        self.assertIn(0.5, [s["duration_minutes"] for s in summary["steps"]])


class QualityTest(unittest.TestCase):
    def test_reps_are_capped(self):
        w = build_cycling_workout("quality", 200, "2026-12-01", planned_tss=120)
        group = _flat(w)[1]
        self.assertEqual(group["numberOfIterations"], QUALITY_MAX_REPS)
        self.assertEqual(group["workoutSteps"][0]["endConditionValue"], 120)

    def test_lap_start_waits_for_lap_before_each_interval(self):
        plain = build_cycling_workout("quality", 215, "2026-12-10", planned_tss=60)
        w = build_cycling_workout("quality", 215, "2026-12-10", planned_tss=60, lap_start=True)
        self.assertEqual(w["workoutName"], "Calidad carretera 2026-12-10")
        group = _flat(w)[1]
        self.assertEqual(group["numberOfIterations"], _flat(plain)[1]["numberOfIterations"])
        wait, interval, recovery = group["workoutSteps"]
        self.assertEqual(wait["endCondition"]["conditionTypeKey"], "lap.button")
        self.assertNotIn("endConditionValue", wait)
        self.assertEqual([st["stepOrder"] for st in group["workoutSteps"]], [1, 2, 3])
        self.assertEqual(interval["endConditionValue"], 120)
        self.assertEqual(recovery["endConditionValue"], 180)
        self.assertEqual(w["estimatedDurationInSecs"], plain["estimatedDurationInSecs"])

    def test_lap_start_preview(self):
        w = build_cycling_workout("quality", 215, "2026-12-10", planned_tss=60, lap_start=True)
        steps = summarize_workout(w)["steps"]
        self.assertTrue(steps[1]["until_lap"])
        self.assertEqual(steps[1]["duration_minutes"], 0)
        self.assertTrue(steps[1]["label"].startswith("Hasta pulsar Lap"))
        self.assertNotIn("until_lap", steps[2])

    def test_lap_start_ignored_for_z2_and_ramp(self):
        self.assertEqual(
            build_cycling_workout("z2", 200, "2026-12-01", duration_minutes=60, lap_start=True),
            build_cycling_workout("z2", 200, "2026-12-01", duration_minutes=60),
        )
        self.assertEqual(
            build_cycling_workout("quality", 250, "2026-12-03", ramp_test=True, lap_start=True),
            build_cycling_workout("quality", 250, "2026-12-03", ramp_test=True),
        )


class HrSpiceTest(unittest.TestCase):
    def test_hr_z2_is_plain_by_default(self):
        self.assertEqual(len(_flat(build_hr_workout("hr_z2", "2026-12-01"))), 1)

    def test_hr_z2_spice_keeps_total_and_uses_zone_4(self):
        w = build_hr_workout("hr_z2", "2026-12-01", spice=True)
        steps = _flat(w)
        group = steps[1]
        self.assertEqual(group["numberOfIterations"], 3)
        self.assertEqual(group["workoutSteps"][0]["zoneNumber"], 4)
        total = steps[0]["endConditionValue"] + steps[2]["endConditionValue"] + 3 * (120 + 180)
        self.assertEqual(total, HR_Z2_SECONDS)

    def test_spice_ignored_for_other_variants(self):
        self.assertEqual(len(_flat(build_hr_workout("hr_recovery", "2026-12-01", spice=True))), 1)


class RampTestTest(unittest.TestCase):
    def test_ramp_has_one_minute_ascending_steps_without_tss(self):
        w = build_cycling_workout("quality", 250, "2026-12-03", ramp_test=True)
        steps = _flat(w)
        self.assertEqual(steps[0]["stepType"]["stepTypeKey"], "warmup")
        self.assertEqual(steps[-1]["stepType"]["stepTypeKey"], "cooldown")
        ramp = steps[1:-1]
        self.assertTrue(all(st["endConditionValue"] == 60 for st in ramp))
        mids = [(st["targetValueOne"] + st["targetValueTwo"]) / 2 for st in ramp]
        self.assertEqual(mids, sorted(mids))
        self.assertAlmostEqual(mids[0], 112.5, delta=5)  # ~45 % de 250 W
        self.assertGreater(mids[-1], 250 * 1.4)
        self.assertEqual(w["estimatedDurationInSecs"], 600 + len(ramp) * 60 + 600)

    def test_ramp_only_for_quality(self):
        with self.assertRaises(ValueError):
            build_cycling_workout("z2", 250, "2026-12-03", ramp_test=True)

    def test_ramp_summary_lists_steps(self):
        summary = summarize_workout(build_cycling_workout("quality", 250, "2026-12-03", ramp_test=True))
        self.assertEqual(summary["workout_name"], "Test de rampa 2026-12-03")
        self.assertIn("target_low_watts", summary["steps"][1])


if __name__ == "__main__":
    unittest.main()


def _seconds(workout):
    total = 0
    for step in _flat(workout):
        if step["type"] == "RepeatGroupDTO":
            total += step["numberOfIterations"] * sum(s["endConditionValue"] for s in step["workoutSteps"])
        else:
            total += step["endConditionValue"]
    return total


class SpinningTest(unittest.TestCase):
    def test_z2_keeps_duration_with_centered_spice_in_zone_4(self):
        w = build_spinning_workout("z2", "2026-12-05", duration_minutes=60)
        self.assertIn("picante", w["workoutName"])
        self.assertEqual(_seconds(w), 3600)
        self.assertEqual(w["estimatedDurationInSecs"], 3600)
        lead, repeat, tail = _flat(w)
        self.assertEqual(repeat["numberOfIterations"], 3)
        self.assertEqual(repeat["workoutSteps"][0]["zoneNumber"], 4)
        self.assertEqual(repeat["workoutSteps"][0]["endConditionValue"], 120)
        self.assertEqual(lead["zoneNumber"], 2)
        self.assertLessEqual(abs(lead["endConditionValue"] - tail["endConditionValue"]), 60)

    def test_z2_without_spice_or_too_short_is_plain(self):
        self.assertEqual(len(_flat(build_spinning_workout("z2", "d", duration_minutes=60, spice=False))), 1)
        self.assertEqual(len(_flat(build_spinning_workout("z2", "d", duration_minutes=20))), 1)

    def test_z2_needs_duration(self):
        with self.assertRaises(ValueError):
            build_spinning_workout("z2", "d")

    def test_quality_is_4x4_in_zone_4(self):
        w = build_spinning_workout("quality", "2026-12-05")
        warm, repeat, cool = _flat(w)
        self.assertEqual(repeat["numberOfIterations"], 4)
        self.assertEqual([s["endConditionValue"] for s in repeat["workoutSteps"]], [240, 180])
        self.assertEqual(repeat["workoutSteps"][0]["zoneNumber"], 4)
        self.assertEqual(_seconds(w), w["estimatedDurationInSecs"])
        self.assertEqual(round(_seconds(w) / 60), 43)

    def test_summary_shows_hr_zones_not_watts(self):
        steps = summarize_workout(build_spinning_workout("quality", "d"))["steps"]
        self.assertTrue(all("target_hr_zone" in s and "target_low_watts" not in s for s in steps))

    def test_unknown_kind(self):
        with self.assertRaises(ValueError):
            build_spinning_workout("rest", "d")
