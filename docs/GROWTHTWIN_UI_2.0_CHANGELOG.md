# GrowthTwin UI 2.0 — Visual Upgrade Notes

## Scope
This update improves the existing GrowthTwin interface without replacing the application structure or changing API contracts, routes, data models, or sensor communication logic. The original hero experience and agricultural dark-green/lime visual direction are retained.

## Phase 1 — Visual Foundation
- Refined shared typography hierarchy, spacing, border radii, surfaces, shadows, and form focus states.
- Updated shared sidebar, active navigation, language/theme controls, buttons, cards, and KPI tiles.
- Preserved the existing dark/light theme variables and Bengali/English font stack.

## Phase 2 — Dashboard
- Improved shared section headers, cards, KPI tiles, and responsive spacing.
- Retained the existing dashboard content and interactive components.

## Phase 3 — Sensor & IoT
- Refined sensor mode tabs, sensor status surfaces, live metric cards, and sensor dashboard tiles.
- Simulation and real-sensor identities remain distinguishable through their existing controls and status labels.
- No sensor API or ESP32 communication code was changed.

## Phase 4 — AI Experience
- Applied consistent surfaces and spacing to Crop Advice, General AI Assistant, Plot Twin, FairMarket, SolarFlow, irrigation, and communication pages.
- Improved tab states and farmer-facing form controls while preserving existing page behavior.

## Phase 5 — Polish & Responsiveness
- Added responsive navigation behavior for tablet/mobile widths, compact card layouts, and reduced-motion safeguards.
- Improved hover/focus feedback and light-theme surfaces.

## Validation
- `node --check app/static/gt-shell.js` — passed.
- `node --check app/static/gt-bn.js` — passed.
- `python -m compileall -q app scripts tests` — passed.
- Full pytest collection is currently blocked in this environment because the `langgraph` dependency is not installed (`ModuleNotFoundError: langgraph`). Install `requirements.txt` in the project's intended virtual environment and rerun the full test suite before production deployment.

## Notes
This is a visual/UI upgrade. Backend behavior, external provider credentials, live ESP32 hardware, WhatsApp/SMS delivery, and production integrations require environment-specific testing and cannot be certified from a static ZIP-only validation.
