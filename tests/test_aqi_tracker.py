"""Tests for EPA AQI breakpoint math, Open-Meteo parsing, cooldown alerts, API, & CLI."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from aqi_alert_tracker.cli import app as cli_app
from aqi_alert_tracker.config import AqiConfig
from aqi_alert_tracker.models import MonitoredLocation
from aqi_alert_tracker.services.calculator import compute_composite_aqi
from aqi_alert_tracker.services.monitor import AqiMonitor
from aqi_alert_tracker.web import create_web_app


def test_epa_breakpoints_and_dominant_pollutant() -> None:
    aqi_good, dom, cat, _ = compute_composite_aqi(pm25_ugm3=8.0, pm10_ugm3=20.0, ozone_ppb=30.0)
    assert aqi_good <= 50 and cat == "Good"

    aqi_unhealthy, dom2, cat2, _ = compute_composite_aqi(pm25_ugm3=95.0, pm10_ugm3=80.0)
    assert 151 <= aqi_unhealthy <= 200
    assert dom2 == "PM2.5"
    assert cat2 == "Unhealthy"


def test_open_meteo_fetch_cooldown_alerts_and_webhooks(tmp_path: Path) -> None:
    clock = [datetime(2026, 8, 1, 8, 0, 0, tzinfo=UTC)]
    webhooks: list[dict[str, object]] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "POST":
            webhooks.append(json.loads(req.content.decode("utf-8")))
            return httpx.Response(200)
        return httpx.Response(
            200,
            json={"current": {"pm2_5": 110.0, "pm10": 180.0, "ozone": 90.0}},
        )

    cfg = AqiConfig(
        db_path=tmp_path / "aqi.db",
        cooldown_minutes=60,
        webhook_url="https://hooks.example.test/aqi",
    )
    mon = AqiMonitor(
        config=cfg,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        now_fn=lambda: clock[0],
    )
    mon.storage.upsert_location(
        MonitoredLocation(name="TestCity", latitude=28.6, longitude=77.2, threshold_aqi=150)
    )

    readings1, alerts1 = mon.poll_all(use_sample=False)
    assert readings1[0].aqi >= 170
    assert len(alerts1) == 1
    assert len(webhooks) == 1

    # Within 60m cooldown -> suppressed
    clock[0] += timedelta(minutes=20)
    _r2, alerts2 = mon.poll_all(use_sample=False)
    assert alerts2 == []

    # Past cooldown -> alerts again
    clock[0] += timedelta(minutes=50)
    _r3, alerts3 = mon.poll_all(use_sample=False)
    assert len(alerts3) == 1


def test_web_api_and_cli(tmp_path: Path) -> None:
    cfg = AqiConfig(db_path=tmp_path / "web_aqi.db")
    client = TestClient(create_web_app(config=cfg, seed_sample=True))
    assert client.get("/").status_code == 200
    assert "<svg" in client.get("/").text
    assert client.get("/api/calc", params={"pm25": 60.0}).json()["category"] == "Unhealthy"
    assert len(client.get("/api/cities").json()["cities"]) == 4

    runner = CliRunner()
    res = runner.invoke(cli_app, ["demo", "--db-path", str(tmp_path / "cli_aqi.db")])
    assert res.exit_code == 0
    assert "Delhi" in res.output
