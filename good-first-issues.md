# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a second-file diff mode

Title: Add a diff mode comparing two conversations exports

Description: Add a `--diff OLD.csv` flag that compares two
exports by conversation id and reports conversations added,
conversations removed, and conversations whose state,
assignee, team or Fin outcome changed since the old export.
A weekly queue review then answers "what moved since last
week" without a spreadsheet VLOOKUP session. The normal
audit of the new file still runs.

Difficulty: Medium

Acceptance criteria: diffing the sample against the clean
file lists the added and removed ids; a state or Fin
outcome change on a shared id is reported with old and new
values; JSON gains a `diff` block; running without `--diff`
is byte-identical to today; tests cover added, removed,
changed and unchanged.

## 2. Report Fin quality by tag

Title: Break Fin outcomes down by conversation tag

Description: The summary breaks conversations down by team,
assignee and channel, but not by tag, so the topic where Fin
keeps closing conversations customers then reopen hides
inside the overall resolution rate. When a tags column
exists, report per tag: conversations, Fin involved, Fin
resolved, low CSAT on a Fin resolution, and reopened after
a Fin resolution, in the text and JSON reports. That is the
table that decides which help articles to fix first.
Conversations with several tags count under each tag, and
untagged conversations get their own row.

Difficulty: Easy

Acceptance criteria: a fixture with two tags reports the
exact per-tag counts, including a conversation carrying
both tags; files without the column report exactly as
before; JSON gains a `by_tag` block only when the column
exists; tests cover the two-tag fixture, the untagged row
and the absent column.

## 3. Warn when assumed resolutions dominate

Title: Flag exports where assumed resolutions swamp confirmed ones

Description: The report prints the confirmed-only rate
beside the resolution rate, but nothing calls out the case
where nearly every counted resolution is assumed, meaning
Fin answered and the customer went quiet. Add a file-level
warning, behind an opt-in `--assumed-share-threshold`
percent flag (default off), that fires when assumed
resolutions are at least that share of all Fin resolutions
and at least ten resolutions exist, so small exports stay
quiet. Opt-in because some teams deliberately count assumed
resolutions and do not want the noise.

Difficulty: Easy

Acceptance criteria: a fixture with nine assumed and one
confirmed resolution warns at a threshold of 80 and stays
quiet at 95; exports with fewer than ten resolutions never
warn; running without the flag is byte-identical to today;
README documents the flag and the code; tests cover the
flag on, the flag off and the small-export guard.

## 4. Accept Fin Tasks and workflow outcome columns

Title: Map Fin Tasks and workflow outcome headers onto the Fin fields

Description: Teams running Fin Tasks or Fin over email and
phone export outcome columns under names this tool does not
know yet, so those conversations audit as if Fin never
touched them. Collect the real header spellings from those
exports and add them as aliases for fin_involved,
fin_resolution and fin_source, keeping the claimed-column
rule so a generic source or status column still maps where
it maps today. No new checks: the existing Fin quality
cross-checks should simply start seeing those rows.

Difficulty: Medium

Acceptance criteria: fixtures using the new header
spellings produce the same findings and rates as the same
rows under the current headers; a bare Source column still
maps to channel; the clean, warnings-only and sample files
report exactly as before; README lists the new spellings;
tests cover each new alias and the claimed-column case.
