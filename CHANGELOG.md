# Changelog

## 0.1.0 - 2026-12-08

- Initial release of `aqi-alert-tracker`.
- Implemented US-EPA piecewise linear AQI calculator for PM2.5, PM10, and Ozone with dominant pollutant & health band output.
- Added Open-Meteo Air Quality HTTP fetcher with SQLite city watchlist, reading history, and cooldown-deduplicated threshold alerts.
- Added webhook notifications, inline SVG city comparison bars, Rich CLI (`aqi-watch`), and FastAPI dashboard.
