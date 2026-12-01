"""VO2max que Garmin Connect tiene registrado (`get_max_metrics`).

La respuesta (una lista con un elemento por día, o un dict) trae secciones `cycling` y `generic`, cada una
con `vo2MaxPreciseValue` / `vo2MaxValue`. La librería no documenta el formato, así que la extracción es
defensiva y exige un valor razonable. Se prefiere el de ciclismo; si no hay, el genérico. Funciones puras,
sin red.
"""

VO2MAX_MIN = 15
VO2MAX_MAX = 95
SPORTS = ("cycling", "generic")
VALUE_KEYS = ("vo2MaxPreciseValue", "vo2MaxValue")


def _plausible(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return round(float(value), 1) if VO2MAX_MIN <= value <= VO2MAX_MAX else None


def _section_value(section):
    if not isinstance(section, dict):
        return None
    for key in VALUE_KEYS:
        found = _plausible(section.get(key))
        if found is not None:
            return found
    return None


def extract_vo2max(payload):
    """`{"value": 52.3, "sport": "cycling"|"generic"}` o None si no hay un valor razonable."""
    entries = payload if isinstance(payload, list) else [payload]
    # En una serie, el último elemento es el más reciente.
    for entry in reversed(entries):
        if not isinstance(entry, dict):
            continue
        for sport in SPORTS:
            value = _section_value(entry.get(sport))
            if value is not None:
                return {"value": value, "sport": sport}
    return None
