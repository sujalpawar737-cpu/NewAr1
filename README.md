# AdaptTwin | Factory reliability & production coordination

A local-first, full-stack demonstration for a **fictional Pune beverage-packaging plant**. AdaptTwin connects maintenance events to production context: it prioritises reviewable work, protects the shift plan, and records what people decide. This is a student demonstrator, not a validated industrial control system.

## Run

```bash
python app.py
```
Open http://localhost:8000. Python 3.10+; no third-party packages, cloud account, API key, or build step. SQLite is created at `data/adapttwin.db`; demo fixtures are seeded on first run. Set `HOST`/`PORT` to change the bind address/port.

## What works

- Asset register and shift-aware reliability overview for named equipment (Filler 2, Rinser 1, Labeller 1, etc.).
- Transparent deterministic risk triage based on recent stoppage frequency, repeat causes and repair-time trend. Scores are **heuristics**, not trained failure probabilities or remaining-life estimates; sparse histories are explicitly marked low confidence.
- Work-order workflow: create, assign, approve, close and record an outcome. Every decision is persisted to SQLite and shown in the activity log.
- Data-quality report; CSV upload/preview/import with row validation and review queue. Sample template at `data/templates/maintenance_events.csv`.
- Shift production logging (product, scheduled time, planned stops, runtime, ideal rate, total/good units) with OEE recalculated from those persisted records; the bundled shift history is clearly synthetic.
- OEE components and downtime Pareto, cost exposure (illustrative rupees/minute), and a what-if discussion aid for maintenance windows. Scenario outputs are explicitly not forecasts.
- Role selector is a UI demonstration only, not authentication/authorization. JSON API is documented in `docs/API.md`.

## Data provenance and honest limits

All plant names, event histories, production rates, and cost rates bundled here are **fictional, deterministic demo fixtures**. No actual factory data or live sensors are connected. Do not present these fixture analytics as field evidence. The import format is an adaptable starting schema; map it with a factory data owner and validate timestamps, asset IDs, units, shift boundaries, planned stops, and event definitions before use. Never upload confidential plant data to a public repository.

For model-development reference, UCI's **AI4I 2020** is a synthetic 10,000-row benchmark, not actual factory telemetry and has no unit identity/time history. Its CC BY 4.0 terms require attribution: Matzka (2020), UCI Machine Learning Repository, DOI [10.24432/C5HS5C](https://doi.org/10.24432/C5HS5C). Use only for sensor-feature experiments, not to claim real plant validation. A real deployment should start with anonymised maintenance + production logs from a consenting plant and evaluate on future time windows and held-out machines.

## Architecture

- `app.py`: Python standard-library HTTP server, JSON API, SQLite persistence, validation and heuristic analytics.
- `static/`: responsive single-page interface; no frontend framework dependency.
- `data/`: import template and runtime database (ignored by Git).

## Safety & next steps

This system does not issue machine commands, certify safety, or automatically dispatch a technician. A supervisor must verify each suggestion against OEM guidance, food-safety sanitation windows, lockout/tagout and local procedures. Before operational use: authenticate roles, add backups and audit retention, integrate approved CMMS/PLC gateways read-only first, establish a data-sharing agreement, validate alert calibration with reliability engineers, test recovery/security, and deploy behind the plant network's controls. WhatsApp/email and Firebase are intentionally not faked; add only through an approved provider and consented credentials.

## Tests

```bash
python -m unittest discover -s tests -v
```
