"""Open-Meteo Air Quality fetcher, threshold alert engine, & SVG chart generator."""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx

from aqi_alert_tracker.config import AqiConfig
from aqi_alert_tracker.models import AirQualityReading, AqiAlert, MonitoredLocation
from aqi_alert_tracker.services.calculator import compute_composite_aqi
from aqi_alert_tracker.services.storage import AqiStorage

OPEN_METEO_AQI_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"


def sample_locations() -> list[MonitoredLocation]:
    """Default monitored cities with representative alert thresholds."""
    return [
        MonitoredLocation(name="Delhi", latitude=28.6139, longitude=77.2090, threshold_aqi=150),
        MonitoredLocation(name="Bengaluru", latitude=12.9716, longitude=77.5946, threshold_aqi=120),
        MonitoredLocation(name="London", latitude=51.5072, longitude=-0.1276, threshold_aqi=100),
        MonitoredLocation(
            name="Los Angeles", latitude=34.0522, longitude=-118.2437, threshold_aqi=130
        ),
    ]


def sample_pollutants_map() -> dict[str, tuple[float, float, float]]:
    """Offline realistic pollutant readings `(pm25, pm10, ozone_ppb)` for demo mode."""
    return {
        "Delhi": (118.4, 210.0, 48.0),
        "Bengaluru": (22.5, 48.0, 38.0),
        "London": (8.2, 18.0, 34.0),
        "Los Angeles": (39.0, 65.0, 62.0),
    }


class AqiMonitor:
    """Fetches city air quality metrics, stores series, and sends threshold alerts."""

    def __init__(
        self,
        config: AqiConfig | None = None,
        http_client: httpx.Client | None = None,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        self.config = config or AqiConfig.from_env()
        self.storage = AqiStorage(self.config.db_path)
        self._client = http_client
        self._now = now_fn or (lambda: datetime.now(UTC))

    def seed_defaults(self) -> None:
        """Populate default cities if watchlist is empty."""
        if not self.storage.list_locations():
            for loc in sample_locations():
                self.storage.upsert_location(loc)

    def fetch_city_reading(
        self,
        loc: MonitoredLocation,
        use_sample: bool = False,
    ) -> AirQualityReading:
        """Fetch PM2.5, PM10, and Ozone via Open-Meteo (or offline sample values)."""
        pm25: float | None = None
        pm10: float | None = None
        ozone_ppb: float | None = None

        if use_sample:
            samples = sample_pollutants_map()
            pm25, pm10, ozone_ppb = samples.get(loc.name, (18.0, 35.0, 40.0))
        else:
            client = self._client or httpx.Client(timeout=5.0)
            try:
                resp = client.get(
                    OPEN_METEO_AQI_URL,
                    params={
                        "latitude": loc.latitude,
                        "longitude": loc.longitude,
                        "current": "pm10,pm2_5,ozone",
                    },
                )
                resp.raise_for_status()
                cur = resp.json().get("current", {})
                pm25 = cur.get("pm2_5")
                pm10 = cur.get("pm10")
                # Open-Meteo returns ozone in ug/m3; 1 ppb O3 ~ 2.0 ug/m3 at STP
                if cur.get("ozone") is not None:
                    ozone_ppb = round(float(cur["ozone"]) / 2.0, 1)
            finally:
                if self._client is None:
                    client.close()

        aqi, dom, cat, advice = compute_composite_aqi(
            pm25_ugm3=pm25,
            pm10_ugm3=pm10,
            ozone_ppb=ozone_ppb,
        )
        return AirQualityReading(
            location=loc.name,
            aqi=aqi,
            category=cat,
            dominant_pollutant=dom,
            pm25_ugm3=pm25,
            pm10_ugm3=pm10,
            ozone_ppb=ozone_ppb,
            health_advice=advice,
            recorded_at=self._now(),
        )

    def poll_all(self, use_sample: bool = False) -> tuple[list[AirQualityReading], list[AqiAlert]]:
        """Check every monitored location, save readings, and fire cooldown alerts."""
        readings: list[AirQualityReading] = []
        alerts: list[AqiAlert] = []
        now = self._now()

        for loc in self.storage.list_locations():
            reading = self.storage.save_reading(self.fetch_city_reading(loc, use_sample=use_sample))
            readings.append(reading)

            if reading.aqi >= loc.threshold_aqi:
                last_at = self.storage.last_alert_time(loc.name)
                cooldown = timedelta(minutes=self.config.cooldown_minutes)
                if last_at is None or (now - last_at) >= cooldown:
                    alert = self.storage.save_alert(
                        AqiAlert(
                            location=loc.name,
                            aqi=reading.aqi,
                            threshold=loc.threshold_aqi,
                            category=reading.category,
                            message=(
                                f"AQI Alert for {loc.name}: {reading.aqi} ({reading.category}, "
                                f"dominant={reading.dominant_pollutant}) exceeded threshold "
                                f"{loc.threshold_aqi}."
                            ),
                            created_at=now,
                        )
                    )
                    alerts.append(alert)
                    self._notify_webhook(alert)

        return readings, alerts

    def _notify_webhook(self, alert: AqiAlert) -> None:
        if not self.config.webhook_url:
            return
        try:
            client = self._client or httpx.Client(timeout=3.0)
            client.post(self.config.webhook_url, json=alert.model_dump(mode="json"))
            if self._client is None:
                client.close()
        except httpx.HTTPError:
            pass


def render_aqi_svg(readings: list[AirQualityReading]) -> str:
    """Render an EPA color-coded horizontal SVG AQI chart across monitored cities."""
    width = 660
    row_h = 34
    height = 28 + max(len(readings), 1) * row_h + 12
    bars: list[str] = []
    for idx, r in enumerate(readings):
        y = 28 + idx * row_h
        bw = min(360.0, (r.aqi / 300.0) * 360.0)
        color = (
            "#22c55e"
            if r.aqi <= 50
            else "#eab308"
            if r.aqi <= 100
            else "#f97316"
            if r.aqi <= 150
            else "#ef4444"
            if r.aqi <= 200
            else "#a855f7"
        )
        bars.append(
            f'<text x="12" y="{y + 16}" font-size="12" fill="#e2e8f0">'
            f"{html.escape(r.location)}</text>"
            f'<rect x="135" y="{y + 4}" width="{bw:.1f}" height="16" rx="4" fill="{color}" />'
            f'<text x="{143 + bw:.1f}" y="{y + 16}" font-size="11" fill="#94a3b8">'
            f"AQI {r.aqi} ({html.escape(r.category)})</text>"
        )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" '
        'style="background:#020617;border-radius:8px">'
        '<text x="12" y="18" font-size="13" font-weight="600" fill="#f8fafc">'
        "City AQI Comparison (US-EPA Scale)</text>" + "".join(bars) + "</svg>"
    )
