# intercom-fin-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/intercom-fin-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/intercom-fin-doctor/issues)

A zero-dependency Python CLI that audits an Intercom
conversations CSV export offline, with a focus on what the
Fin AI agent actually did. Intercom's Fin reports show
involvement and resolution rates. They do not cross-check
those numbers against CSAT, reopens, answer feedback,
assignees and dates in one pass, so a resolution the customer
rated 1, reopened twice, or marked not helpful still counts
as a win, and a conversation Fin routed to support that
nobody picked up looks like a normal open ticket.

This tool reads the export file and reports those
contradictions, plus stale and unassigned open work, CSAT
ratings on conversations nobody resolved, duplicate
conversation ids, and dates that cannot all be true. It runs
on your own machine, in CI, or inside an agency script, with
no account, no API key and no network. No customer data
leaves the machine, which matters when the file is your whole
support queue.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install intercom-fin-doctor
```

Or run it straight from the source checkout:

```bash
python3 intercom_fin_doctor.py samples/sample.csv
```

## Input

One conversation per row. The only required column is
`conversation_id`. Optional columns the checks use when
present: `title`, `created_at`, `updated_at`, `closed_at`,
`first_response_at`, `state`, `assignee`, `team`,
`customer_email`, `customer_name`, `tags`, `channel`,
`priority`, `fin_involved`, `fin_resolution`, `fin_resolved`,
`fin_source`, `fin_feedback`, `csat`, `reopened_count`,
`message_count`, `first_response_time`, `resolution_time`.

Header matching is case-insensitive and accepts the Intercom
export labels too, for example `Conversation ID`,
`Created At`, `State`, `Assignee`, `Team`, `Customer Email`,
`Fin AI Agent Involved`, `Fin Resolution`, `CSAT Rating` and
`Reopened Count`. A column is claimed by the first field
whose spelling matches it, so a bare `Source` column is the
channel, never the Fin answer source, and a bare `Rating`
column is CSAT. An optional column that is absent entirely
switches its checks off instead of flagging every row, and
the report names the skipped columns so a thin export never
looks like a clean one.

Fin resolution values are read as confirmed resolution,
assumed resolution, routed to support, unresolved,
unanswered or negative feedback, with common variants
accepted. A recorded Fin outcome means Fin was involved even
when the involved flag is blank. Duration columns are read
in the unit the header names: a plain number under
`First Response Time Minutes` is minutes, under
`First Response Time Seconds` is seconds, and duration
strings like `1h 30m` or `02:30:00` carry their own units. A
generic `First Response Time` header is read as minutes, so
rename it if your export holds seconds.

Aging is judged as of the newest date in the file by default,
so the same export always audits the same way.
`--as-of YYYY-MM-DD` overrides it, and the report always
prints which date and source it used. Dates are judged at
day granularity, so a conversation closed earlier the same
day it was created is not flagged.

## Usage

```bash
# Audit a conversations export (exit 1 if any error is found)
python3 intercom_fin_doctor.py conversations-export.csv

# CI gate: fail on warnings too
python3 intercom_fin_doctor.py export.csv --strict

# A 14 day stale window and a 60 minute first response target
python3 intercom_fin_doctor.py export.csv --stale-days 14 --first-response-sla-minutes 60

# Write the human review list (sends nothing)
python3 intercom_fin_doctor.py export.csv --review-out review.csv

# Machine-readable findings for a fixing spreadsheet
python3 intercom_fin_doctor.py export.csv --format csv --out findings.csv
python3 intercom_fin_doctor.py export.csv --json
```

| Flag | Default | Meaning |
| --- | --- | --- |
| `csv_file` | required | Intercom conversations CSV path |
| `--format text\|json\|csv` | `text` | Report format; csv is one finding per row |
| `--json` | off | Shortcut for `--format json` |
| `--check` | off | CI gate: exit 1 when any error is found |
| `--strict` | off | Exit 1 on warnings as well as errors |
| `--fail-on error\|warning\|never` | `error` | Fail level; `--strict` and `--check` override it |
| `--stale-days DAYS` | `7` | Days with no update before an open conversation is stale; exactly this many counts |
| `--escalation-days DAYS` | `3` | Days open before a Fin-routed or priority conversation counts as aging; exactly this many counts |
| `--first-response-sla-minutes MINUTES` | `240` | First response target; slower than this warns, exactly this is fine |
| `--low-csat-threshold RATING` | `2` | Ratings at or below this count as low CSAT, 1 to 5 |
| `--assumed-share-threshold PERCENT` | off | Warn when at least this share of Fin resolutions are assumed (whole percent from 0 to 100, minimum 10 resolutions) |
| `--as-of YYYY-MM-DD` | newest date in file | Judge aging as of this date |
| `--review-out FILE` | none | Write human review candidates (conversation id, row, reasons) to this CSV; nothing is sent anywhere. `--follow-up-out` is accepted as an alias |
| `--verbose` | off | Show every finding, not just examples |
| `--max-examples N` | `3` | Example findings per check code in text mode |
| `--out FILE` | stdout | Write the report to a file |

Exit codes: 0 clean at the fail level, 1 findings at or
above the fail level, 2 file or usage error (missing file,
or no conversation id column, so the file is not an
Intercom conversations export).

## Example

Real output from the bundled messy sample
(`samples/sample.csv`, 24 conversations), summary and
breakdowns:

```text
intercom-fin-doctor 1.0.0
Conversations: 24
Health score: 47/100
Errors: 8  Warnings: 24
As of: 2026-12-16 (newest date in file)  Stale window: 7 days  Escalation window: 3 days  First response target: 240 minutes

Open: 6 (snoozed: 0)  Closed: 16
Fin involved: 8 (33.3 percent of conversations)
Fin resolved: 5 (confirmed 3, assumed 2)  Routed to support: 1
Fin resolution rate: 62.5 percent of Fin conversations (confirmed only: 37.5 percent)
Fin deflection rate: 20.8 percent of all conversations
CSAT: 15 rated, average 3.87, 80.0 percent positive (4 to 5), 2 low (at or below 2)
Reopened: 1 conversation(s), 2 total reopens  Unassigned open: 1  Stale open: 1  Escalated aging: 2
First response minutes: average 54.8, median 13.5
Resolution minutes: average 494.7

Review candidates: 6
Assumed resolutions count as resolved in the rates above; the confirmed-only rate is printed beside them so the softer half is never hidden.

By state:
  closed: 16
  open: 6
  (blank or unknown): 2

By Fin resolution:
  confirmed: 3
  assumed: 2
  (none recorded): 2
  routed: 1

By team:
  Support: 22
  (blank): 1
  Billing: 1

Top assignees:
  Sarah Khan: 12
  Omar Ali: 11
  (blank): 1

By channel:
  chat: 16
  email: 8

By tag:
  account: 7 conversations, 2 Fin involved, 1 Fin resolved, 0 low CSAT, 0 reopened
  billing: 4 conversations, 1 Fin involved, 1 Fin resolved, 1 low CSAT, 0 reopened
  export: 3 conversations, 1 Fin involved, 1 Fin resolved, 0 low CSAT, 1 reopened
  plans: 3 conversations, 2 Fin involved, 1 Fin resolved, 0 low CSAT, 0 reopened
  bug: 2 conversations, 0 Fin involved, 0 Fin resolved, 0 low CSAT, 0 reopened
  sso: 2 conversations, 1 Fin involved, 1 Fin resolved, 0 low CSAT, 0 reopened
  password: 1 conversation, 1 Fin involved, 1 Fin resolved, 0 low CSAT, 0 reopened
  refund: 1 conversation, 1 Fin involved, 0 Fin resolved, 0 low CSAT, 0 reopened
  checkout: 1 conversation, 0 Fin involved, 0 Fin resolved, 0 low CSAT, 0 reopened
  (untagged): 1 conversation, 0 Fin involved, 0 Fin resolved, 0 low CSAT, 0 reopened

Top fixes:
  escalated_aging x2
  fin_resolved_low_csat x1
  fin_resolved_reopened x1
  reopened_multiple x1
  unassigned_open x1
```

Every finding then prints with its row, the conversation id,
what is wrong, and a fix hint. The sample exits 1. Its 8
errors are a Fin resolution the customer rated 1, a Fin
escalation nobody picked up, a duplicate conversation id, a
missing id, a conversation closed before it was created, a
Fin outcome on a conversation Fin never touched, a CSAT
rating of 7, and a reopened count written as the word "two".
Its 6 review candidates are the conversations a person
should read first: the low-rated Fin resolution, the
reopened Fin resolution, the dropped escalation, the stale
open conversation, the aging priority conversation, and the
Fin resolution marked not helpful.

The other bundled samples:

* `samples/clean.csv`: 8 conversations, 0 errors,
  0 warnings, health 100/100, exit 0. It covers confirmed
  and assumed Fin resolutions with sources, a Fin routing
  a human then closed, human-only work, a recent open
  conversation, a snoozed conversation, and a priority
  conversation inside its window.
* `samples/warnings-only.csv`: 8 conversations, 0 errors,
  11 warnings (a stale unassigned open conversation with no
  team, a reopened Fin resolution, a Fin resolution with no
  source, a rating on an open conversation, a slow first
  response with no tags, an invalid customer email, a
  conversation reopened three times, and a missing customer
  email), health 73/100, exit 0 by default and exit 1 with
  `--strict`.

## What it checks

Errors:

* `missing_conversation_id`: a row with no id, which cannot
  be matched back to Intercom or deduplicated.
* `duplicate_conversation_id`: the same conversation counted
  twice, inflating volume and every Fin rate.
* `fin_resolved_low_csat`: Fin counts the conversation as
  resolved but the customer rated it at or below
  `--low-csat-threshold` (default 2). The resolution rate
  and the customer experience disagree on this row.
* `fin_routed_unassigned`: Fin routed the conversation to
  support and it sits open with no assignee and no team. A
  dropped escalation.
* `fin_resolution_without_involvement`: Fin involved is
  false but a Fin outcome is recorded, so one of the two
  fields is wrong and the rates are off either way.
* `fin_resolution_flag_contradiction`: the resolved-by-Fin
  flag and the Fin resolution value disagree.
* `closed_before_created`: a closed date before the created
  date, so time to close on the row is meaningless.
* `invalid_csat`: a rating that is not a number, or outside
  the 1 to 5 range, the sign of a scale mix-up or a shifted
  column.
* `invalid_number`: a reopened count, message count or
  duration that is unreadable or negative.
* `bad_row`: more cells than the header, the sign of an
  unquoted comma shifting the columns.

Warnings:

* `assumed-share-high`: one warning for the whole file when
  the share of assumed resolutions reaches the threshold.
  For example, with 9 assumed and 1 confirmed resolution,
  `--assumed-share-threshold 80` warns, as does 90, but 95
  does not. The check counts all Fin resolutions, including
  plain resolved outcomes and flags. It stays off unless
  requested and never warns below 10 Fin resolutions.
* `fin_resolved_reopened`: Fin counts it resolved but the
  conversation was reopened, so the answer did not hold.
* `fin_resolved_negative_feedback`: Fin counts it resolved
  but the customer marked the answer not helpful.
* `fin_resolved_no_source`: Fin resolved it but no source
  content is recorded, so the answer cannot be audited or
  improved. Only judged when a source column exists.
* `fin_resolved_still_open`: Fin counts it resolved but the
  conversation is still open.
* `fin_involved_no_outcome`: Fin was involved, the
  conversation is closed, and no outcome is recorded, which
  understates the resolution rate and hides routed work.
* `unknown_fin_involved_value`, `unknown_fin_resolution`,
  `unknown_fin_feedback`: Fin field values outside the
  recognised sets, checked rather than silently dropped.
* `csat_without_resolution`: a rating on a conversation
  still open and not resolved by Fin, usually a reopen
  after rating.
* `unassigned_open`, `missing_team`: open work with no
  person or no team to own it.
* `stale_open`: open with no update for at least
  `--stale-days` (default 7, exactly 7 counts). Snoozed
  conversations are deliberately paused and skipped.
* `escalated_aging`: a Fin-routed or priority conversation
  open for at least `--escalation-days` (default 3, exactly
  3 counts).
* `missing_state`, `unknown_state`,
  `open_with_closed_date`, `closed_without_closed_date`:
  state values that stop aging and ownership checks, or
  that disagree with the closed date.
* `missing_customer_email`, `invalid_customer_email`: no
  way to match the conversation to a contact, or replies
  and CSAT surveys going nowhere.
* `missing_tags`: untagged conversations disappear from the
  topic reporting Fin training priorities come from.
* `unknown_priority_value`: a priority value that is not
  true or false, high or normal.
* `reopened_multiple`: reopened at least twice, so the fix
  is not holding.
* `zero_messages`: an empty conversation, a broken import
  or a deleted thread sitting in volume reporting.
* `slow_first_response`: first response past
  `--first-response-sla-minutes` (default 240).
* `missing_first_response`: no first response recorded on a
  closed or assigned conversation that Fin did not resolve.
  Missing response times flatter the average.
* `resolution_time_on_open`: a resolution duration on a
  conversation still open, usually an earlier close counted
  twice.
* `missing_created_date`, `invalid_date`, `future_date`,
  `updated_before_created`,
  `first_response_before_created`: dates that stop aging
  being judged, or that hide it.

The summary also prints open, closed and snoozed counts,
Fin involvement, confirmed, assumed and routed counts, the
resolution rate, the confirmed-only rate and the deflection
rate, CSAT rated count, average, positive share and low
count, reopen totals, unassigned, stale and escalated-aging
counts, first response average and median, resolution
average, review candidates, any skipped columns, and
by-state, by-Fin-resolution, by-team, top-assignee and
by-channel breakdowns.

With a tags column, the text report adds **By tag** and JSON
adds `summary.by_tag`. A row tagged `account;password` counts
once under each tag, so tag totals can exceed the number of
conversations. Blank tags go under `(untagged)`. Low CSAT and
reopened counts here cover Fin resolutions only. A conversation
reopened twice still counts once per tag.

## Rates, defined

* Fin involvement rate: Fin-involved conversations divided
  by all conversations. A recorded Fin outcome counts as
  involvement even when the flag is blank.
* Fin resolution rate: Fin-resolved conversations
  (confirmed, assumed, or a plain resolved outcome or flag)
  divided by Fin-involved conversations.
* Confirmed-only rate: confirmed resolutions divided by
  Fin-involved conversations. Printed beside the resolution
  rate so the assumed half is never hidden.
* Fin deflection rate: Fin-resolved conversations divided
  by all conversations.

## Health score

```text
health = max(0, 100 - (100 * errors + 20 * warnings) // conversations)
```

One error per conversation scores 0. A clean file scores
100. The score is a triage number for comparing exports over
time, not a grade.

## Judgment calls

* An assumed resolution counts as resolved, because that is
  how Fin resolution rate is usually quoted, but confirmed
  and assumed are always printed separately with a
  confirmed-only rate. The softer half of the number is
  never hidden.
* A Fin resolution the customer rated low is an error, not
  a warning. It inflates the resolution rate with a
  conversation the customer says went badly, which is the
  exact failure this tool exists to catch. Reopened and
  not-helpful resolutions are warnings, because a reopen can
  be a follow-up question and a thumbs-down can be about
  the policy, not the answer.
* A dropped Fin escalation is an error. Fin decided a human
  was needed, so an open routed conversation with no
  assignee and no team is a customer waiting on nobody.
* Snoozed counts as open for ownership but is skipped by
  stale and aging checks. A snooze is a deliberate pause,
  not neglect.
* Thresholds are inclusive: exactly 7 days without an
  update is stale, and a routed conversation open exactly
  3 days is aging. A first response exactly at the target
  is fine. All three are configurable.
* A missing first response is only flagged on closed or
  assigned conversations Fin did not resolve. A brand-new
  unassigned conversation has not had its chance yet, and a
  Fin resolution may never record a human first response.
* Unknown Fin, state, feedback and priority values warn
  rather than error. Intercom workspaces customise fields,
  so the tool asks you to confirm the value is deliberate
  instead of assuming a typo, but it never silently drops
  the row from the rates.
* A generic duration header is read as minutes. The header
  decides the unit when it names one, and duration strings
  carry their own units, but a bare number needs a stated
  assumption. Rename the header to include seconds or hours
  if your export holds those.
* The as-of date defaults to the newest date in the file
  rather than today, so re-running last month's export next
  month gives the same answer. The report prints the date
  and where it came from, and `--as-of` overrides.
* Optional columns that are absent entirely switch their
  checks off, and the report names them. No source column
  means no missing-source findings, and likewise for CSAT,
  tags, team, dates and the rest. A thin export should
  never look like a clean one.
* `--review-out` writes a reading list and sends nothing.
  It holds the Fin outcomes a person should read and the
  open work nobody is moving, one row per conversation.

## Development

```bash
python3 -m unittest discover -s tests
```

146 tests, zero dependencies. Samples live in `samples/`
and are covered by the test suite, so the numbers in this
README cannot drift silently.

## License

MIT. Copyright (c) 2026 Amir Hussain.
