"""
on-time performance MCP server for Cityflo take-home

three tools: was a route late, how late, and show me the raw trips.
kept it simple on purpose — the brief said 2-3 tools, and I think
the whole point is auditability, not feature count.

run with:
    pip install -r requirements.txt
    python server.py
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver.server import MCPServer

DATA_PATH = Path(__file__).parent / "data" / "trips.json"

# 5 min felt like the obvious default but honestly for a premium product
# like Cityflo it might should be 3. keeping it as a named constant so
# it's easy to change without hunting through the logic.
LATE_THRESHOLD_MINUTES = 5

mcp = MCPServer("cityflo-otp")


def _load_trips() -> list[dict]:
    # re-reads the file every call — fine for a small dataset,
    # would cache this in production
    with open(DATA_PATH) as f:
        return json.load(f)["trips"]


def _delay_minutes(trip: dict) -> float:
    # departure slip only, not arrival — that's what the passenger
    # actually experiences. negative means it left early.
    scheduled = datetime.fromisoformat(trip["scheduled_departure"])
    actual = datetime.fromisoformat(trip["actual_departure"])
    return round((actual - scheduled).total_seconds() / 60, 1)


def _filter_trips(
    trips: list[dict],
    route_id: Optional[str] = None,
    vehicle_id: Optional[str] = None,
    date: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> list[dict]:
    # nothing fancy here, just filtering down the list
    result = trips
    if route_id:
        result = [t for t in result if t["route_id"] == route_id]
    if vehicle_id:
        result = [t for t in result if t["vehicle_id"] == vehicle_id]
    if date:
        result = [t for t in result if t["date"] == date]
    if date_from:
        result = [t for t in result if t["date"] >= date_from]
    if date_to:
        result = [t for t in result if t["date"] <= date_to]
    return result


@mcp.tool()
def check_route_status(route_id: str, date: str) -> dict:
    """
    Was this route late on this date?

    Returns a verdict plus a per-trip breakdown — every number here
    can be checked against the raw trips.

    route_id: e.g. "CFR-T1" (Thane -> BKC)
    date: "2026-08-18"
    """
    trips = _filter_trips(_load_trips(), route_id=route_id, date=date)

    if not trips:
        # important: no_data is NOT the same as on_time.
        # a route that didn't run is not a route that ran perfectly.
        return {
            "route_id": route_id,
            "date": date,
            "status": "no_data",
            "message": "no trips found — route may not have run, or wrong date/ID",
            "source_trip_ids": [],
        }

    breakdown = []
    for t in trips:
        delay = _delay_minutes(t)
        breakdown.append({
            "trip_id": t["trip_id"],
            "vehicle_id": t["vehicle_id"],
            "delay_minutes": delay,
            "late": delay > LATE_THRESHOLD_MINUTES,
        })

    max_delay = max(b["delay_minutes"] for b in breakdown)
    any_late = any(b["late"] for b in breakdown)

    return {
        "route_id": route_id,
        "date": date,
        "status": "late" if any_late else "on_time",
        "late_threshold_minutes": LATE_THRESHOLD_MINUTES,
        "worst_delay_minutes": max_delay,
        "trip_breakdown": breakdown,
        "source_trip_ids": [b["trip_id"] for b in breakdown],
    }


@mcp.tool()
def get_trip_details(route_id: str, date: str) -> dict:
    """
    Pull the raw trips for a route + date.

    Use this to double-check whatever check_route_status returned.
    All the timestamps are there so you can verify the maths yourself.

    route_id: e.g. "CFR-T1"
    date: "2026-08-18"
    """
    trips = _filter_trips(_load_trips(), route_id=route_id, date=date)
    return {
        "route_id": route_id,
        "date": date,
        "trip_count": len(trips),
        "trips": trips,
    }


@mcp.tool()
def summarize_route_performance(route_id: str, date_from: str, date_to: str) -> dict:
    """
    On-time rate + delay stats for a route over a date range.

    Includes which specific trips were late so you can go look at them.
    Every trip counts equally — no per-vehicle adjustments, no smoothing.

    route_id: e.g. "CFR-T1"
    date_from / date_to: ISO dates, both inclusive
    """
    trips = _filter_trips(
        _load_trips(), route_id=route_id, date_from=date_from, date_to=date_to
    )

    if not trips:
        return {
            "route_id": route_id,
            "date_from": date_from,
            "date_to": date_to,
            "status": "no_data",
            "source_trip_ids": [],
        }

    delays = [(_delay_minutes(t), t["trip_id"]) for t in trips]
    late_trips = [tid for d, tid in delays if d > LATE_THRESHOLD_MINUTES]
    avg_delay = round(sum(d for d, _ in delays) / len(delays), 1)
    worst_delay, worst_trip_id = max(delays, key=lambda x: x[0])

    return {
        "route_id": route_id,
        "date_from": date_from,
        "date_to": date_to,
        "trip_count": len(trips),
        "late_trip_count": len(late_trips),
        "on_time_rate_pct": round(100 * (1 - len(late_trips) / len(trips)), 1),
        "average_delay_minutes": avg_delay,
        "worst_delay_minutes": worst_delay,
        "worst_delay_trip_id": worst_trip_id,
        "late_trip_ids": late_trips,
        "source_trip_ids": [tid for _, tid in delays],
    }


if __name__ == "__main__":
    mcp.run()
