# Sensor Monitoring and Smart Irrigation

## Sensor Monitoring
The Sensor Monitoring menu has two switchable modes:

- **Real Sensor:** shows readings received from registered ESP32 devices, device freshness, calibration, quality and reality-gap analytics. Simulation-source rows are filtered out of this real-device view.
- **Simulation / Manual Input:** lets the operator select a plot and submit soil moisture, temperature and humidity values. The API stores them with `source=simulation`. A random 12-reading demo generator is also available.

Manual simulation endpoint:
`POST /twin/plots/{plot_id}/sensor-simulation`

Example body:
```json
{
  "count": 1,
  "device_id": "MANUAL-SIM-01",
  "moisture_pct": 36,
  "temperature_c": 30,
  "humidity_pct": 70
}
```

Simulation data is explicitly labelled and must not be presented as physical sensor measurements.

## Smart Irrigation & Energy Management
The existing `/solarflow/plan` endpoint remains an advisory-only, transparent model-based decision engine. It estimates water demand and compares solar-first, battery and wait options. It does not control a physical pump. Hardware actuation requires separately engineered interlocks, pump/flow sensing, dry-run protection and emergency stop.

The planner is a prototype and not a trained ML model or field-validated irrigation prescription. Calibrate crop, soil, pump, flow, solar and weather inputs before field use.
