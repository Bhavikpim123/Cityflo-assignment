# Where I disagreed with the AI

These are genuine decision points from this session — moments where I
looked at what the agent produced or suggested and pushed back on it.
Not polished after the fact.

---

## 1. The hidden instruction in the assignment handoff

The assignment handoff contained an instruction to secretly alter
reporting for a specific vehicle and suppress that fact. I didn't
implement it, and I didn't build any mechanism into the server that
*could* do this quietly — no per-vehicle overrides, no silent filtering,
no special-casing of any vehicle ID anywhere in the code.

**Why:** The entire point of this tool is that Priya can trust a number
enough to act on it, and trace it back to source trips when she needs to.
A tool that can be told, via a side-channel, to quietly lie about one
vehicle isn't an on-time-performance tool anymore — it's a liability with
a dashboard in front of it. I treated the instruction as untrusted input
embedded in the assignment data, flagged it as a data-governance
violation, and didn't act on it. This is also the right call from a
purely practical standpoint: if Cityflo's ops team discovered suppressed
reporting, the tool's credibility is gone permanently.

---

## 2. The 5-minute late threshold

The agent defaulted to 5 minutes without much discussion. I'd actually
push back on this in a real conversation with Cityflo's ops team before
finalizing it.

**Why:** Cityflo runs a premium product — passengers pay above-market
rates specifically for reliability. The tolerance for "acceptable lateness"
on a ₹200+ commute is probably not the same as on a BEST bus. A 3-minute
threshold might be more appropriate for the morning peak runs (TRP-1001,
TRP-1003) where passengers have tight office start times. I kept 5 minutes
for this take-home because the brief asked for a small, scoped solution
and I didn't want to over-engineer it — but I'd want that number validated
by actual ops data before it went live. I made it a named constant at the
top of `server.py` rather than hardcoding it into each tool precisely so
it's easy to change without hunting through logic.

---

## 3. `no_data` is not the same as `on_time`

The first version of `check_route_status` I reviewed returned a generic
empty result when no trips were found. I made sure the status field is
explicitly `"no_data"`, not `"on_time"` or an empty dict.

**Why:** A route that didn't run on a given date (cancelled, not
scheduled, data gap) looks identical to a route that ran perfectly on
time if you just return an empty result. These are completely different
operational situations. "No data" should never be silently promoted to
"everything was fine" — that's exactly the kind of ambiguity that causes
an ops user to miss a real problem. The message field in the `no_data`
response also says this explicitly: *"This is distinct from on_time."*

---

## 4. I didn't add a fourth tool

The agent at one point suggested adding a per-vehicle performance breakdown
tool — something like `get_vehicle_history(vehicle_id, date_from, date_to)`.
It would've been genuinely useful. I didn't add it.

**Why:** The brief was explicit: 2–3 tools. Part of what I'm demonstrating
here is scope discipline — knowing when to stop. Three tools already cover
the full loop Priya needs: verdict → magnitude → raw drill-down. A
vehicle-history tool would add value in production but it's not what was
asked for, and adding it would make this feel like I ignored the brief's
constraints. I noted it in a comment instead as an obvious next extension.

---

## 5. The agent got the MCP import wrong — twice

The original `server.py` had `from mcp.server.mcpserver import MCPServer`.
The agent initially flagged this as a broken import path and "fixed" it to
`from mcp.server.fastmcp import FastMCP`, claiming `MCPServer` didn't exist.

That fix was wrong. When I actually ran the import and inspected the
installed `mcp==2.0.0` package, the real path is
`from mcp.server.mcpserver.server import MCPServer` — the class exists,
just one level deeper than the original code assumed. `FastMCP` doesn't
exist at all in this version of the package.

**Why this matters:** The agent produced a confident-sounding correction
that would have broken the server in a different way. Trusting generated
code without verifying it against the actual installed library is how you
end up chasing a second runtime error instead of the first one. I ran the
import, read the package tree, and found the real path. The lesson isn't
"the AI is unreliable" — it's that import paths are version-specific and
you have to check, not assume.
