# Changelog

## 1.0.0 - 2026-12-17

Initial release.

* Offline audit of one Intercom conversations CSV export,
  one conversation per row, focused on what the Fin AI
  agent actually did. Only the conversation id column is
  required; header matching is case-insensitive and accepts
  the Intercom export labels (Conversation ID, Created At,
  State, Assignee, Team, Customer Email, Fin AI Agent
  Involved, Fin Resolution, CSAT Rating, Reopened Count)
  as well as snake_case. A column is claimed by the first
  field whose spelling matches it, so a bare Source column
  is the channel and a bare Rating column is CSAT. A file
  with no conversation id column is rejected with exit 2.
  Absent optional columns switch their checks off and are
  named in the report as skipped.
* Fin outcomes are read as confirmed resolution, assumed
  resolution, routed to support, unresolved, unanswered or
  negative feedback, with common variants accepted. A
  recorded outcome counts as Fin involvement even when the
  involved flag is blank. Duration columns are read in the
  unit the header names (minutes, seconds or hours), and
  duration strings like 1h 30m or 02:30:00 carry their own
  units. A generic duration header is read as minutes.
* Aging is judged as of the newest date in the file by
  default, printed in every report, with `--as-of` to
  override, so the same export always audits the same way.
  Dates are judged at day granularity.
* Errors: missing or duplicate conversation id, Fin
  resolution the customer rated at or below
  `--low-csat-threshold` (default 2), Fin escalation routed
  to support and left open with no assignee and no team,
  Fin outcome recorded where Fin was not involved,
  resolved-by-Fin flag contradicting the outcome, closed
  date before created date, CSAT outside 1 to 5 or
  unreadable, unreadable or negative counts and durations,
  rows with more cells than the header.
* Warnings: Fin resolution reopened, marked not helpful,
  with no source content recorded, or still open; Fin
  involved and closed with no outcome recorded; unknown
  Fin involved, resolution or feedback values; CSAT rating
  on an open conversation nobody resolved; unassigned open
  work and missing team; stale open conversations (no
  update for at least `--stale-days`, default 7, snoozed
  skipped); Fin-routed or priority conversations aging
  (open at least `--escalation-days`, default 3); missing
  or unknown state; open with a closed date; closed with
  no closed date; missing or invalid customer email;
  missing tags; unknown priority values; reopened at least
  twice; zero messages; first response past
  `--first-response-sla-minutes` (default 240); missing
  first response on a closed or assigned conversation Fin
  did not resolve; resolution time on an open conversation;
  missing, invalid, future or out-of-order dates.
* Thresholds are inclusive: exactly 7 days without an
  update is stale and a routed conversation open exactly
  3 days is aging. A first response exactly at the target
  is fine. Snoozed counts as open for ownership but skips
  stale and aging checks.
* Report: conversations, health score (100 minus (100
  times errors plus 20 times warnings) divided by
  conversations, floored at 0), as-of date and source,
  skipped columns, open, snoozed and closed counts, Fin
  involved with involvement rate, Fin resolved split into
  confirmed and assumed, routed count, resolution rate,
  confirmed-only rate and deflection rate, CSAT rated
  count, average, positive share and low count, reopen
  totals, unassigned, stale and escalated-aging counts,
  first response average and median, resolution average,
  review candidates, by-state, by-Fin-resolution, by-team,
  top-assignee and by-channel breakdowns, top five fix
  codes, findings grouped by code with row, conversation,
  message and fix hint.
* Flags: `--format text|json|csv`, `--json`, `--check`,
  `--strict`, `--fail-on error|warning|never`,
  `--stale-days`, `--escalation-days`,
  `--first-response-sla-minutes`, `--low-csat-threshold`,
  `--as-of`, `--review-out` with `--follow-up-out` as an
  alias (writes human review candidates, sends nothing),
  `--verbose`, `--max-examples`, `--out`. Exit codes
  0 clean at the fail level, 1 findings at or above it,
  2 file or usage error.
* Samples: `samples/clean.csv` (8 conversations, health
  100, exit 0), `samples/warnings-only.csv`
  (8 conversations, 0 errors, 11 warnings, health 73,
  exit 0 by default and 1 with `--strict`),
  `samples/sample.csv` (24 conversations, 8 errors,
  24 warnings, health 47, exit 1, Fin resolution rate
  62.5 percent with confirmed-only 37.5 percent,
  6 review candidates).
* Judgment calls: assumed resolutions count as resolved
  with confirmed and assumed always printed separately
  plus a confirmed-only rate; a low-rated Fin resolution
  and a dropped Fin escalation are errors, while reopened
  and not-helpful resolutions are warnings; a missing
  first response is only flagged where a response was due;
  unknown custom values warn rather than error; a generic
  duration header is read as minutes.
* Zero dependencies, Python 3.9 or newer. 141 tests.
