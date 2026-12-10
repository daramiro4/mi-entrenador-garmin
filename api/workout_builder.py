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


# --- Sesión del plan hecha en spinning, por pulso (sin potenciómetro; ajustable) ---
# Z2: la misma duración que la sesión del plan, en Z2 de pulso, con el picante en versión de pulso (3×2' en
# Z4, centrado) si cabe. Calidad: 4×4' en Z4 (el pulso tarda 60-90 s en subir: con 2' no llegaría a Z4).
SPIN_Z2_ZONE = 2
SPIN_Z2_SPICE_REPS = 3
SPIN_Z2_SPICE_WORK_SECONDS = 120
SPIN_Z2_SPICE_WORK_ZONE = 4
SPIN_Z2_SPICE_EASY_SECONDS = 180
SPIN_Z2_SPICE_MIN_FLAT_SECONDS = 600  # Z2 plana mínima fuera del bloque de picante (antes + después)
SPIN_Z2_MIN_MINUTES = 15
SPIN_Z2_MAX_MINUTES = 180
SPIN_QUALITY_WARMUP_SECONDS = 600
SPIN_QUALITY_WORK_SECONDS = 240
SPIN_QUALITY_EASY_SECONDS = 180
SPIN_QUALITY_REPS = 4
SPIN_QUALITY_COOLDOWN_SECONDS = 300
SPIN_QUALITY_WORK_ZONE = 4
SPIN_QUALITY_EASY_ZONE = 2
SPIN_KINDS = ("z2", "quality")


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


# Texto que el Edge muestra en el paso de espera de la calidad en carretera (lap_start).
LAP_WAIT_DESCRIPTION = "Rueda suave. Pulsa Lap cuando el terreno permita la serie."


def _build_quality_workout(planned_tss, ftp_watts, date_str, lap_start=False):
    """Con `lap_start` (calidad en carretera) cada serie va precedida de un paso de espera en Z1-Z2 que solo
    termina al pulsar Lap: así la serie empieza cuando el terreno lo permite, no a mitad de una bajada. La
    recuperación de 3' sigue siendo fija; la espera se suma a ella."""
    warmup_cooldown_tss = 2 * _tss_for_block(QUALITY_WARMUP_SECONDS, QUALITY_WARMUP_COOLDOWN_IF)
    pair_tss = _tss_for_block(QUALITY_INTERVAL_SECONDS, QUALITY_INTERVAL_IF) + _tss_for_block(
        QUALITY_RECOVERY_SECONDS, QUALITY_RECOVERY_IF
    )
    reps = round((planned_tss - warmup_cooldown_tss) / pair_tss) if pair_tss > 0 else QUALITY_MIN_REPS
    reps = max(QUALITY_MIN_REPS, min(QUALITY_MAX_REPS, reps))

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
    if lap_start:
        wait_step = {
            "type": "ExecutableStepDTO",
            "stepOrder": 1,
            "stepType": STEP_TYPE_RECOVERY,
            "description": LAP_WAIT_DESCRIPTION,
            "endCondition": END_CONDITION_LAP_BUTTON,
            "targetType": recovery_zone["targetType"],
            "targetValueOne": recovery_zone["targetValueOne"],
            "targetValueTwo": recovery_zone["targetValueTwo"],
        }
        interval_step["stepOrder"] = 2
        recovery_step["stepOrder"] = 3
        rep_steps = [wait_step, interval_step, recovery_step]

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
        "workoutName": f"Calidad carretera {date_str}" if lap_start else f"Calidad {date_str}",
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


def build_cycling_workout(
    session_type, ftp_watts, date_str, planned_tss=None, duration_minutes=None, ramp_test=False, lap_start=False
):
    """Construye el JSON de un workout de ciclismo para Garmin Connect. `lap_start` solo afecta a la calidad
    (no al test de rampa ni a la Z2): cada serie empieza al pulsar Lap."""
    if ramp_test:
        if session_type != "quality":
            raise ValueError("el test de rampa es una sesión quality")
        return _build_ramp_test_workout(ftp_watts, date_str)
    if session_type == "z2":
        return _build_z2_workout(ftp_watts, date_str, planned_tss=planned_tss, duration_minutes=duration_minutes)
    if session_type == "quality":
        if planned_tss is None:
            raise ValueError("quality requiere planned_tss (no soporta duración fija)")
        return _build_quality_workout(planned_tss, ftp_watts, date_str, lap_start=lap_start)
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


def build_spinning_workout(kind, date_str, duration_minutes=None, spice=True):
    """Sesión del plan (z2 o calidad) para hacerla en una bici de spinning, dirigida por pulso. El test de
    rampa no se convierte: sin potencia no mide nada (lo filtra mi-entrenador-web)."""
    if kind == "z2":
        if not isinstance(duration_minutes, (int, float)) or isinstance(duration_minutes, bool):
            raise ValueError("la Z2 en spinning necesita duration_minutes")
        minutes = max(SPIN_Z2_MIN_MINUTES, min(SPIN_Z2_MAX_MINUTES, round(duration_minutes)))
        total = minutes * 60
        block = SPIN_Z2_SPICE_REPS * (SPIN_Z2_SPICE_WORK_SECONDS + SPIN_Z2_SPICE_EASY_SECONDS)
        flat = total - block
        if spice and flat >= SPIN_Z2_SPICE_MIN_FLAT_SECONDS:
            lead = (flat // 2) // 60 * 60  # el bloque, centrado (a minuto entero)
            steps = [
                _hr_step(1, STEP_TYPE_INTERVAL, lead, SPIN_Z2_ZONE),
                _hr_repeat(
                    2, SPIN_Z2_SPICE_REPS, SPIN_Z2_SPICE_WORK_SECONDS, SPIN_Z2_SPICE_WORK_ZONE,
                    SPIN_Z2_SPICE_EASY_SECONDS, SPIN_Z2_ZONE,
                ),
                _hr_step(3, STEP_TYPE_INTERVAL, flat - lead, SPIN_Z2_ZONE),
            ]
            return _hr_workout(f"Spinning Z2 + picante {date_str}", steps, total)
        return _hr_workout(f"Spinning Z2 {date_str}", [_hr_step(1, STEP_TYPE_INTERVAL, total, SPIN_Z2_ZONE)], total)

    if kind == "quality":
        steps = [
            _hr_step(1, STEP_TYPE_WARMUP, SPIN_QUALITY_WARMUP_SECONDS, SPIN_Z2_ZONE),
            _hr_repeat(
                2, SPIN_QUALITY_REPS, SPIN_QUALITY_WORK_SECONDS, SPIN_QUALITY_WORK_ZONE,
                SPIN_QUALITY_EASY_SECONDS, SPIN_QUALITY_EASY_ZONE,
            ),
            _hr_step(3, STEP_TYPE_COOLDOWN, SPIN_QUALITY_COOLDOWN_SECONDS, 1),
        ]
        total = (
            SPIN_QUALITY_WARMUP_SECONDS
            + SPIN_QUALITY_REPS * (SPIN_QUALITY_WORK_SECONDS + SPIN_QUALITY_EASY_SECONDS)
            + SPIN_QUALITY_COOLDOWN_SECONDS
        )
        return _hr_workout(f"Spinning calidad {date_str}", steps, total)

    raise ValueError(f"tipo de sesión no soportado en spinning: {kind}")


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
