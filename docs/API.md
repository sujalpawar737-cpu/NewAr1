# AdaptTwin local API

The server binds to `0.0.0.0:8000` by default. JSON responses. No authentication is included; do not expose this demo beyond a trusted local network.

- `GET /api/health` — process liveness.
- `GET /api/dashboard` — asset triage, active orders, latest events, completeness checks, downtime causes and activity log.
- `POST /api/orders` — `{asset,title,priority,owner,due,rationale}`; creates a Proposed work order.
- `POST /api/orders/{id}` — `{action:"approve"|"start"|"close"|"reject"}`. `{action:"feedback",outcome,note}` records a post-work outcome.
- `POST /api/events` — `{asset,occurred_at,duration_min,cause,action}`; manual entries are pending review.
- `POST /api/review` — `{id,asset,occurred_at,duration_min,cause,action}`; corrects and accepts an entry.
- `POST /api/import` — `{rows:[{asset,occurred_at,duration_min,cause,action,shift}]}`; valid CSV rows enter pending review; invalid rows return row numbers and reasons.

All state is stored in `data/adapttwin.db` (SQLite). Use an external backup process before experimenting with important data. This development server has no production security controls.
