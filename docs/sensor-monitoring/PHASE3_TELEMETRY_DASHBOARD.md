# GrowthTwin Phase 3 — Sensor Telemetry Dashboard

## What changed

- The Real Sensor tab now displays the latest **real-device** soil moisture, air temperature, and air humidity values when those fields are present in ESP32 telemetry.
- The dashboard shows telemetry freshness (`FRESH`, `STALE`, `OFFLINE`) using the age of the last stored real reading: up to 120 seconds, 121–300 seconds, and more than 300 seconds respectively.
- The freshness label is a last-reading freshness indicator, not a hardware heartbeat. It cannot prove that a device is physically connected.
- Historical chart and table use records whose `source` is exactly `real`. Simulation records are deliberately excluded.
- The recent readings table now includes temperature and humidity columns.
- Simulation Lab accepts 1–100 generated samples per submission. These remain labelled `simulation` and are not merged into the Real Sensor dashboard.
- Real telemetry refreshes periodically while Sensor Monitoring is visible, and can also be refreshed manually.

## Data source and limitations

The ESP32 ingestion endpoint currently accepts raw soil-moisture ADC plus optional temperature and humidity. Soil moisture is calibrated server-side. This release does not invent pH, EC, NPK, rainfall, solar-power, battery, or flow-meter telemetry. Those measurements remain unavailable until matching hardware and ingestion fields are implemented.

The irrigation module currently documents its moisture state as simulated unless a real sensor integration calls its `push_sensor` hook. Pump controls are therefore not proof of a physical pump/relay connection. SolarFlow remains advisory and does not operate a pump.

## Freshness interpretation

| Status | Last stored real reading | Meaning |
|---|---:|---|
| FRESH | 0–120 seconds | Recent telemetry has arrived |
| STALE | 121–300 seconds | Reading is aging; inspect the device/network |
| OFFLINE | More than 300 seconds | No recent telemetry; this is not a heartbeat-based diagnosis |

## Validation checklist

1. Create/select an active Plot Twin plot.
2. Provision an ESP32 device and configure its calibration and device token.
3. Send readings to `POST /twin/device/readings` with `X-Sensor-Token`.
4. Confirm the Real Sensor dashboard shows the real reading and its timestamp.
5. Generate Simulation Lab samples and confirm the Real Sensor chart/table do not change to simulation values.
6. Stop sending real telemetry and confirm the freshness status ages from FRESH to STALE and then OFFLINE.

No physical ESP32, relay, pump, pH/EC/NPK probe, or solar-energy meter was available for hardware-in-the-loop testing as part of this code update.

The sensor-readings API merges normalized-table records with plot-state fallback histories and de-duplicates matching samples. This prevents a table that currently contains only simulation samples from masking real readings retained in plot state.
