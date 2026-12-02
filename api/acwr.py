"""ACWR (acute:chronic workload ratio) a partir de la carga de entrenamiento diaria.

Pura (sin Supabase) para poder testearla. Se calcula sobre la SUMA de carga de cada día, con ventanas fijas de
calendario: carga aguda = suma de los últimos 7 días / 7, carga crónica = suma de los últimos 28 días / 28. Los
días sin entreno cuentan como 0. Antes se hacía la media POR ACTIVIDAD, que con pocas actividades se descuadraba:
un solo entreno fuerte o flojo en la semana movía el ratio sin que cambiara la carga real.
"""

from datetime import date, timedelta

ACUTE_DAYS = 7
CHRONIC_DAYS = 28
# Con menos historial que esto el ratio no es fiable (la carga crónica sale artificialmente baja y el ratio se dispara).
MIN_HISTORY_DAYS = 14
PRECAUTION_RATIO = 1.3
REST_RATIO = 1.5


def daily_loads(rows):
    """{fecha ISO: suma de training_load} ignorando actividades sin carga."""
    loads = {}
    for r in rows:
        load = r.get("training_load")
        if load is None:
            continue
        loads[r["date"]] = loads.get(r["date"], 0.0) + float(load)
    return loads


def compute_acwr(rows, target_date, first_activity_date=None):
    """Devuelve {acute_load, chronic_load, acwr_ratio, recommendation, notes}.

    `rows`: actividades con `date` y `training_load` en los 28 días que acaban en `target_date` (inclusive).
    `first_activity_date`: fecha de la primera actividad registrada (para detectar historial corto); si es None
    se omite esa comprobación.
    """
    target = target_date if isinstance(target_date, date) else date.fromisoformat(target_date)
    loads = daily_loads(rows)

    if not loads:
        return {
            "acute_load": None, "chronic_load": None, "acwr_ratio": None, "recommendation": "descanso",
            "notes": "Datos insuficientes: sin actividades registradas en los últimos 28 días.",
        }

    chronic_start = target - timedelta(days=CHRONIC_DAYS - 1)
    acute_start = target - timedelta(days=ACUTE_DAYS - 1)
    chronic_sum = sum(v for d, v in loads.items() if chronic_start <= date.fromisoformat(d) <= target)
    acute_sum = sum(v for d, v in loads.items() if acute_start <= date.fromisoformat(d) <= target)

    acute_load = round(acute_sum / ACUTE_DAYS, 2)
    chronic_load = round(chronic_sum / CHRONIC_DAYS, 2)

    first = None
    if first_activity_date is not None:
        first = first_activity_date if isinstance(first_activity_date, date) else date.fromisoformat(first_activity_date)
    if first is not None and (target - first).days + 1 < MIN_HISTORY_DAYS:
        return {
            "acute_load": acute_load, "chronic_load": chronic_load, "acwr_ratio": None, "recommendation": "normal",
            "notes": f"Historial corto (menos de {MIN_HISTORY_DAYS} días): el ACWR aún no es fiable.",
        }

    if chronic_load == 0:
        return {
            "acute_load": acute_load, "chronic_load": chronic_load, "acwr_ratio": None, "recommendation": "descanso",
            "notes": "Datos insuficientes: carga crónica es 0.",
        }

    ratio = round(acute_load / chronic_load, 2)
    if ratio > REST_RATIO:
        recommendation = "descanso"
    elif ratio > PRECAUTION_RATIO:
        recommendation = "precaucion"
    else:
        recommendation = "normal"
    return {
        "acute_load": acute_load, "chronic_load": chronic_load, "acwr_ratio": ratio,
        "recommendation": recommendation, "notes": None,
    }
