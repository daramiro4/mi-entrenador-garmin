"""Traduce (session_type, planned_tss, ftp_watts) en un workout estructurado
de ciclismo para Garmin Connect.

Función pura, sin dependencias de garminconnect ni de red -- solo construye
el dict JSON que send_workout.py sube con garmin.upload_workout(). Los IDs de
Garmin usados abajo (sportType/stepType/conditionType/targetType) no están
documentados oficialmente; se confirmaron leyendo el código fuente de la
librería garminconnect (garminconnect/workout.py, clases SportType, StepType,
ConditionType, TargetType) en vez de adivinarlos.

Solo soporta 'z2' y 'quality' -- 'strength'/'rest' no tienen contenido de
potencia que traducir a un workout de Garmin.

Aparte, build_hr_workout() construye la sesión extra de bici en el gimnasio
(voluntaria, fuera del plan): objetivo por zona de pulso predefinida en
Garmin (Z1-Z5, se envía el número de zona, nunca bpm) y sin FTP, porque se
hace con el Forerunner en una bici de spinning sin potenciómetro.
"""

SPORT_TYPE_CYCLING = {"sportTypeId": 2, "sportTypeKey": "cycling", "displayOrder": 2}

STEP_TYPE_WARMUP = {"stepTypeId": 1, "stepTypeKey": "warmup", "displayOrder": 1}
STEP_TYPE_COOLDOWN = {"stepTypeId": 2, "stepTypeKey": "cooldown", "displayOrder": 2}
STEP_TYPE_INTERVAL = {"stepTypeId": 3, "stepTypeKey": "interval", "displayOrder": 3}
STEP_TYPE_RECOVERY = {"stepTypeId": 4, "stepTypeKey": "recovery", "displayOrder": 4}
STEP_TYPE_REPEAT = {"stepTypeId": 6, "stepTypeKey": "repeat", "displayOrder": 6}

END_CONDITION_TIME = {
    "conditionTypeId": 2,
    "conditionTypeKey": "time",
    "displayOrder": 2,
    "displayable": True,
}
# ConditionType.LAP_BUTTON = 1 en garminconnect/workout.py (v0.3.16): el paso dura hasta que se pulsa Lap.
END_CONDITION_LAP_BUTTON = {
    "conditionTypeId": 1,
    "conditionTypeKey": "lap.button",
    "displayOrder": 1,
    "displayable": True,
}
END_CONDITION_ITERATIONS = {
    "conditionTypeId": 7,
    "conditionTypeKey": "iterations",
    "displayOrder": 7,
    "displayable": False,
}

TARGET_NO_TARGET = {"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target", "displayOrder": 1}
TARGET_POWER_ZONE = {"workoutTargetTypeId": 2, "workoutTargetTypeKey": "power.zone", "displayOrder": 2}
# TargetType.HEART_RATE_ZONE = 4 en garminconnect/workout.py (v0.3.16). Con
# `zoneNumber` el reloj usa las zonas de pulso que el usuario tiene
# configuradas en Garmin, en vez de un rango de bpm propio.
TARGET_HEART_RATE_ZONE = {"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone", "displayOrder": 4}

# --- Supuestos de zona/duración (documentados, ajustables) ---
# Igual que en lib/plan-generator.ts de mi-entrenador-web: no hay una fórmula
# cerrada para esto, son valores de partida razonables.
Z2_LOW_PCT = 0.65
Z2_HIGH_PCT = 0.75
Z2_ASSUMED_IF = 0.70  # punto medio de la zona, para despejar duración desde TSS

# "Picante" obligatorio en las Z2 del plan (rodillo): unos arranques cortos en mitad de la sesión para
# activar, sin sumar apenas TSS. Se calculan sobre el FTP con el que ya se calculan las zonas (con sus
# descuentos), así que nunca son un esfuerzo máximo. Si la sesión es demasiado corta, va sin ellos.
Z2_BURST_REPS = 4
Z2_BURST_SECONDS = 30
Z2_BURST_RECOVERY_SECONDS = 210
Z2_BURST_LOW_PCT = 1.20
Z2_BURST_HIGH_PCT = 1.30
Z2_SPICE_MIN_FLAT_SECONDS = 600  # mínimo de Z2 plana (antes y después de los arranques, en total)

QUALITY_WARMUP_SECONDS = 600
QUALITY_COOLDOWN_SECONDS = 600
QUALITY_INTERVAL_SECONDS = 120
QUALITY_RECOVERY_SECONDS = 180
QUALITY_INTERVAL_LOW_PCT = 1.05
QUALITY_INTERVAL_HIGH_PCT = 1.20
QUALITY_RECOVERY_LOW_PCT = 0.50
QUALITY_RECOVERY_HIGH_PCT = 0.60
QUALITY_WARMUP_COOLDOWN_IF = 0.60
QUALITY_INTERVAL_IF = 1.10
QUALITY_RECOVERY_IF = 0.55
QUALITY_MIN_REPS = 3
QUALITY_MAX_REPS = 5

# --- Sesión extra en el gimnasio, por pulso (ajustable) ---
# Intervalos largos a propósito: el pulso tarda 60-90 s en subir, con
# bloques de 1' el reloj avisaría de "pulso bajo" todo el intervalo.
HR_RECOVERY_SECONDS = 1200
HR_RECOVERY_ZONE = 1
HR_Z2_SECONDS = 1800
HR_Z2_ZONE = 2
HR_INTERVALS_WARMUP_SECONDS = 600
HR_INTERVALS_INTERVAL_SECONDS = 180
HR_INTERVALS_RECOVERY_SECONDS = 120
HR_INTERVALS_COOLDOWN_SECONDS = 300
HR_INTERVALS_REPS = 3
HR_INTERVALS_WORK_ZONE = 4
HR_INTERVALS_EASY_ZONE = 2
HR_VARIANTS = ("hr_recovery", "hr_z2", "hr_intervals")
# "Picante" OPCIONAL en la Z2 extra del gimnasio: 3 bloques de 2' en Z4 dentro de los 30' de Z2. Largos
# por el mismo motivo que arriba (el pulso tarda en subir).
HR_Z2_SPICE_LEAD_SECONDS = 600
HR_Z2_SPICE_REPS = 3
HR_Z2_SPICE_WORK_SECONDS = 120
HR_Z2_SPICE_WORK_ZONE = 4
HR_Z2_SPICE_EASY_SECONDS = 180


# Test de rampa (rodillo, modo ERG): escalones de 1 min que suben hasta el fallo; FTP ~= 75 % del mejor minuto
# completo. El FTP del usuario solo sirve para dimensionar la rampa (arranque ~45 %, ~7 % FTP por minuto,
# techo ~160 %); el resultado del test no depende de él.
RAMP_WARMUP_SECONDS = 600
RAMP_COOLDOWN_SECONDS = 600
RAMP_STEP_SECONDS = 60
RAMP_START_PCT = 0.45
RAMP_INCREMENT_PCT = 0.07
RAMP_MAX_PCT = 1.60
RAMP_TARGET_BAND_PCT = 0.03
RAMP_WARMUP_LOW_PCT = 0.50
RAMP_WARMUP_HIGH_PCT = 0.65


def _round5(value):
    return int(round(value / 5.0) * 5)


def _tss_for_block(seconds, intensity_factor):
    """TSS ~= horas * IF^2 * 100 (aproximación estándar de Coggan para bloques estables)."""
    hours = seconds / 3600
    return hours * (intensity_factor**2) * 100


def _power_zone_target(ftp_watts, low_pct, high_pct):
    return {
        "targetType": TARGET_POWER_ZONE,
        "targetValueOne": round(ftp_watts * low_pct),
        "targetValueTwo": round(ftp_watts * high_pct),
    }


def _power_step(step_order, step_type, seconds, zone):
    return {
        "type": "ExecutableStepDTO",
        "stepOrder": step_order,
        "stepType": step_type,
        "endCondition": END_CONDITION_TIME,
        "endConditionValue": seconds,
        "targetType": zone["targetType"],
        "targetValueOne": zone["targetValueOne"],
        "targetValueTwo": zone["targetValueTwo"],
    }


def _build_z2_workout(ftp_watts, date_str, planned_tss=None, duration_minutes=None, spice=True):
    """`duration_minutes` cubre las z2 de reaclimatación (decisión 5), que no
    llevan `planned_tss` a propósito -- si viene, manda sobre la derivación
    por TSS. Con `spice` (por defecto, obligatorio en el plan) mete unos
    arranques cortos en mitad de la sesión; la duración total no cambia."""
    if duration_minutes is not None:
        duration_seconds = max(600, round(duration_minutes * 60))
    else:
        duration_seconds = max(600, round((planned_tss / (Z2_ASSUMED_IF**2 * 100)) * 3600))
    zone = _power_zone_target(ftp_watts, Z2_LOW_PCT, Z2_HIGH_PCT)

    spice_seconds = Z2_BURST_REPS * (Z2_BURST_SECONDS + Z2_BURST_RECOVERY_SECONDS)
    flat_seconds = duration_seconds - spice_seconds

    if spice and flat_seconds >= Z2_SPICE_MIN_FLAT_SECONDS:
        burst_zone = _power_zone_target(ftp_watts, Z2_BURST_LOW_PCT, Z2_BURST_HIGH_PCT)
        lead_seconds = round(flat_seconds / 2)
        tail_seconds = flat_seconds - lead_seconds
        repeat_group = {
            "type": "RepeatGroupDTO",
            "stepOrder": 2,
            "stepType": STEP_TYPE_REPEAT,
            "numberOfIterations": Z2_BURST_REPS,
            "workoutSteps": [
                _power_step(1, STEP_TYPE_INTERVAL, Z2_BURST_SECONDS, burst_zone),
                _power_step(2, STEP_TYPE_RECOVERY, Z2_BURST_RECOVERY_SECONDS, zone),
            ],
            "endCondition": END_CONDITION_ITERATIONS,
            "endConditionValue": float(Z2_BURST_REPS),
        }
        steps = [
            _power_step(1, STEP_TYPE_INTERVAL, lead_seconds, zone),
            repeat_group,
            _power_step(3, STEP_TYPE_INTERVAL, tail_seconds, zone),
        ]
    else:
        steps = [_power_step(1, STEP_TYPE_INTERVAL, duration_seconds, zone)]

    return {
        "workoutName": f"Z2 {date_str}",
        "sportType": SPORT_TYPE_CYCLING,
        "estimatedDurationInSecs": duration_seconds,
        "workoutSegments": [
            {"segmentOrder": 1, "sportType": SPORT_TYPE_CYCLING, "workoutSteps": steps}
        ],
    }


def _quality_reps(planned_tss):
    warmup_cooldown_tss = 2 * _tss_for_block(QUALITY_WARMUP_SECONDS, QUALITY_WARMUP_COOLDOWN_IF)
    pair_tss = _tss_for_block(QUALITY_INTERVAL_SECONDS, QUALITY_INTERVAL_IF) + _tss_for_block(
        QUALITY_RECOVERY_SECONDS, QUALITY_RECOVERY_IF
    )
    reps = round((planned_tss - warmup_cooldown_tss) / pair_tss) if pair_tss > 0 else QUALITY_MIN_REPS
    return max(QUALITY_MIN_REPS, min(QUALITY_MAX_REPS, reps))


def _build_quality_workout(planned_tss, ftp_watts, date_str):
    reps = _quality_reps(planned_tss)

    interval_zone = _power_zone_target(ftp_watts, QUALITY_INTERVAL_LOW_PCT, QUALITY_INTERVAL_HIGH_PCT)
    recovery_zone = _power_zone_target(ftp_watts, QUALITY_RECOVERY_LOW_PCT, QUALITY_RECOVERY_HIGH_PCT)

    warmup_step = {
        "type": "ExecutableStepDTO",
        "stepOrder": 1,
        "stepType": STEP_TYPE_WARMUP,
        "endCondition": END_CONDITION_TIME,
        "endConditionValue": QUALITY_WARMUP_SECONDS,
        "targetType": TARGET_NO_TARGET,
    }

    interval_step = {
        "type": "ExecutableStepDTO",
        "stepOrder": 1,
        "stepType": STEP_TYPE_INTERVAL,
        "endCondition": END_CONDITION_TIME,
        "endConditionValue": QUALITY_INTERVAL_SECONDS,
        "targetType": interval_zone["targetType"],
        "targetValueOne": interval_zone["targetValueOne"],
        "targetValueTwo": interval_zone["targetValueTwo"],
    }

    recovery_step = {
        "type": "ExecutableStepDTO",
        "stepOrder": 2,
        "stepType": STEP_TYPE_RECOVERY,
        "endCondition": END_CONDITION_TIME,
        "endConditionValue": QUALITY_RECOVERY_SECONDS,
        "targetType": recovery_zone["targetType"],
        "targetValueOne": recovery_zone["targetValueOne"],
        "targetValueTwo": recovery_zone["targetValueTwo"],
    }

    rep_steps = [interval_step, recovery_step]

    repeat_group = {
        "type": "RepeatGroupDTO",
        "stepOrder": 2,
        "stepType": STEP_TYPE_REPEAT,
        "numberOfIterations": reps,
        "workoutSteps": rep_steps,
        "endCondition": END_CONDITION_ITERATIONS,
        "endConditionValue": float(reps),
    }

    cooldown_step = {
        "type": "ExecutableStepDTO",
        "stepOrder": 3,
        "stepType": STEP_TYPE_COOLDOWN,
        "endCondition": END_CONDITION_TIME,
        "endConditionValue": QUALITY_COOLDOWN_SECONDS,
        "targetType": TARGET_NO_TARGET,
    }

    total_seconds = (
        QUALITY_WARMUP_SECONDS
        + reps * (QUALITY_INTERVAL_SECONDS + QUALITY_RECOVERY_SECONDS)
        + QUALITY_COOLDOWN_SECONDS
    )

    return {
        "workoutName": f"Calidad {date_str}",
        "sportType": SPORT_TYPE_CYCLING,
        "estimatedDurationInSecs": total_seconds,
        "workoutSegments": [
            {
                "segmentOrder": 1,
                "sportType": SPORT_TYPE_CYCLING,
                "workoutSteps": [warmup_step, repeat_group, cooldown_step],
            }
        ],
    }


def _build_ramp_test_workout(ftp_watts, date_str):
    start = _round5(ftp_watts * RAMP_START_PCT)
    increment = max(10, _round5(ftp_watts * RAMP_INCREMENT_PCT))
    ceiling = ftp_watts * RAMP_MAX_PCT

    warmup_zone = _power_zone_target(ftp_watts, RAMP_WARMUP_LOW_PCT, RAMP_WARMUP_HIGH_PCT)
    steps = [_power_step(1, STEP_TYPE_WARMUP, RAMP_WARMUP_SECONDS, warmup_zone)]

    order = 2
    watts = start
    while watts <= ceiling:
        band = max(3, round(watts * RAMP_TARGET_BAND_PCT))
        zone = {
            "targetType": TARGET_POWER_ZONE,
            "targetValueOne": watts - band,
            "targetValueTwo": watts + band,
        }
        steps.append(_power_step(order, STEP_TYPE_INTERVAL, RAMP_STEP_SECONDS, zone))
        order += 1
        watts += increment

    steps.append(
        {
            "type": "ExecutableStepDTO",
            "stepOrder": order,
            "stepType": STEP_TYPE_COOLDOWN,
            "endCondition": END_CONDITION_TIME,
            "endConditionValue": RAMP_COOLDOWN_SECONDS,
            "targetType": TARGET_NO_TARGET,
        }
    )

    ramp_steps = order - 2
    total_seconds = RAMP_WARMUP_SECONDS + ramp_steps * RAMP_STEP_SECONDS + RAMP_COOLDOWN_SECONDS
    return {
        "workoutName": f"Test de rampa {date_str}",
        "sportType": SPORT_TYPE_CYCLING,
        "estimatedDurationInSecs": total_seconds,
        "workoutSegments": [{"segmentOrder": 1, "sportType": SPORT_TYPE_CYCLING, "workoutSteps": steps}],
    }


def build_cycling_workout(session_type, ftp_watts, date_str, planned_tss=None, duration_minutes=None, ramp_test=False):
    """Construye el JSON de un workout de ciclismo (por potencia, todo por tiempo) para Garmin Connect. Es la
    base de la modalidad rodillo (build_plan_workout)."""
    if ramp_test:
        if session_type != "quality":
            raise ValueError("el test de rampa es una sesión quality")
        return _build_ramp_test_workout(ftp_watts, date_str)
    if session_type == "z2":
        return _build_z2_workout(ftp_watts, date_str, planned_tss=planned_tss, duration_minutes=duration_minutes)
    if session_type == "quality":
        if planned_tss is None:
            raise ValueError("quality requiere planned_tss (no soporta duración fija)")
        return _build_quality_workout(planned_tss, ftp_watts, date_str)
    raise ValueError(f"session_type no soportado para envío a Garmin: {session_type}")


def _hr_step(step_order, step_type, seconds, zone):
    return {
        "type": "ExecutableStepDTO",
        "stepOrder": step_order,
        "stepType": step_type,
        "endCondition": END_CONDITION_TIME,
        "endConditionValue": seconds,
        "targetType": TARGET_HEART_RATE_ZONE,
        "zoneNumber": zone,
    }


def _hr_workout(name, steps, total_seconds):
    return {
        "workoutName": name,
        "sportType": SPORT_TYPE_CYCLING,
        "estimatedDurationInSecs": total_seconds,
        "workoutSegments": [
            {"segmentOrder": 1, "sportType": SPORT_TYPE_CYCLING, "workoutSteps": steps}
        ],
    }


def build_hr_workout(variant, date_str, spice=False):
    """Sesión extra de bici en el gimnasio, dirigida por pulso. `variant` la
    elige mi-entrenador-web (lib/extra-session.ts) según la fatiga. `spice`
    (opcional, solo `hr_z2`) añade unos bloques cortos en Z4."""
    if variant == "hr_recovery":
        step = _hr_step(1, STEP_TYPE_RECOVERY, HR_RECOVERY_SECONDS, HR_RECOVERY_ZONE)
        return _hr_workout(f"Extra gym recuperación {date_str}", [step], HR_RECOVERY_SECONDS)

    if variant == "hr_z2" and spice:
        work_and_easy = HR_Z2_SPICE_REPS * (HR_Z2_SPICE_WORK_SECONDS + HR_Z2_SPICE_EASY_SECONDS)
        tail_seconds = HR_Z2_SECONDS - HR_Z2_SPICE_LEAD_SECONDS - work_and_easy
        repeat_group = {
            "type": "RepeatGroupDTO",
            "stepOrder": 2,
            "stepType": STEP_TYPE_REPEAT,
            "numberOfIterations": HR_Z2_SPICE_REPS,
            "workoutSteps": [
                _hr_step(1, STEP_TYPE_INTERVAL, HR_Z2_SPICE_WORK_SECONDS, HR_Z2_SPICE_WORK_ZONE),
                _hr_step(2, STEP_TYPE_RECOVERY, HR_Z2_SPICE_EASY_SECONDS, HR_Z2_ZONE),
            ],
            "endCondition": END_CONDITION_ITERATIONS,
            "endConditionValue": float(HR_Z2_SPICE_REPS),
        }
        steps = [
            _hr_step(1, STEP_TYPE_INTERVAL, HR_Z2_SPICE_LEAD_SECONDS, HR_Z2_ZONE),
            repeat_group,
            _hr_step(3, STEP_TYPE_INTERVAL, tail_seconds, HR_Z2_ZONE),
        ]
        return _hr_workout(f"Extra gym Z2 + picante {date_str}", steps, HR_Z2_SECONDS)

    if variant == "hr_z2":
        step = _hr_step(1, STEP_TYPE_INTERVAL, HR_Z2_SECONDS, HR_Z2_ZONE)
        return _hr_workout(f"Extra gym Z2 {date_str}", [step], HR_Z2_SECONDS)

    if variant == "hr_intervals":
        repeat_group = {
            "type": "RepeatGroupDTO",
            "stepOrder": 2,
            "stepType": STEP_TYPE_REPEAT,
            "numberOfIterations": HR_INTERVALS_REPS,
            "workoutSteps": [
                _hr_step(1, STEP_TYPE_INTERVAL, HR_INTERVALS_INTERVAL_SECONDS, HR_INTERVALS_WORK_ZONE),
                _hr_step(2, STEP_TYPE_RECOVERY, HR_INTERVALS_RECOVERY_SECONDS, HR_INTERVALS_EASY_ZONE),
            ],
            "endCondition": END_CONDITION_ITERATIONS,
            "endConditionValue": float(HR_INTERVALS_REPS),
        }
        steps = [
            _hr_step(1, STEP_TYPE_WARMUP, HR_INTERVALS_WARMUP_SECONDS, HR_INTERVALS_EASY_ZONE),
            repeat_group,
            _hr_step(3, STEP_TYPE_COOLDOWN, HR_INTERVALS_COOLDOWN_SECONDS, HR_INTERVALS_EASY_ZONE),
        ]
        total_seconds = (
            HR_INTERVALS_WARMUP_SECONDS
            + HR_INTERVALS_REPS * (HR_INTERVALS_INTERVAL_SECONDS + HR_INTERVALS_RECOVERY_SECONDS)
            + HR_INTERVALS_COOLDOWN_SECONDS
        )
        return _hr_workout(f"Extra gym intervalos {date_str}", steps, total_seconds)

    raise ValueError(f"variante de sesión extra no soportada: {variant}")


def _hr_repeat(step_order, reps, work_seconds, work_zone, easy_seconds, easy_zone):
    return {
        "type": "RepeatGroupDTO",
        "stepOrder": step_order,
        "stepType": STEP_TYPE_REPEAT,
        "numberOfIterations": reps,
        "workoutSteps": [
            _hr_step(1, STEP_TYPE_INTERVAL, work_seconds, work_zone),
            _hr_step(2, STEP_TYPE_RECOVERY, easy_seconds, easy_zone),
        ],
        "endCondition": END_CONDITION_ITERATIONS,
        "endConditionValue": float(reps),
    }


_STEP_TYPE_LABEL = {
    STEP_TYPE_WARMUP["stepTypeId"]: "Calentamiento",
    STEP_TYPE_COOLDOWN["stepTypeId"]: "Enfriamiento",
    STEP_TYPE_INTERVAL["stepTypeId"]: "Intervalo",
    STEP_TYPE_RECOVERY["stepTypeId"]: "Recuperación",
}


def _summarize_step(step, reps):
    label = _STEP_TYPE_LABEL.get(step["stepType"]["stepTypeId"], "Bloque")
    if reps > 1:
        label = f"{label} x{reps}"

    if step.get("endCondition", {}).get("conditionTypeId") == END_CONDITION_LAP_BUTTON["conditionTypeId"]:
        label = f"Hasta pulsar Lap x{reps}" if reps > 1 else "Hasta pulsar Lap"
        entry = {"label": label, "duration_minutes": 0, "until_lap": True}
    else:
        entry = {
            "label": label,
            "duration_minutes": round(step["endConditionValue"] / 60, 2),
        }
    if step.get("targetType", {}).get("workoutTargetTypeId") == TARGET_POWER_ZONE["workoutTargetTypeId"]:
        entry["target_low_watts"] = step["targetValueOne"]
        entry["target_high_watts"] = step["targetValueTwo"]
    if step.get("targetType", {}).get("workoutTargetTypeId") == TARGET_HEART_RATE_ZONE["workoutTargetTypeId"]:
        entry["target_hr_zone"] = step["zoneNumber"]
    return entry


def summarize_workout(workout_json):
    """Resume un workout ya construido (build_cycling_workout) para mostrarlo
    como vista previa antes de subirlo -- mismo JSON, nunca se desincroniza
    porque no reimplementa ningún cálculo, solo lo recorre."""
    steps = []
    for segment in workout_json["workoutSegments"]:
        for step in segment["workoutSteps"]:
            if step["type"] == "RepeatGroupDTO":
                reps = int(step["numberOfIterations"])
                for sub_step in step["workoutSteps"]:
                    steps.append(_summarize_step(sub_step, reps))
            else:
                steps.append(_summarize_step(step, 1))

    return {
        "workout_name": workout_json["workoutName"],
        "estimated_duration_minutes": round(workout_json["estimatedDurationInSecs"] / 60),
        "steps": steps,
    }


# =====================================================================================================
# Modalidades: la misma sesión del plan (z2, calidad o test de rampa) adaptada a dónde se va a hacer.
# mi-entrenador-web pregunta la modalidad en cada envío; aquí no hay valor por defecto.
#
# - rodillo: potencia, todo por tiempo (sin LAP), tope de duración (60' por defecto). Picante 4×30" en Z2.
# - gimnasio (spinning sin potenciómetro): pulso por zonas de Garmin, nada de potencia. El picante de 30"
#   no sirve (el pulso no reacciona tan rápido): series de pulso de MAX_SERIE_GIMNASIO_MIN como máximo con
#   2' de recuperación en Z1.
# - calle: potencia; los descansos entre series terminan al pulsar LAP (la serie empieza cuando el terreno
#   lo permite); las series y todo lo demás, por tiempo. Sin tope de duración.
#
# Cada paso lleva una clave privada `_preview` (nombre, detalle, zona) para la vista previa; se quita con
# strip_private() antes de subir el workout a Garmin.
# =====================================================================================================

MODALITIES = ("rodillo", "gimnasio", "calle")

# La única constante de la duración máxima de una serie en el gimnasio (minutos).
MAX_SERIE_GIMNASIO_MIN = 8
GYM_RECOVERY_SECONDS = 120
GYM_RECOVERY_ZONE = 1
GYM_WARMUP_SECONDS = 600
GYM_WARMUP_ZONE = 1
GYM_MIN_COOLDOWN_SECONDS = 300
GYM_COOLDOWN_ZONE = 1
GYM_Z2_ZONE = 2
GYM_Z2_MIN_MINUTES = 20
GYM_Z2_MAX_MINUTES = 180
GYM_QUALITY_WORK_SECONDS = 240  # 4': el pulso tarda 60-90" en subir, con 2' no llegaría a Z4
GYM_QUALITY_WORK_ZONE = 4
GYM_QUALITY_REPS = 4
GYM_QUALITY_WARMUP_ZONE = 2

DEFAULT_RODILLO_MAX_MINUTES = 60

# Calle: duración orientativa de cada descanso que termina con LAP (solo para estimar la duración y
# para el texto que ve el Edge).
CALLE_Z2_REST_SECONDS = Z2_BURST_RECOVERY_SECONDS
CALLE_QUALITY_REST_SECONDS = QUALITY_RECOVERY_SECONDS

RAMP_TEST_ONLY_RODILLO = "El test de rampa solo se puede hacer en rodillo (modo ERG)."


class PlanWorkoutError(ValueError):
    """Error de validación con un mensaje que se puede mostrar al usuario."""


def _fmt_min(seconds):
    if seconds % 60 == 0:
        return f"{seconds // 60}′"
    if seconds < 60:
        return f"{seconds}″"
    return f"{seconds // 60}′{seconds % 60:02d}″"


def _pct_range(low, high):
    return f"{round(low * 100)}–{round(high * 100)} % FTP"


def _with_preview(step, name, detail, zone):
    step["_preview"] = {"name": name, "detail": detail, "zone": zone}
    return step


def _lap_step(step_order, step_type, zone, description):
    step = {
        "type": "ExecutableStepDTO",
        "stepOrder": step_order,
        "stepType": step_type,
        "description": description,
        "endCondition": END_CONDITION_LAP_BUTTON,
    }
    if zone is None:
        step["targetType"] = TARGET_NO_TARGET
    else:
        step["targetType"] = zone["targetType"]
        step["targetValueOne"] = zone["targetValueOne"]
        step["targetValueTwo"] = zone["targetValueTwo"]
    return step


def _repeat(step_order, reps, steps):
    return {
        "type": "RepeatGroupDTO",
        "stepOrder": step_order,
        "stepType": STEP_TYPE_REPEAT,
        "numberOfIterations": reps,
        "workoutSteps": steps,
        "endCondition": END_CONDITION_ITERATIONS,
        "endConditionValue": float(reps),
    }


def _workout(name, steps, total_seconds):
    return {
        "workoutName": name,
        "sportType": SPORT_TYPE_CYCLING,
        "estimatedDurationInSecs": total_seconds,
        "workoutSegments": [{"segmentOrder": 1, "sportType": SPORT_TYPE_CYCLING, "workoutSteps": steps}],
    }


def _z2_seconds(planned_tss, duration_minutes):
    if duration_minutes is not None:
        return max(600, round(duration_minutes * 60))
    if planned_tss is None:
        raise PlanWorkoutError("La Z2 necesita su TSS planificado o una duración.")
    return max(600, round((planned_tss / (Z2_ASSUMED_IF**2 * 100)) * 3600))


def _require_ftp(ftp_watts):
    if not isinstance(ftp_watts, (int, float)) or isinstance(ftp_watts, bool) or ftp_watts <= 0:
        raise PlanWorkoutError("Falta el FTP para calcular los vatios.")


# ---------------------------------------------------------------- rodillo


def _annotate_rodillo_z2(workout, ftp_watts):
    zone_detail = _pct_range(Z2_LOW_PCT, Z2_HIGH_PCT)
    steps = _flat_steps(workout)
    if len(steps) == 1:
        _with_preview(steps[0], "Z2 continuo", zone_detail, 2)
        return
    lead, group, tail = steps
    burst, recovery = group["workoutSteps"]
    reps = group["numberOfIterations"]
    _with_preview(lead, "Z2 continuo", zone_detail, 2)
    _with_preview(burst, "Picante", f"{reps} × 30″ a {_pct_range(Z2_BURST_LOW_PCT, Z2_BURST_HIGH_PCT)}", 6)
    _with_preview(recovery, "Z2 entre picantes", f"{reps} × {_fmt_min(Z2_BURST_RECOVERY_SECONDS)} · {zone_detail}", 2)
    _with_preview(tail, "Z2 continuo", zone_detail, 2)


def _annotate_quality(workout):
    warmup, group, cooldown = _flat_steps(workout)
    reps = group["numberOfIterations"]
    interval, recovery = group["workoutSteps"]
    _with_preview(warmup, "Calentamiento", "Progresivo, sin objetivo", 1)
    _with_preview(
        interval, "Series", f"{reps} × {_fmt_min(QUALITY_INTERVAL_SECONDS)} a "
        f"{_pct_range(QUALITY_INTERVAL_LOW_PCT, QUALITY_INTERVAL_HIGH_PCT)}", 5
    )
    _with_preview(
        recovery, "Recuperación", f"{reps} × {_fmt_min(QUALITY_RECOVERY_SECONDS)} a "
        f"{_pct_range(QUALITY_RECOVERY_LOW_PCT, QUALITY_RECOVERY_HIGH_PCT)}", 1
    )
    _with_preview(cooldown, "Enfriamiento", "Suave, sin objetivo", 1)


def _build_rodillo(session_type, date_str, ftp_watts, planned_tss, duration_minutes, ramp_test, max_minutes):
    _require_ftp(ftp_watts)
    warnings = []
    if ramp_test:
        workout = _build_ramp_test_workout(ftp_watts, date_str)
        steps = _flat_steps(workout)
        _with_preview(steps[0], "Calentamiento", _pct_range(RAMP_WARMUP_LOW_PCT, RAMP_WARMUP_HIGH_PCT), 1)
        ramp = steps[1:-1]
        for step in ramp:
            _with_preview(step, "Rampa", "Escalón de 1′ · modo ERG", 6)
        _with_preview(steps[-1], "Enfriamiento", "Suave, sin objetivo", 1)
        chips = ["ERG", "Escalones de 1′", f"≈ {round(workout['estimatedDurationInSecs'] / 60)} min"]
        note = {"head": "Hasta el fallo.", "body": "Sube un escalón cada minuto en modo ERG; para cuando no puedas mantenerlo."}
        return workout, chips, warnings, note

    cap_seconds = max_minutes * 60
    if session_type == "z2":
        planned_seconds = _z2_seconds(planned_tss, duration_minutes)
        seconds = planned_seconds
        if planned_seconds > cap_seconds:
            seconds = cap_seconds
            warnings.append(
                f"Se recorta a {max_minutes} min: la sesión dura {round(planned_seconds / 60)} min y el rodillo "
                f"admite {max_minutes} como máximo."
            )
        workout = _build_z2_workout(ftp_watts, date_str, duration_minutes=seconds / 60)
        _annotate_rodillo_z2(workout, ftp_watts)
        note = {"head": "Por potencia.", "body": "Todo por tiempo, sin pulsar LAP. El picante va en mitad de la sesión."}
    else:
        if planned_tss is None:
            raise PlanWorkoutError("La calidad necesita su TSS planificado.")
        workout = _build_quality_workout(planned_tss, ftp_watts, date_str)
        group = _flat_steps(workout)[1]
        pair = QUALITY_INTERVAL_SECONDS + QUALITY_RECOVERY_SECONDS
        while workout["estimatedDurationInSecs"] > cap_seconds and group["numberOfIterations"] > QUALITY_MIN_REPS:
            group["numberOfIterations"] -= 1
            group["endConditionValue"] = float(group["numberOfIterations"])
            workout["estimatedDurationInSecs"] -= pair
        if workout["estimatedDurationInSecs"] > cap_seconds:
            warnings.append(
                f"Dura {round(workout['estimatedDurationInSecs'] / 60)} min, más que tu máximo de {max_minutes} min en rodillo."
            )
        _annotate_quality(workout)
        note = {"head": "Por potencia.", "body": "Todo por tiempo, sin pulsar LAP."}
    total = round(workout["estimatedDurationInSecs"] / 60)
    chips = ["Potencia", "Sin LAP", f"{max_minutes} min máx."]
    if total < max_minutes:
        chips[2] = f"{total} min"
    return workout, chips, warnings, note


# ---------------------------------------------------------------- gimnasio


def _build_gimnasio(session_type, date_str, planned_tss, duration_minutes):
    serie_seconds = MAX_SERIE_GIMNASIO_MIN * 60
    if session_type == "z2":
        minutes = max(GYM_Z2_MIN_MINUTES, min(GYM_Z2_MAX_MINUTES, round(_z2_seconds(planned_tss, duration_minutes) / 60)))
        total = minutes * 60
        # Cada serie lleva detrás su recuperación en Z1 (la última enlaza con el enfriamiento, también en Z1).
        pair = serie_seconds + GYM_RECOVERY_SECONDS
        series = max(1, (total - GYM_WARMUP_SECONDS - GYM_MIN_COOLDOWN_SECONDS) // pair)
        cooldown = max(GYM_MIN_COOLDOWN_SECONDS, total - GYM_WARMUP_SECONDS - series * pair)
        total = GYM_WARMUP_SECONDS + series * pair + cooldown
        steps = [
            _with_preview(_hr_step(1, STEP_TYPE_WARMUP, GYM_WARMUP_SECONDS, GYM_WARMUP_ZONE), "Calentamiento", "Z1 · por pulso", 1),
            _repeat(
                2,
                series,
                [
                    _with_preview(
                        _hr_step(1, STEP_TYPE_INTERVAL, serie_seconds, GYM_Z2_ZONE),
                        "Series", f"{series} × {_fmt_min(serie_seconds)} · Z2 por pulso", 2,
                    ),
                    _with_preview(
                        _hr_step(2, STEP_TYPE_RECOVERY, GYM_RECOVERY_SECONDS, GYM_RECOVERY_ZONE),
                        "Recuperación", f"{series} × {_fmt_min(GYM_RECOVERY_SECONDS)} · Z1 por pulso", 1,
                    ),
                ],
            ),
            _with_preview(_hr_step(3, STEP_TYPE_COOLDOWN, cooldown, GYM_COOLDOWN_ZONE), "Enfriamiento", "Z1 · por pulso", 1),
        ]
        workout = _workout(f"Gimnasio Z2 {date_str}", steps, total)
        note = {
            "head": "Sin picante.",
            "body": f"El pulso no reacciona en 30″: se sustituye por series de {MAX_SERIE_GIMNASIO_MIN}′ como máximo.",
        }
    else:
        work = min(GYM_QUALITY_WORK_SECONDS, serie_seconds)
        reps = GYM_QUALITY_REPS
        steps = [
            _with_preview(_hr_step(1, STEP_TYPE_WARMUP, GYM_WARMUP_SECONDS, GYM_QUALITY_WARMUP_ZONE), "Calentamiento", "Z2 · por pulso", 2),
            _repeat(
                2,
                reps,
                [
                    _with_preview(
                        _hr_step(1, STEP_TYPE_INTERVAL, work, GYM_QUALITY_WORK_ZONE),
                        "Series", f"{reps} × {_fmt_min(work)} · Z{GYM_QUALITY_WORK_ZONE} por pulso", 4,
                    ),
                    _with_preview(
                        _hr_step(2, STEP_TYPE_RECOVERY, GYM_RECOVERY_SECONDS, GYM_RECOVERY_ZONE),
                        "Recuperación", f"{reps} × {_fmt_min(GYM_RECOVERY_SECONDS)} · Z1 por pulso", 1,
                    ),
                ],
            ),
            _with_preview(_hr_step(3, STEP_TYPE_COOLDOWN, GYM_MIN_COOLDOWN_SECONDS, GYM_COOLDOWN_ZONE), "Enfriamiento", "Z1 · por pulso", 1),
        ]
        total = GYM_WARMUP_SECONDS + reps * (work + GYM_RECOVERY_SECONDS) + GYM_MIN_COOLDOWN_SECONDS
        workout = _workout(f"Gimnasio calidad {date_str}", steps, total)
        note = {
            "head": "Por pulso.",
            "body": f"Series de {_fmt_min(work)} en Z{GYM_QUALITY_WORK_ZONE}: el pulso tarda 60-90″ en subir.",
        }
    chips = ["Pulso", f"Series ≤ {MAX_SERIE_GIMNASIO_MIN}′", f"{round(workout['estimatedDurationInSecs'] / 60)} min"]
    return workout, chips, [], note


# ---------------------------------------------------------------- calle


def _build_calle(session_type, date_str, ftp_watts, planned_tss, duration_minutes):
    _require_ftp(ftp_watts)
    if session_type == "z2":
        seconds = _z2_seconds(planned_tss, duration_minutes)
        zone = _power_zone_target(ftp_watts, Z2_LOW_PCT, Z2_HIGH_PCT)
        zone_detail = _pct_range(Z2_LOW_PCT, Z2_HIGH_PCT)
        reps = Z2_BURST_REPS
        spice_seconds = reps * (Z2_BURST_SECONDS + CALLE_Z2_REST_SECONDS)
        flat = seconds - spice_seconds
        if flat >= Z2_SPICE_MIN_FLAT_SECONDS:
            lead = round(flat / 2)
            burst_zone = _power_zone_target(ftp_watts, Z2_BURST_LOW_PCT, Z2_BURST_HIGH_PCT)
            steps = [
                _with_preview(_power_step(1, STEP_TYPE_INTERVAL, lead, zone), "Z2 continuo", zone_detail, 2),
                _repeat(
                    2,
                    reps,
                    [
                        _with_preview(
                            _lap_step(
                                1, STEP_TYPE_RECOVERY, zone,
                                f"Z2 unos {_fmt_min(CALLE_Z2_REST_SECONDS)}. Pulsa LAP cuando el terreno permita el arranque.",
                            ),
                            "Descansos", f"{reps} × Z2 · terminan con LAP", 2,
                        ),
                        _with_preview(
                            _power_step(2, STEP_TYPE_INTERVAL, Z2_BURST_SECONDS, burst_zone),
                            "Picante", f"{reps} × 30″ a {_pct_range(Z2_BURST_LOW_PCT, Z2_BURST_HIGH_PCT)}", 6,
                        ),
                    ],
                ),
                _with_preview(_power_step(3, STEP_TYPE_INTERVAL, flat - lead, zone), "Z2 continuo", zone_detail, 2),
            ]
        else:
            steps = [_with_preview(_power_step(1, STEP_TYPE_INTERVAL, seconds, zone), "Z2 continuo", zone_detail, 2)]
        workout = _workout(f"Z2 calle {date_str}", steps, seconds)
    else:
        if planned_tss is None:
            raise PlanWorkoutError("La calidad necesita su TSS planificado.")
        reps = _quality_reps(planned_tss)
        interval_zone = _power_zone_target(ftp_watts, QUALITY_INTERVAL_LOW_PCT, QUALITY_INTERVAL_HIGH_PCT)
        recovery_zone = _power_zone_target(ftp_watts, QUALITY_RECOVERY_LOW_PCT, QUALITY_RECOVERY_HIGH_PCT)
        steps = [
            _with_preview(
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 1,
                    "stepType": STEP_TYPE_WARMUP,
                    "endCondition": END_CONDITION_TIME,
                    "endConditionValue": QUALITY_WARMUP_SECONDS,
                    "targetType": TARGET_NO_TARGET,
                },
                "Calentamiento", "Progresivo, sin objetivo", 1,
            ),
            _repeat(
                2,
                reps,
                [
                    _with_preview(
                        _lap_step(
                            1, STEP_TYPE_RECOVERY, recovery_zone,
                            f"Recupera unos {_fmt_min(CALLE_QUALITY_REST_SECONDS)}. Pulsa LAP cuando el terreno permita la serie.",
                        ),
                        "Descansos", f"{reps} × {_pct_range(QUALITY_RECOVERY_LOW_PCT, QUALITY_RECOVERY_HIGH_PCT)} · terminan con LAP", 1,
                    ),
                    _with_preview(
                        _power_step(2, STEP_TYPE_INTERVAL, QUALITY_INTERVAL_SECONDS, interval_zone),
                        "Series", f"{reps} × {_fmt_min(QUALITY_INTERVAL_SECONDS)} a "
                        f"{_pct_range(QUALITY_INTERVAL_LOW_PCT, QUALITY_INTERVAL_HIGH_PCT)}", 5,
                    ),
                ],
            ),
            _with_preview(
                {
                    "type": "ExecutableStepDTO",
                    "stepOrder": 3,
                    "stepType": STEP_TYPE_COOLDOWN,
                    "endCondition": END_CONDITION_TIME,
                    "endConditionValue": QUALITY_COOLDOWN_SECONDS,
                    "targetType": TARGET_NO_TARGET,
                },
                "Enfriamiento", "Suave, sin objetivo", 1,
            ),
        ]
        total = (
            QUALITY_WARMUP_SECONDS + reps * (CALLE_QUALITY_REST_SECONDS + QUALITY_INTERVAL_SECONDS) + QUALITY_COOLDOWN_SECONDS
        )
        workout = _workout(f"Calidad calle {date_str}", steps, total)
    chips = ["Potencia", "LAP en descansos", f"≈ {round(workout['estimatedDurationInSecs'] / 60)} min"]
    note = {"head": "Tú marcas el ritmo.", "body": "Al acabar cada descanso pulsa LAP en el Edge para empezar la serie."}
    return workout, chips, [], note


def build_plan_workout(
    modality,
    session_type,
    date_str,
    ftp_watts=None,
    planned_tss=None,
    duration_minutes=None,
    ramp_test=False,
    max_minutes=DEFAULT_RODILLO_MAX_MINUTES,
):
    """Sesión del plan adaptada a la modalidad. Devuelve (workout, chips, warnings, note). Lanza
    PlanWorkoutError con un mensaje legible si la combinación no vale (p. ej. el test de rampa fuera del
    rodillo)."""
    if modality not in MODALITIES:
        raise PlanWorkoutError("Modalidad no válida: elige rodillo, gimnasio o calle.")
    if session_type not in ("z2", "quality"):
        raise PlanWorkoutError(f"Tipo de sesión no soportado para envío a Garmin: {session_type}")
    if ramp_test and session_type != "quality":
        raise PlanWorkoutError("El test de rampa es una sesión de calidad.")
    if ramp_test and modality != "rodillo":
        raise PlanWorkoutError(RAMP_TEST_ONLY_RODILLO)
    if modality == "rodillo":
        return _build_rodillo(session_type, date_str, ftp_watts, planned_tss, duration_minutes, ramp_test, max_minutes)
    if modality == "gimnasio":
        return _build_gimnasio(session_type, date_str, planned_tss, duration_minutes)
    return _build_calle(session_type, date_str, ftp_watts, planned_tss, duration_minutes)


def _flat_steps(workout):
    return workout["workoutSegments"][0]["workoutSteps"]


def strip_private(value):
    """Copia del workout sin las claves privadas (`_preview`): lo que se sube a Garmin."""
    if isinstance(value, dict):
        return {k: strip_private(v) for k, v in value.items() if not k.startswith("_")}
    if isinstance(value, list):
        return [strip_private(v) for v in value]
    return value


def summarize_plan_workout(workout, modality, chips, warnings, note):
    """Vista previa de una sesión del plan: una fila por paso (agrupando las repeticiones) con nombre,
    detalle, duración total o fin por LAP, y zona (1-6, para el color), más chips, avisos y la nota."""
    rows = []
    for step in _flat_steps(workout):
        if step["type"] == "RepeatGroupDTO":
            reps = int(step["numberOfIterations"])
            subs = [(sub, reps) for sub in step["workoutSteps"]]
        else:
            subs = [(step, 1)]
        for sub, reps in subs:
            info = sub.get("_preview", {})
            is_lap = sub.get("endCondition", {}).get("conditionTypeId") == END_CONDITION_LAP_BUTTON["conditionTypeId"]
            row = {
                "name": info.get("name", _STEP_TYPE_LABEL.get(sub["stepType"]["stepTypeId"], "Bloque")),
                "detail": info.get("detail", ""),
                "zone": info.get("zone", 2),
                "reps": reps,
                "end": "lap" if is_lap else "time",
                "duration_minutes": None if is_lap else round(sub["endConditionValue"] * reps / 60, 2),
            }
            if sub.get("targetType", {}).get("workoutTargetTypeId") == TARGET_POWER_ZONE["workoutTargetTypeId"]:
                row["target_low_watts"] = sub["targetValueOne"]
                row["target_high_watts"] = sub["targetValueTwo"]
            if sub.get("targetType", {}).get("workoutTargetTypeId") == TARGET_HEART_RATE_ZONE["workoutTargetTypeId"]:
                row["target_hr_zone"] = sub["zoneNumber"]
            rows.append(row)
    # La rampa tiene decenas de escalones: se muestran como una sola fila.
    ramp = [r for r in rows if r["name"] == "Rampa"]
    if len(ramp) > 1:
        first = rows.index(ramp[0])
        merged = dict(ramp[0])
        merged.update(
            detail=f"{len(ramp)} escalones de 1′ · {ramp[0]['target_low_watts']}–{ramp[-1]['target_high_watts']} W · ERG",
            duration_minutes=round(sum(r["duration_minutes"] for r in ramp), 2),
            zone=6,
            target_high_watts=ramp[-1]["target_high_watts"],
        )
        rows = rows[:first] + [merged] + [r for r in rows if r["name"] != "Rampa"][first:]
    return {
        "modality": modality,
        "workout_name": workout["workoutName"],
        "estimated_duration_minutes": round(workout["estimatedDurationInSecs"] / 60),
        "approximate": any(r["end"] == "lap" for r in rows),
        "steps": rows,
        "chips": chips,
        "warnings": warnings,
        "note": note,
    }
