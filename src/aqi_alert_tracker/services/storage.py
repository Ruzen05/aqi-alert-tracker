"""SQLite storage for tracked cities, AQI measurement series, & cooldown alerts."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from aqi_alert_tracker.models import AirQualityReading, AqiAlert, MonitoredLocation


class AqiStorage:
    """Thread-safe SQLite store for air quality monitoring."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS locations (
                    name TEXT PRIMARY KEY,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    threshold_aqi INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS readings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location TEXT NOT NULL,
                    aqi INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    dominant_pollutant TEXT NOT NULL,
                    pm25_ugm3 REAL,
                    pm10_ugm3 REAL,
                    ozone_ppb REAL,
                    health_advice TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    location TEXT NOT NULL,
                    aqi INTEGER NOT NULL,
                    threshold INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def upsert_location(self, loc: MonitoredLocation) -> None:
        """Register or update a monitored city/station."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO locations (name, latitude, longitude, threshold_aqi)
                VALUES (?, ?, ?, ?)
                """,
                (loc.name.strip(), loc.latitude, loc.longitude, loc.threshold_aqi),
            )

    def list_locations(self) -> list[MonitoredLocation]:
        """Return all monitored cities."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM locations ORDER BY name").fetchall()
        return [
            MonitoredLocation(
                name=r["name"],
                latitude=r["latitude"],
                longitude=r["longitude"],
                threshold_aqi=r["threshold_aqi"],
            )
            for r in rows
        ]

    def save_reading(self, reading: AirQualityReading) -> AirQualityReading:
        """Persist a single pollutant/AQI observation."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO readings
                    (location, aqi, category, dominant_pollutant, pm25_ugm3,
                     pm10_ugm3, ozone_ppb, health_advice, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reading.location,
                    reading.aqi,
                    reading.category,
                    reading.dominant_pollutant,
                    reading.pm25_ugm3,
                    reading.pm10_ugm3,
                    reading.ozone_ppb,
                    reading.health_advice,
                    reading.recorded_at.isoformat(),
                ),
            )
            reading.id = cur.lastrowid
        return reading

    def latest_readings(self) -> list[AirQualityReading]:
        """Return the latest observation per location sorted by worst AQI first."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM readings
                WHERE id IN (SELECT MAX(id) FROM readings GROUP BY location)
                ORDER BY aqi DESC
                """
            ).fetchall()
        return [
            AirQualityReading(
                id=r["id"],
                location=r["location"],
                aqi=r["aqi"],
                category=r["category"],
                dominant_pollutant=r["dominant_pollutant"],
                pm25_ugm3=r["pm25_ugm3"],
                pm10_ugm3=r["pm10_ugm3"],
                ozone_ppb=r["ozone_ppb"],
                health_advice=r["health_advice"],
                recorded_at=datetime.fromisoformat(r["recorded_at"]),
            )
            for r in rows
        ]

    def last_alert_time(self, location: str) -> datetime | None:
        """Return timestamp of the most recent alert for `location`."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT created_at FROM alerts WHERE location = ? ORDER BY id DESC LIMIT 1",
                (location,),
            ).fetchone()
        return datetime.fromisoformat(row["created_at"]) if row else None

    def save_alert(self, alert: AqiAlert) -> AqiAlert:
        """Persist an AQI threshold alert."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO alerts (location, aqi, threshold, category, message, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    alert.location,
                    alert.aqi,
                    alert.threshold,
                    alert.category,
                    alert.message,
                    alert.created_at.isoformat(),
                ),
            )
            alert.id = cur.lastrowid
        return alert

    def list_alerts(self, limit: int = 50) -> list[AqiAlert]:
        """Fetch newest AQI threshold alerts."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            AqiAlert(
                id=r["id"],
                location=r["location"],
                aqi=r["aqi"],
                threshold=r["threshold"],
                category=r["category"],
                message=r["message"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]
