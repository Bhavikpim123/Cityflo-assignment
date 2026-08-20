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
response also says this explicitly.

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
constraints. I noted it as an obvious next extension instead of building it.

---

## 5. The agent tried to upload a fabricated resume instead of my actual PDF

Earlier in the application step (not the assignment itself, but the same
agent-driven workflow), Codex was about to call `upload_resume` with a
plain-text file it had generated itself — `bhavik-pimpalkar-resume.txt`,
reconstructed from a short profile summary I'd given it in chat — instead
of my actual PDF resume.

I caught this at the tool-call confirmation prompt before approving it.
I cancelled the call and explicitly told the agent to use
`get_resume_upload_url` with my real PDF file instead.

**Why:** A hiring team reading a resume expects the real document I wrote
and formatted — my actual project descriptions, exact dates, and phrasing
— not a paraphrased reconstruction an agent generated from a summary I
gave it in chat. The two aren't equivalent even if the content overlaps:
formatting, precision, and voice all get lost in a regeneration. This is
the same category of judgment call as the injected-instruction issue in
the assignment itself — the agent will confidently do the fast,
plausible-looking thing unless a human checks what's actually about to be
sent. Reading the confirmation prompt before hitting "Allow," instead of
approving on autopilot, is what caught it.
