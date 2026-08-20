"""
Cityflo On-Time Performance MCP Server
========================================

A small, auditable MCP server exposing 3 deterministic tools that let an
operations user (the brief's "Priya") answer: "was a route late, by how
much, and which trips is that based on?"

Design principles (see README for the full rationale):
  1. Deterministic  - same input always produces the same output. No LLM
     calls, no randomness inside any tool.
  2. Auditable      - every aggregate number returned includes the
     trip_ids it was computed from, so any figure can be traced back to
     raw records.
  3. Transparent    - there is no mechanism anywhere in this server for
     suppressing, adjusting, or hiding data for a specific vehicle,
     route, or date. See DISAGREEMENTS.md for why that matters here.

Run with:
    pip install -r requirements.txt
    python server.py
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver.server import MCPServer

# Path to synthetic trip data, relative to this file
DATA_PATH = Path(__file__).parent / "data" / "trips.json"

# A trip is "late" if its actual departure is more than this many minutes
# after its scheduled departure. This is a stated assumption, not a hidden
# one — change it here and every tool picks it up automatically.
LATE_THRESHOLD_MINUTES = 5

mcp = MCPServer("cityflo-otp")


def _load_trips() -> list[dict]:
    with open(DATA_PATH) as f:
        return json.load(f)["trips"]


def _delay_minutes(trip: dict) -> float:
    """
    Minutes late at departure. Negative = departed early.
    Measured from scheduled_departure to actual_departure only.
    Arrival delay is available in the raw trip data but not used for
    the late/on-time verdict — departure slip is what passengers feel.
    """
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
    Was this route late on this date, and by how much?

    Args:
        route_id: e.g. "CFR-T1" (Thane → BKC)
        date: ISO date, e.g. "2026-08-18"

    Returns a per-trip breakdown plus a route-level verdict for that date.
    Every figure cites the trip_id(s) it came from so any number can be
    verified against raw data.
    """
    trips = _filter_trips(_load_trips(), route_id=route_id, date=date)

    if not trips:
        return {
            "route_id": route_id,
            "date": date,
            "status": "no_data",
            "message": (
                "No trips found for this route and date. This is distinct "
                "from on_time — the route may not have run, or the date/ID "
                "may be wrong."
            ),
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
    Return the raw trips behind a route/date so a human can verify
    any on-time-performance figure by hand.

    Args:
        route_id: e.g. "CFR-T1"
        date: ISO date, e.g. "2026-08-18"

    Use this when check_route_status or summarize_route_performance
    returns a number you want to trace back to source records.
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
    Aggregate on-time performance for a route across a date range.

    Args:
        route_id: e.g. "CFR-T1"
        date_from: ISO date, inclusive, e.g. "2026-08-18"
        date_to: ISO date, inclusive, e.g. "2026-08-19"

    Returns on-time rate and average/worst delay, all traceable to
    specific trip_ids. No figure here is smoothed, rounded away, or
    adjusted per vehicle — every trip in the range counts equally,
    regardless of which vehicle ran it.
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
