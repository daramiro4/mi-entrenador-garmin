"""Serie temporal (vatios, pulso, cadencia) de una actividad de Garmin, reducida para guardarla en Supabase.

Pura (sin red ni Supabase) para poder testearla. `get_activity_details` de garminconnect devuelve
`metricDescriptors` (qué es cada columna) y `activityDetailMetrics` (una fila `metrics` por muestra, alineada con los
descriptores). Garmin ya limita las muestras con `maxchart`; aquí solo se extrae lo útil y se redondea.
"""

# Clave de Garmin -> nombre en la serie guardada.
SERIES_KEYS = {
    "directPower": "power",
    "directHeartRate": "hr",
    "directBikeCadence": "cadence",
}
TIME_KEY = "sumDuration"
# Garmin devuelve las muestras ya reducidas a ~esto; más no aporta nada a una gráfica.
MAX_CHART_POINTS = 1200


def extract_series(details):
    """Devuelve {"t": [...], "power": [...], "hr": [...], "cadence": [...]} o None si no hay serie utilizable.

    `t` son segundos desde el inicio. Los valores sueltos que falten quedan como None para no desalinear las listas.
    Solo se incluyen las series con algún dato real.
    """
    if not isinstance(details, dict):
        return None
    descriptors = details.get("metricDescriptors") or []
    rows = details.get("activityDetailMetrics") or []
    if not descriptors or not rows:
        return None

    index_by_key = {}
    for d in descriptors:
        key, idx = d.get("key"), d.get("metricsIndex")
        if isinstance(key, str) and isinstance(idx, int):
            index_by_key[key] = idx

    time_idx = index_by_key.get(TIME_KEY)
    if time_idx is None:
        return None

    def at(metrics, idx):
        if idx is None or not isinstance(metrics, list) or idx >= len(metrics):
            return None
        value = metrics[idx]
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    times, columns = [], {name: [] for name in SERIES_KEYS.values()}
    for row in rows:
        metrics = row.get("metrics") if isinstance(row, dict) else None
        t = at(metrics, time_idx)
        if t is None:
            continue
        times.append(round(t))
        for key, name in SERIES_KEYS.items():
            v = at(metrics, index_by_key.get(key))
            columns[name].append(round(v) if v is not None else None)

    if len(times) < 2:
        return None

    step = max(1, -(-len(times) // MAX_CHART_POINTS))  # ceil
    series = {"t": times[::step]}
    for name, values in columns.items():
        if any(v is not None for v in values):
            series[name] = values[::step]
    # Sin vatios ni pulso no hay nada que dibujar.
    if "power" not in series and "hr" not in series:
        return None
    return series
