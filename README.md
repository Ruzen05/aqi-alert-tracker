# aqi-alert-tracker

[![CI](https://github.com/Ruzen05/aqi-alert-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruzen05/aqi-alert-tracker/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

An Air Quality Index (AQI) monitoring tool that implements US-EPA piecewise linear breakpoints across PM2.5, PM10, and Ozone, polls live no-key Open-Meteo Air Quality feeds, deduplicates alerts over a cooldown window, dispatches webhook notifications, and presents an EPA color-coded FastAPI dashboard and Rich CLI.

## Architecture

```mermaid
flowchart LR
    Feed["Open-Meteo Air Quality API / Offline Sample"] --> Calc["US-EPA Piecewise AQI Calculator (PM2.5/PM10/O3)"]
    Calc --> Store["SQLite Readings & Alert Cooldown Store"]
    Store -- AQI >= Threshold --> Webhook["Webhook POST & Alert Log"]
    Store --> UI["FastAPI EPA Color SVG Dashboard & Rich CLI"]
```

## Quickstart

```bash
uv sync --dev

# Compute EPA AQI directly from pollutant concentrations
uv run aqi-watch calc --pm25 85.0 --pm10 140.0

# Run multi-city AQI survey demo offline
uv run aqi-watch demo

# Launch FastAPI dashboard on http://127.0.0.1:8000
uv run aqi-watch serve
```

## Running Tests

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```
