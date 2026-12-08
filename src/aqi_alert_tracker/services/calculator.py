"""US-EPA piecewise linear AQI calculator for PM2.5, PM10, and Ozone."""

from __future__ import annotations

# Breakpoints: (C_low, C_high, I_low, I_high)
_PM25_BREAKPOINTS = [
    (0.0, 9.0, 0, 50),
    (9.1, 35.4, 51, 100),
    (35.5, 55.4, 101, 150),
    (55.5, 125.4, 151, 200),
    (125.5, 225.4, 201, 300),
    (225.5, 500.4, 301, 500),
]

_PM10_BREAKPOINTS = [
    (0.0, 54.0, 0, 50),
    (55.0, 154.0, 51, 100),
    (155.0, 254.0, 101, 150),
    (255.0, 354.0, 151, 200),
    (355.0, 424.0, 201, 300),
    (425.0, 604.0, 301, 500),
]

_OZONE_PPB_BREAKPOINTS = [
    (0.0, 54.0, 0, 50),
    (55.0, 70.0, 51, 100),
    (71.0, 85.0, 101, 150),
    (86.0, 105.0, 151, 200),
    (106.0, 200.0, 201, 300),
]


def _interp(conc: float, table: list[tuple[float, float, int, int]]) -> int:
    val = max(0.0, conc)
    for c_lo, c_hi, i_lo, i_hi in table:
        if val <= c_hi:
            if val < c_lo:
                c_lo = val
            return int(round(((i_hi - i_lo) / max(c_hi - c_lo, 1e-6)) * (val - c_lo) + i_lo))
    return 500


def classify_aqi(aqi: int) -> tuple[str, str]:
    """Return `(EPA Category, Health Guidance)` for an integer AQI."""
    if aqi <= 50:
        return "Good", "Air quality is satisfactory with little or no risk."
    if aqi <= 100:
        return (
            "Moderate",
            "Unusually sensitive individuals should consider limiting outdoor effort.",
        )
    if aqi <= 150:
        return (
            "Unhealthy for Sensitive Groups",
            "Sensitive groups should limit prolonged outdoor exertion.",
        )
    if aqi <= 200:
        return "Unhealthy", "Everyone may begin to experience health effects; wear a mask outdoors."
    if aqi <= 300:
        return (
            "Very Unhealthy",
            "Health alert: avoid prolonged outdoor exertion; use air purifiers.",
        )
    return "Hazardous", "Emergency conditions: remain indoors with filtered air."


def compute_composite_aqi(
    pm25_ugm3: float | None = None,
    pm10_ugm3: float | None = None,
    ozone_ppb: float | None = None,
) -> tuple[int, str, str, str]:
    """Compute overall AQI across provided pollutants.

    Returns `(overall_aqi, dominant_pollutant, category, health_advice)`.
    """
    subs: dict[str, int] = {}
    if pm25_ugm3 is not None:
        subs["PM2.5"] = _interp(round(pm25_ugm3, 1), _PM25_BREAKPOINTS)
    if pm10_ugm3 is not None:
        subs["PM10"] = _interp(round(pm10_ugm3, 0), _PM10_BREAKPOINTS)
    if ozone_ppb is not None:
        subs["O3"] = _interp(round(ozone_ppb, 0), _OZONE_PPB_BREAKPOINTS)

    if not subs:
        cat, adv = classify_aqi(0)
        return 0, "None", cat, adv

    dominant = max(subs, key=lambda k: subs[k])
    overall = subs[dominant]
    cat, adv = classify_aqi(overall)
    return overall, dominant, cat, adv
