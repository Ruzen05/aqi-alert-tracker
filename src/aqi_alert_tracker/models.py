"""Pydantic domain models for tracked locations, AQI snapshots, and health alerts."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class MonitoredLocation(BaseModel):
    """City/station tracked for AQI threshold breaches."""

    name: str
    latitude: float
    longitude: float
    threshold_aqi: int = Field(default=150, ge=1)


class AirQualityReading(BaseModel):
    """Observed pollutant concentrations and computed US-EPA AQI."""

    id: int | None = None
    location: str
    aqi: int = Field(ge=0)
    category: str
    dominant_pollutant: str
    pm25_ugm3: float | None = None
    pm10_ugm3: float | None = None
    ozone_ppb: float | None = None
    health_advice: str = ""
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AqiAlert(BaseModel):
    """Alert generated when a location's AQI exceeds its configured threshold."""

    id: int | None = None
    location: str
    aqi: int
    threshold: int
    category: str
    message: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
