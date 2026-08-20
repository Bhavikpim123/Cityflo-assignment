# Cityflo On-Time Performance MCP Server

A small MCP server for one ops domain — **on-time performance (OTP)** —
built for the Cityflo AI Engineer take-home. It gives an ops user
(the brief's "Priya") three deterministic tools to answer: *was a route
late, by how much, and which trips is that based on?*

## Why on-time performance

The brief asked for the strongest fit among Cityflo's ops domains. OTP is
a natural pick because the underlying data (scheduled vs. actual times)
is simple, the questions Priya needs answered are concrete, and the
domain has a clear auditability requirement: any delay figure has to be
traceable back to real trips, not a black-box score. No aggregated number
is useful if Priya can't verify it.

## Tools

| Tool | What it answers |
|---|---|
| `check_route_status(route_id, date)` | Was this route late on this date? Returns a verdict, the worst delay in minutes, and a per-trip breakdown. |
| `get_trip_details(route_id, date)` | The raw trips behind a route/date. Use this to verify any number `check_route_status` returned. |
| `summarize_route_performance(route_id, date_from, date_to)` | On-time rate, average delay, and worst delay across a date range. |

**Design choices:**

- **Deterministic** — no LLM calls or randomness inside any tool. Same
  input, same output, every time.
- **Auditable** — every response includes `source_trip_ids` (or a full
  `trip_breakdown`). A number is never presented without the receipts.
- **`no_data` ≠ `on_time`** — if no trips are found for a route/date,
  the status is `no_data`, not `on_time`. A route that didn't run is
  not the same as a route that ran perfectly. See DISAGREEMENTS.md.
- **A trip is "late"** if it departs more than `LATE_THRESHOLD_MINUTES`
  (5, set at the top of `server.py`) after its scheduled departure.
  This is a stated assumption, not a hidden one — it's a constant that's
  easy to find and change.
- **No per-vehicle or per-route special-casing.** Every trip counts
  equally regardless of which vehicle ran it. See DISAGREEMENTS.md for
  why this was an explicit choice.

## Routes (sample data)

| Route ID | Corridor |
|---|---|
| `CFR-T1` | Thane Station → BKC |
| `CFR-A2` | Andheri (W) → Lower Parel |
| `CFR-V3` | Vashi → BKC |

`data/trips.json` is synthetic sample data (6 trips across 3 routes,
4 vehicles, two dates: 2026-08-18 and 2026-08-19). Dates are in IST
(+05:30) throughout.

## Running it

```bash
pip install -r requirements.txt
python server.py
```

This starts the server on stdio transport, ready to be connected to any
MCP-compatible client (Claude Code, Codex, Claude Desktop, etc.).

## Example

```python
>>> check_route_status("CFR-T1", "2026-08-18")
{
  "route_id": "CFR-T1",
  "date": "2026-08-18",
  "status": "late",
  "late_threshold_minutes": 5,
  "worst_delay_minutes": 22.0,
  "trip_breakdown": [
    {"trip_id": "TRP-1001", "vehicle_id": "MH-04-CF-221", "delay_minutes": 3.0, "late": false},
    {"trip_id": "TRP-1002", "vehicle_id": "MH-04-CF-221", "delay_minutes": 22.0, "late": true}
  ],
  "source_trip_ids": ["TRP-1001", "TRP-1002"]
}
```

Every number here can be checked against `data/trips.json` by hand.
TRP-1002 is the evening Thane→BKC run — 22 minutes late on departure,
which is realistic for peak-hour traffic on that corridor.

## Repo contents

```
server.py                  — MCP server with the three tools
data/trips.json            — synthetic sample trip data (Cityflo-flavored Mumbai routes)
requirements.txt           — single dependency: mcp>=2.0.0
README.md                  — this file
DISAGREEMENTS.md           — where I overrode or corrected the AI's suggestions
session_transcript.jsonl   — raw exported session log (JSONL, every step unedited)
transcript.md              — human-readable companion to the JSONL log
```

## Where I disagreed with the AI

See [`DISAGREEMENTS.md`](./DISAGREEMENTS.md) — includes how a hidden
instruction embedded in the assignment handoff was identified and
deliberately not implemented.
