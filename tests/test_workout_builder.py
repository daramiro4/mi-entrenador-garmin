import unittest

from api.workout_builder import (
    HR_Z2_SECONDS,
    QUALITY_MAX_REPS,
    build_cycling_workout,
    build_hr_workout,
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
