import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import intercom_fin_doctor as doc

HEADER = ["Conversation ID", "Title", "Created At",
          "Updated At", "Closed At", "State", "Assignee",
          "Team", "Customer Email", "Customer Name", "Tags",
          "Channel", "Priority", "Fin AI Agent Involved",
          "Fin Resolution", "Fin Source", "Fin Feedback",
          "CSAT Rating", "Reopened Count", "Message Count",
          "First Response Time Minutes",
          "Resolution Time Minutes"]
SAMPLES = os.path.join(os.path.dirname(__file__), "..",
                       "samples")
AS_OF = date(2026, 12, 16)


def base_row(**over):
    row = {h: "" for h in HEADER}
    row.update({
        "Conversation ID": "conv_1",
        "Title": "Password reset help",
        "Created At": "2026-12-14",
        "Updated At": "2026-12-15",
        "Closed At": "2026-12-15",
        "State": "closed",
        "Assignee": "Sarah Khan",
        "Team": "Support",
        "Customer Email": "alice@acme.example.com",
        "Customer Name": "Alice Anderson",
        "Tags": "account;password",
        "Channel": "chat",
        "Priority": "false",
        "Fin AI Agent Involved": "false",
        "CSAT Rating": "5",
        "Reopened Count": "0",
        "Message Count": "4",
        "First Response Time Minutes": "20",
        "Resolution Time Minutes": "300",
    })
    row.update(over)
    return row


def fin_row(**over):
    base = {"Fin AI Agent Involved": "true",
            "Fin Resolution": "Confirmed resolution",
            "Fin Source": "Help Center: Reset password",
            "Fin Feedback": "positive"}
    base.update(over)
    return base_row(**base)


def write_csv(rows, header=HEADER):
    fd, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(fd, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for r in rows:
            if isinstance(r, dict):
                writer.writerow([r.get(h, "") for h in header])
            else:
                writer.writerow(r)
    return path


def audit_rows(rows, header=HEADER, **opts):
    path = write_csv(rows, header)
    try:
        loaded, _, col_for, header_for = doc.load_rows(path)
    finally:
        os.unlink(path)
    full = {"as_of": AS_OF,
            "first_response_unit": doc.unit_hint_for(
                header_for.get("first_response_time")),
            "resolution_unit": doc.unit_hint_for(
                header_for.get("resolution_time"))}
    for field in doc.FIELD_HEADERS:
        if field != "conversation_id":
            full["has_" + field + "_column"] = field in col_for
    full.update(opts)
    findings = doc.audit(loaded, full)
    return loaded, findings, full


def codes(findings):
    return [f.code for f in findings]


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = doc.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestParsing(unittest.TestCase):
    def test_bool_true_variants(self):
        for raw in ("true", "Yes", "1", "y"):
            self.assertIs(doc.parse_bool(raw), True)

    def test_bool_false_variants(self):
        for raw in ("false", "No", "0", "n"):
            self.assertIs(doc.parse_bool(raw), False)

    def test_bool_blank_and_unknown(self):
        self.assertIsNone(doc.parse_bool(""))
        self.assertIsNone(doc.parse_bool("maybe"))

    def test_state_open_variants(self):
        self.assertEqual(doc.parse_state("Open"), "open")
        self.assertEqual(doc.parse_state("pending"), "open")

    def test_state_closed_variants(self):
        self.assertEqual(doc.parse_state("closed"), "closed")
        self.assertEqual(doc.parse_state("Resolved"), "closed")

    def test_state_snoozed(self):
        self.assertEqual(doc.parse_state("snoozed"), "snoozed")

    def test_state_unknown(self):
        self.assertIsNone(doc.parse_state("waiting"))
        self.assertIsNone(doc.parse_state(""))

    def test_fin_resolution_confirmed(self):
        self.assertEqual(
            doc.parse_fin_resolution("Confirmed resolution"),
            "confirmed")

    def test_fin_resolution_assumed(self):
        self.assertEqual(
            doc.parse_fin_resolution("assumed_resolution"),
            "assumed")

    def test_fin_resolution_routed(self):
        self.assertEqual(
            doc.parse_fin_resolution("Routed to support"),
            "routed")

    def test_fin_resolution_unresolved(self):
        self.assertEqual(doc.parse_fin_resolution("unresolved"),
                         "unresolved")

    def test_fin_resolution_unknown(self):
        self.assertIsNone(doc.parse_fin_resolution("maybe"))

    def test_feedback_variants(self):
        self.assertEqual(doc.parse_feedback("thumbs up"),
                         "positive")
        self.assertEqual(doc.parse_feedback("not helpful"),
                         "negative")
        self.assertIsNone(doc.parse_feedback("meh"))

    def test_priority_variants(self):
        self.assertIs(doc.parse_priority("urgent"), True)
        self.assertIs(doc.parse_priority("normal"), False)
        self.assertIsNone(doc.parse_priority("whenever"))

    def test_csat_plain(self):
        self.assertEqual(doc.parse_csat("5"), 5.0)

    def test_csat_fraction_form(self):
        self.assertEqual(doc.parse_csat("4/5"), 4.0)

    def test_csat_stars_form(self):
        self.assertEqual(doc.parse_csat("3 stars"), 3.0)

    def test_csat_decimal(self):
        self.assertEqual(doc.parse_csat("4.5"), 4.5)

    def test_csat_unreadable(self):
        self.assertIsNone(doc.parse_csat("great"))
        self.assertIsNone(doc.parse_csat(""))

    def test_count_parsing(self):
        self.assertEqual(doc.parse_count("3"), 3)
        self.assertEqual(doc.parse_count("-1"), -1)
        self.assertIsNone(doc.parse_count("two"))
        self.assertIsNone(doc.parse_count("1.5"))

    def test_duration_plain_minutes(self):
        self.assertEqual(doc.parse_duration_minutes("90"), 90.0)

    def test_duration_seconds_hint(self):
        self.assertEqual(
            doc.parse_duration_minutes("3600", "seconds"), 60.0)

    def test_duration_hours_hint(self):
        self.assertEqual(
            doc.parse_duration_minutes("2", "hours"), 120.0)

    def test_duration_units_string(self):
        self.assertEqual(
            doc.parse_duration_minutes("1h 30m"), 90.0)

    def test_duration_clock_form(self):
        self.assertEqual(
            doc.parse_duration_minutes("02:30:00"), 150.0)

    def test_duration_invalid(self):
        self.assertIsNone(doc.parse_duration_minutes("soon"))
        self.assertIsNone(doc.parse_duration_minutes(""))

    def test_count_rejects_inf_and_underscores(self):
        self.assertIsNone(doc.parse_count("inf"))
        self.assertIsNone(doc.parse_count("1_0"))

    def test_duration_rejects_inf_and_underscores(self):
        self.assertIsNone(doc.parse_duration_minutes("inf"))
        self.assertIsNone(doc.parse_duration_minutes("1_0"))

    def test_overflow_numbers_are_unreadable(self):
        # Values that overflow float must read as unreadable,
        # not crash or leak inf into the summary.
        self.assertIsNone(doc.parse_count("9" * 5000))
        self.assertIsNone(doc.parse_csat("9" * 5000))
        self.assertIsNone(doc.parse_duration_minutes("1e400"))
        self.assertIsNone(
            doc.parse_duration_minutes("9" * 5000 + ":00"))
        self.assertIsNone(
            doc.parse_duration_minutes("9" * 400 + "h"))

    def test_duration_negative_parses(self):
        self.assertEqual(doc.parse_duration_minutes("-5"), -5.0)

    def test_date_iso(self):
        self.assertEqual(doc.parse_date("2026-12-14"),
                         date(2026, 12, 14))

    def test_date_datetime(self):
        self.assertEqual(
            doc.parse_date("2026-12-14T09:30:00Z"),
            date(2026, 12, 14))

    def test_date_us_format(self):
        self.assertEqual(doc.parse_date("12/14/2026"),
                         date(2026, 12, 14))

    def test_date_epoch_seconds(self):
        self.assertEqual(doc.parse_date("1765584000"),
                         date(2025, 12, 13))

    def test_date_invalid(self):
        self.assertIsNone(doc.parse_date("not a date"))
        self.assertIsNone(doc.parse_date(""))

    def test_email_valid_and_invalid(self):
        self.assertIsNone(
            doc.email_problem("alice@acme.example.com"))
        self.assertIsNotNone(doc.email_problem("not-an-email"))
        self.assertIsNotNone(doc.email_problem("a..b@x.com"))

    def test_normalize_header(self):
        self.assertEqual(
            doc.normalize_header("Fin_AI-Agent.Involved"),
            "fin ai agent involved")


class TestIdentityAndState(unittest.TestCase):
    def test_clean_base_row_has_no_findings(self):
        _, findings, _ = audit_rows([base_row()])
        self.assertEqual(findings, [])

    def test_missing_conversation_id(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Conversation ID": ""})])
        self.assertEqual(codes(findings),
                         ["missing_conversation_id"])
        self.assertEqual(findings[0].severity, "error")

    def test_duplicate_conversation_id(self):
        _, findings, _ = audit_rows([base_row(), base_row()])
        self.assertEqual(codes(findings),
                         ["duplicate_conversation_id"])

    def test_bad_row_extra_cells(self):
        path = write_csv([["conv_1"] + ["x"] * len(HEADER)])
        try:
            loaded, _, col_for, _ = doc.load_rows(path)
        finally:
            os.unlink(path)
        findings = doc.audit(loaded, {"as_of": AS_OF})
        self.assertIn("bad_row", codes(findings))

    def test_missing_state(self):
        _, findings, _ = audit_rows([base_row(State="")])
        self.assertIn("missing_state", codes(findings))

    def test_unknown_state(self):
        _, findings, _ = audit_rows([base_row(State="waiting")])
        self.assertIn("unknown_state", codes(findings))

    def test_open_with_closed_date(self):
        _, findings, _ = audit_rows([base_row(State="open")])
        self.assertIn("open_with_closed_date", codes(findings))

    def test_closed_without_closed_date(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Closed At": ""})])
        self.assertIn("closed_without_closed_date",
                      codes(findings))

    def test_snoozed_counts_open_but_never_stale(self):
        rows, findings, opts = audit_rows([base_row(
            State="snoozed", **{"Closed At": "",
                                "Created At": "2026-11-01",
                                "Updated At": "2026-11-02",
                                "Resolution Time Minutes": ""})])
        self.assertNotIn("stale_open", codes(findings))
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["open"], 1)
        self.assertEqual(summary["snoozed"], 1)


class TestFinChecks(unittest.TestCase):
    def test_unknown_fin_involved_value(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Fin AI Agent Involved": "maybe"})])
        self.assertIn("unknown_fin_involved_value",
                      codes(findings))

    def test_unknown_fin_resolution(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"Fin Resolution": "maybe"})])
        self.assertIn("unknown_fin_resolution", codes(findings))

    def test_resolution_without_involvement(self):
        _, findings, _ = audit_rows([base_row(
            **{"Fin Resolution": "Confirmed resolution",
               "Fin Source": "Help Center: SSO"})])
        self.assertIn("fin_resolution_without_involvement",
                      codes(findings))

    def test_flag_contradiction_false_flag(self):
        header = HEADER + ["Fin Resolved"]
        row = fin_row()
        row["Fin Resolved"] = "false"
        _, findings, _ = audit_rows([row], header=header)
        self.assertIn("fin_resolution_flag_contradiction",
                      codes(findings))

    def test_flag_contradiction_true_flag_routed(self):
        header = HEADER + ["Fin Resolved"]
        row = fin_row(**{"Fin Resolution": "Routed to support"})
        row["Fin Resolved"] = "true"
        _, findings, _ = audit_rows([row], header=header)
        self.assertIn("fin_resolution_flag_contradiction",
                      codes(findings))

    def test_fin_involved_no_outcome(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"Fin Resolution": "", "Fin Source": "",
                        "Fin Feedback": ""})])
        self.assertIn("fin_involved_no_outcome", codes(findings))

    def test_outcome_implies_involvement_in_summary(self):
        rows, findings, opts = audit_rows([base_row(
            **{"Fin AI Agent Involved": "",
               "Fin Resolution": "Assumed resolution",
               "Fin Source": "Help Center: Plans"})])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["fin_involved"], 1)
        self.assertEqual(summary["fin_resolved"], 1)

    def test_generic_resolved_counts_as_resolved(self):
        rows, findings, opts = audit_rows(
            [fin_row(**{"Fin Resolution": "Resolved"})])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["fin_resolved"], 1)
        self.assertEqual(summary["fin_confirmed"], 0)

    def test_fin_resolved_low_csat_is_error(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"CSAT Rating": "1"})])
        self.assertIn("fin_resolved_low_csat", codes(findings))
        hit = [f for f in findings
               if f.code == "fin_resolved_low_csat"][0]
        self.assertEqual(hit.severity, "error")

    def test_fin_resolved_csat_3_is_fine_by_default(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"CSAT Rating": "3"})])
        self.assertNotIn("fin_resolved_low_csat",
                         codes(findings))

    def test_low_csat_threshold_option(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"CSAT Rating": "3"})],
            low_csat_threshold=3)
        self.assertIn("fin_resolved_low_csat", codes(findings))

    def test_fin_resolved_reopened(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"Reopened Count": "1"})])
        self.assertIn("fin_resolved_reopened", codes(findings))

    def test_fin_resolved_negative_feedback(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"Fin Feedback": "negative"})])
        self.assertIn("fin_resolved_negative_feedback",
                      codes(findings))

    def test_unknown_fin_feedback(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"Fin Feedback": "meh"})])
        self.assertIn("unknown_fin_feedback", codes(findings))

    def test_fin_resolved_no_source(self):
        _, findings, _ = audit_rows(
            [fin_row(**{"Fin Source": ""})])
        self.assertIn("fin_resolved_no_source", codes(findings))

    def test_no_source_check_skipped_without_column(self):
        header = [h for h in HEADER if h != "Fin Source"]
        _, findings, _ = audit_rows([fin_row()], header=header)
        self.assertNotIn("fin_resolved_no_source",
                         codes(findings))

    def test_fin_resolved_still_open(self):
        _, findings, _ = audit_rows([fin_row(
            State="open", **{"Closed At": "",
                             "Resolution Time Minutes": ""})])
        self.assertIn("fin_resolved_still_open", codes(findings))

    def test_routed_unassigned_is_error(self):
        _, findings, _ = audit_rows([fin_row(
            State="open", Assignee="", Team="",
            **{"Fin Resolution": "Routed to support",
               "Closed At": "", "CSAT Rating": "",
               "First Response Time Minutes": "",
               "Resolution Time Minutes": ""})])
        self.assertIn("fin_routed_unassigned", codes(findings))
        hit = [f for f in findings
               if f.code == "fin_routed_unassigned"][0]
        self.assertEqual(hit.severity, "error")

    def test_routed_assigned_is_fine(self):
        _, findings, _ = audit_rows([fin_row(
            State="open",
            **{"Fin Resolution": "Routed to support",
               "Closed At": "", "CSAT Rating": "",
               "Resolution Time Minutes": ""})])
        self.assertNotIn("fin_routed_unassigned",
                         codes(findings))

    def test_routed_closed_unassigned_is_not_dropped(self):
        _, findings, _ = audit_rows([fin_row(
            Assignee="", Team="",
            **{"Fin Resolution": "Routed to support"})])
        self.assertNotIn("fin_routed_unassigned",
                         codes(findings))


class TestCsatChecks(unittest.TestCase):
    def test_invalid_csat_text(self):
        _, findings, _ = audit_rows(
            [base_row(**{"CSAT Rating": "great"})])
        self.assertIn("invalid_csat", codes(findings))

    def test_invalid_csat_out_of_range(self):
        _, findings, _ = audit_rows(
            [base_row(**{"CSAT Rating": "7"})])
        self.assertIn("invalid_csat", codes(findings))

    def test_invalid_csat_zero(self):
        _, findings, _ = audit_rows(
            [base_row(**{"CSAT Rating": "0"})])
        self.assertIn("invalid_csat", codes(findings))

    def test_csat_without_resolution(self):
        _, findings, _ = audit_rows([base_row(
            State="open", **{"Closed At": "",
                             "Resolution Time Minutes": ""})])
        self.assertIn("csat_without_resolution", codes(findings))

    def test_csat_on_fin_resolved_open_is_not_double_flagged(
            self):
        _, findings, _ = audit_rows([fin_row(
            State="open", **{"Closed At": "",
                             "Resolution Time Minutes": ""})])
        self.assertNotIn("csat_without_resolution",
                         codes(findings))


class TestOwnershipAndAging(unittest.TestCase):
    def open_row(self, **over):
        base = {"State": "open", "Closed At": "",
                "CSAT Rating": "",
                "Resolution Time Minutes": ""}
        base.update(over)
        return base_row(**base)

    def test_unassigned_open(self):
        _, findings, _ = audit_rows(
            [self.open_row(Assignee="")])
        self.assertIn("unassigned_open", codes(findings))

    def test_missing_team(self):
        _, findings, _ = audit_rows([self.open_row(Team="")])
        self.assertIn("missing_team", codes(findings))

    def test_team_only_file_unassigned_by_team(self):
        header = [h for h in HEADER if h != "Assignee"]
        _, findings, _ = audit_rows(
            [self.open_row(Team="")], header=header)
        self.assertIn("unassigned_open", codes(findings))

    def test_stale_open_exactly_at_window(self):
        _, findings, _ = audit_rows([self.open_row(
            **{"Created At": "2026-12-05",
               "Updated At": "2026-12-09"})])
        self.assertIn("stale_open", codes(findings))

    def test_stale_open_inside_window(self):
        _, findings, _ = audit_rows([self.open_row(
            **{"Created At": "2026-12-05",
               "Updated At": "2026-12-10"})])
        self.assertNotIn("stale_open", codes(findings))

    def test_stale_days_option(self):
        _, findings, _ = audit_rows(
            [self.open_row(**{"Updated At": "2026-12-13"})],
            stale_days=3)
        self.assertIn("stale_open", codes(findings))

    def test_escalated_aging_routed_exactly_at_window(self):
        _, findings, _ = audit_rows([fin_row(
            State="open", **{"Fin Resolution":
                             "Routed to support",
                             "Created At": "2026-12-13",
                             "Updated At": "2026-12-16",
                             "Closed At": "", "CSAT Rating": "",
                             "Resolution Time Minutes": ""})])
        self.assertIn("escalated_aging", codes(findings))

    def test_escalated_aging_priority(self):
        _, findings, _ = audit_rows([self.open_row(
            Priority="true", **{"Created At": "2026-12-01",
                                "Updated At": "2026-12-16"})])
        self.assertIn("escalated_aging", codes(findings))

    def test_escalated_aging_inside_window(self):
        _, findings, _ = audit_rows([self.open_row(
            Priority="true", **{"Created At": "2026-12-15",
                                "Updated At": "2026-12-16"})])
        self.assertNotIn("escalated_aging", codes(findings))

    def test_closed_never_stale(self):
        _, findings, _ = audit_rows([base_row(
            **{"Created At": "2026-10-01",
               "Updated At": "2026-10-02",
               "Closed At": "2026-10-02"})])
        self.assertNotIn("stale_open", codes(findings))


class TestDates(unittest.TestCase):
    def test_closed_before_created_is_error(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Closed At": "2026-12-13"})])
        self.assertIn("closed_before_created", codes(findings))

    def test_same_day_close_is_fine(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Closed At": "2026-12-14"})])
        self.assertNotIn("closed_before_created",
                         codes(findings))

    def test_updated_before_created(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Updated At": "2026-12-13"})])
        self.assertIn("updated_before_created", codes(findings))

    def test_first_response_before_created(self):
        header = HEADER + ["First Response At"]
        row = base_row()
        row["First Response At"] = "2026-12-13"
        _, findings, _ = audit_rows([row], header=header)
        self.assertIn("first_response_before_created",
                      codes(findings))

    def test_future_date_against_as_of(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Updated At": "2026-12-20"})])
        self.assertIn("future_date", codes(findings))

    def test_invalid_date(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Created At": "someday"})])
        self.assertIn("invalid_date", codes(findings))

    def test_missing_created_date(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Created At": ""})])
        self.assertIn("missing_created_date", codes(findings))


class TestCustomerAndReporting(unittest.TestCase):
    def test_missing_customer_email(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Customer Email": ""})])
        self.assertIn("missing_customer_email", codes(findings))

    def test_invalid_customer_email(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Customer Email": "not-an-email"})])
        self.assertIn("invalid_customer_email", codes(findings))

    def test_email_checks_skipped_without_column(self):
        header = [h for h in HEADER
                  if h != "Customer Email"]
        _, findings, _ = audit_rows([base_row()], header=header)
        self.assertNotIn("missing_customer_email",
                         codes(findings))

    def test_missing_tags(self):
        _, findings, _ = audit_rows([base_row(Tags="")])
        self.assertIn("missing_tags", codes(findings))

    def test_unknown_priority_value(self):
        _, findings, _ = audit_rows(
            [base_row(Priority="whenever")])
        self.assertIn("unknown_priority_value", codes(findings))


class TestNumbersAndDurations(unittest.TestCase):
    def test_invalid_reopened_word(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Reopened Count": "two"})])
        self.assertIn("invalid_number", codes(findings))

    def test_negative_reopened(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Reopened Count": "-1"})])
        self.assertIn("invalid_number", codes(findings))

    def test_fractional_message_count(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Message Count": "1.5"})])
        self.assertIn("invalid_number", codes(findings))

    def test_reopened_multiple(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Reopened Count": "2"})])
        self.assertIn("reopened_multiple", codes(findings))

    def test_reopened_once_is_fine_for_human(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Reopened Count": "1"})])
        self.assertEqual(findings, [])

    def test_zero_messages(self):
        _, findings, _ = audit_rows(
            [base_row(**{"Message Count": "0"})])
        self.assertIn("zero_messages", codes(findings))

    def test_slow_first_response(self):
        _, findings, _ = audit_rows([base_row(
            **{"First Response Time Minutes": "900"})])
        self.assertIn("slow_first_response", codes(findings))

    def test_first_response_exactly_at_target_is_fine(self):
        _, findings, _ = audit_rows([base_row(
            **{"First Response Time Minutes": "240"})])
        self.assertNotIn("slow_first_response", codes(findings))

    def test_first_response_sla_option(self):
        _, findings, _ = audit_rows(
            [base_row()],
            first_response_sla_minutes=10)
        self.assertIn("slow_first_response", codes(findings))

    def test_missing_first_response_closed(self):
        _, findings, _ = audit_rows([base_row(
            **{"First Response Time Minutes": ""})])
        self.assertIn("missing_first_response", codes(findings))

    def test_missing_first_response_skipped_for_fin(self):
        _, findings, _ = audit_rows([fin_row(
            **{"First Response Time Minutes": ""})])
        self.assertNotIn("missing_first_response",
                         codes(findings))

    def test_invalid_first_response_duration(self):
        _, findings, _ = audit_rows([base_row(
            **{"First Response Time Minutes": "soon"})])
        self.assertIn("invalid_number", codes(findings))

    def test_negative_first_response_duration(self):
        _, findings, _ = audit_rows([base_row(
            **{"First Response Time Minutes": "-5"})])
        self.assertIn("invalid_number", codes(findings))

    def test_resolution_time_on_open(self):
        _, findings, _ = audit_rows([base_row(
            State="open", **{"Closed At": "",
                             "CSAT Rating": ""})])
        self.assertIn("resolution_time_on_open", codes(findings))

    def test_seconds_header_is_converted(self):
        header = ["First Response Time Seconds"
                  if h == "First Response Time Minutes" else h
                  for h in HEADER]
        row = base_row()
        row["First Response Time Seconds"] = "3600"
        _, findings, _ = audit_rows([row], header=header)
        self.assertNotIn("slow_first_response", codes(findings))

    def test_seconds_header_slow(self):
        header = ["First Response Time Seconds"
                  if h == "First Response Time Minutes" else h
                  for h in HEADER]
        row = base_row()
        row["First Response Time Seconds"] = "20000"
        _, findings, _ = audit_rows([row], header=header)
        self.assertIn("slow_first_response", codes(findings))


class TestSummary(unittest.TestCase):
    def test_health_score_formula(self):
        rows, findings, opts = audit_rows([
            fin_row(**{"CSAT Rating": "1"}),
            base_row(**{"Conversation ID": "conv_2",
                        "Tags": ""}),
        ])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["warnings"], 1)
        self.assertEqual(summary["health_score"],
                         100 - (100 + 20) // 2)

    def test_fin_rates(self):
        rows, findings, opts = audit_rows([
            fin_row(),
            fin_row(**{"Conversation ID": "conv_2",
                       "Fin Resolution": "Assumed resolution",
                       "CSAT Rating": ""}),
            fin_row(**{"Conversation ID": "conv_3",
                       "Fin Resolution": "Routed to support"}),
            base_row(**{"Conversation ID": "conv_4"}),
        ])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["fin_involved"], 3)
        self.assertEqual(summary["fin_involvement_rate_percent"],
                         "75.0")
        self.assertEqual(summary["fin_resolution_rate_percent"],
                         "66.7")
        self.assertEqual(
            summary["fin_confirmed_only_rate_percent"], "33.3")
        self.assertEqual(summary["fin_deflection_rate_percent"],
                         "50.0")

    def test_csat_summary(self):
        rows, findings, opts = audit_rows([
            base_row(**{"CSAT Rating": "5"}),
            base_row(**{"Conversation ID": "conv_2",
                        "CSAT Rating": "4"}),
            base_row(**{"Conversation ID": "conv_3",
                        "CSAT Rating": "1"}),
            base_row(**{"Conversation ID": "conv_4",
                        "CSAT Rating": ""}),
        ])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["csat_rated"], 3)
        self.assertEqual(summary["csat_average"], "3.33")
        self.assertEqual(summary["csat_positive_percent"],
                         "66.7")
        self.assertEqual(summary["csat_low"], 1)

    def test_reopen_totals(self):
        rows, findings, opts = audit_rows([
            base_row(**{"Reopened Count": "2"}),
            base_row(**{"Conversation ID": "conv_2",
                        "Reopened Count": "1"}),
        ])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["reopened_conversations"], 2)
        self.assertEqual(summary["total_reopens"], 3)

    def test_first_response_average_and_median(self):
        rows, findings, opts = audit_rows([
            base_row(**{"First Response Time Minutes": "10"}),
            base_row(**{"Conversation ID": "conv_2",
                        "First Response Time Minutes": "20"}),
            base_row(**{"Conversation ID": "conv_3",
                        "First Response Time Minutes": "60"}),
        ])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(
            summary["first_response_average_minutes"], "30.0")
        self.assertEqual(
            summary["first_response_median_minutes"], "20.0")

    def test_skipped_columns_are_named(self):
        rows, findings, opts = audit_rows(
            [["conv_1"]], header=["Conversation ID"])
        summary = doc.summarize(rows, findings, opts)
        self.assertIn("fin_involved", summary["skipped_columns"])
        self.assertIn("csat", summary["skipped_columns"])
        self.assertEqual(findings, [])

    def test_breakdowns(self):
        rows, findings, opts = audit_rows([
            base_row(),
            base_row(**{"Conversation ID": "conv_2",
                        "Team": "Billing", "Channel": "email",
                        "Assignee": "Omar Ali"}),
        ])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["by_team"],
                         {"Support": 1, "Billing": 1})
        self.assertEqual(summary["by_channel"],
                         {"chat": 1, "email": 1})
        self.assertEqual(summary["top_assignees"]["Omar Ali"], 1)

    def test_fin_outcomes_by_tag(self):
        path = write_csv([
            fin_row(**{"Tags": "billing; login; billing",
                       "CSAT Rating": "2", "Reopened Count": "3"}),
            fin_row(**{"Conversation ID": "conv_2", "Tags": "billing",
                       "Fin Resolution": "Routed to support"}),
            base_row(**{"Conversation ID": "conv_3", "Tags": "login",
                        "CSAT Rating": "1", "Reopened Count": "1"}),
            fin_row(**{"Conversation ID": "conv_4", "Tags": " ",
                       "Fin Resolution": "Assumed resolution"}),
        ])
        self.addCleanup(os.unlink, path)
        _, out, _ = run_main([path, "--json"])
        summary = json.loads(out)["summary"]
        self.assertEqual(summary["conversations"], 4)
        self.assertEqual(summary["by_tag"], {
            "billing": {"conversations": 2, "fin_involved": 2,
                        "fin_resolved": 1, "fin_resolved_low_csat": 1,
                        "fin_resolved_reopened": 1},
            "login": {"conversations": 2, "fin_involved": 1,
                      "fin_resolved": 1, "fin_resolved_low_csat": 1,
                      "fin_resolved_reopened": 1},
            "(untagged)": {"conversations": 1, "fin_involved": 1,
                           "fin_resolved": 1, "fin_resolved_low_csat": 0,
                           "fin_resolved_reopened": 0},
        })
        _, text, _ = run_main([path])
        self.assertIn("By tag:", text)
        self.assertIn("billing: 2 conversations, 2 Fin involved, "
                      "1 Fin resolved, 1 low CSAT, 1 reopened", text)
        self.assertIn("(untagged):", text)

    def test_tag_counts_follow_low_csat_threshold(self):
        rows, findings, opts = audit_rows([
            fin_row(**{"Tags": "billing", "CSAT Rating": "3"}),
        ], low_csat_threshold=3)
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(
            summary["by_tag"]["billing"]["fin_resolved_low_csat"], 1)

    def test_no_tag_breakdown_without_column(self):
        path = write_csv([fin_row()], header=[h for h in HEADER
                                               if h != "Tags"])
        self.addCleanup(os.unlink, path)
        _, out, _ = run_main([path, "--json"])
        self.assertNotIn("by_tag", json.loads(out)["summary"])
        _, text, _ = run_main([path])
        self.assertNotIn("By tag:", text)

    def test_review_candidates_dedupe_and_sort(self):
        rows, findings, opts = audit_rows([
            fin_row(**{"Conversation ID": "conv_b",
                       "CSAT Rating": "1",
                       "Reopened Count": "1"}),
            fin_row(**{"Conversation ID": "conv_a",
                       "Fin Feedback": "negative"}),
            base_row(**{"Conversation ID": "conv_c"}),
        ])
        candidates = doc.review_candidates(rows, findings)
        self.assertEqual(
            [c["conversation_id"] for c in candidates],
            ["conv_a", "conv_b"])
        self.assertEqual(len(candidates[1]["codes"]), 2)


class TestAssumedShare(unittest.TestCase):
    def assumed_rows(self, count):
        return [fin_row(**{"Conversation ID": "assumed_%d" % i,
                           "Fin Resolution": "Assumed resolution"})
                for i in range(count)]

    def test_threshold_is_opt_in_and_inclusive(self):
        path = write_csv(self.assumed_rows(9) + [fin_row()])
        self.addCleanup(os.unlink, path)
        args = [path, "--json", "--strict"]
        code, out, _ = run_main(args)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["findings"], [])
        for threshold in ("80", "90"):
            with self.subTest(threshold=threshold):
                code, out, _ = run_main(
                    args + ["--assumed-share-threshold", threshold])
                self.assertEqual(code, 1)
                findings = json.loads(out)["findings"]
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0]["code"], "assumed-share-high")
                self.assertEqual(findings[0]["severity"], "warning")
                self.assertFalse(findings[0]["row"])
        code, out, _ = run_main(args + ["--assumed-share-threshold", "95"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["findings"], [])

    def test_minimum_counts_resolutions_not_conversations(self):
        rows = self.assumed_rows(9) + [base_row()]
        _, findings, _ = audit_rows(rows, assumed_share_threshold=80)
        self.assertNotIn("assumed-share-high", codes(findings))

    def test_resolved_flag_counts_toward_the_minimum(self):
        rows = self.assumed_rows(9) + [fin_row(**{
            "Fin Resolution": "", "Fin Resolved": "true"})]
        _, findings, _ = audit_rows(rows, header=HEADER + ["Fin Resolved"],
                                    assumed_share_threshold=90)
        self.assertIn("assumed-share-high", codes(findings))

    def test_threshold_endpoints(self):
        path = write_csv(self.assumed_rows(10))
        self.addCleanup(os.unlink, path)
        for threshold in ("0", "100"):
            with self.subTest(threshold=threshold):
                code, out, _ = run_main(
                    [path, "--assumed-share-threshold", threshold])
                self.assertEqual(code, 0)
                self.assertIn("assumed-share-high", out)

    def test_invalid_threshold_rejected(self):
        for value in ("-1", "101", "bad"):
            with self.subTest(value=value):
                with self.assertRaises(SystemExit) as exc:
                    run_main([os.path.join(SAMPLES, "clean.csv"),
                              "--assumed-share-threshold", value])
                self.assertEqual(exc.exception.code, 2)


class TestHeaders(unittest.TestCase):
    def test_snake_case_headers(self):
        header = ["conversation_id", "created_at", "state",
                  "assignee", "team", "customer_email", "tags",
                  "fin_involved", "fin_resolution",
                  "fin_source", "csat"]
        row = {"conversation_id": "conv_1",
               "created_at": "2026-12-14", "state": "closed",
               "assignee": "Sarah Khan", "team": "Support",
               "customer_email": "alice@acme.example.com",
               "tags": "account", "fin_involved": "true",
               "fin_resolution": "confirmed resolution",
               "fin_source": "Help Center: Account",
               "csat": "5"}
        rows, findings, opts = audit_rows([row], header=header)
        self.assertEqual(findings, [])
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["fin_resolved"], 1)

    def test_bare_id_and_rating_headers(self):
        header = ["id", "status", "rating", "email"]
        row = {"id": "conv_1", "status": "closed",
               "rating": "4",
               "email": "alice@acme.example.com"}
        rows, findings, opts = audit_rows([row], header=header)
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["csat_rated"], 1)
        self.assertEqual(summary["closed"], 1)

    def test_source_is_channel_not_fin_source(self):
        header = ["Conversation ID", "State", "Source",
                  "Fin Involved", "Fin Resolution"]
        row = {"Conversation ID": "conv_1", "State": "closed",
               "Source": "chat", "Fin Involved": "true",
               "Fin Resolution": "Confirmed resolution"}
        rows, findings, opts = audit_rows([row], header=header)
        summary = doc.summarize(rows, findings, opts)
        self.assertEqual(summary["by_channel"], {"chat": 1})
        self.assertNotIn("fin_resolved_no_source",
                         codes(findings))


class TestCliAndSamples(unittest.TestCase):
    def sample(self, name):
        return os.path.join(SAMPLES, name)

    def test_clean_sample(self):
        code, out, _ = run_main([self.sample("clean.csv")])
        self.assertEqual(code, 0)
        self.assertIn("Conversations: 8", out)
        self.assertIn("Health score: 100/100", out)
        self.assertIn("Errors: 0  Warnings: 0", out)

    def test_warnings_only_sample(self):
        code, out, _ = run_main(
            [self.sample("warnings-only.csv")])
        self.assertEqual(code, 0)
        self.assertIn("Errors: 0  Warnings: 11", out)
        self.assertIn("Health score: 73/100", out)

    def test_warnings_only_strict_fails(self):
        code, _, _ = run_main(
            [self.sample("warnings-only.csv"), "--strict"])
        self.assertEqual(code, 1)

    def test_messy_sample(self):
        code, out, _ = run_main([self.sample("sample.csv")])
        self.assertEqual(code, 1)
        self.assertIn("Conversations: 24", out)
        self.assertIn("Errors: 8  Warnings: 24", out)
        self.assertIn("Health score: 47/100", out)
        self.assertIn("Review candidates: 6", out)

    def test_messy_sample_fin_rates(self):
        code, out, _ = run_main([self.sample("sample.csv")])
        self.assertIn("Fin involved: 8 (33.3 percent", out)
        self.assertIn("Fin resolution rate: 62.5 percent", out)
        self.assertIn("confirmed only: 37.5 percent", out)
        self.assertIn("Fin deflection rate: 20.8 percent", out)

    def test_json_output(self):
        code, out, _ = run_main(
            [self.sample("sample.csv"), "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(payload["tool"], "intercom-fin-doctor")
        self.assertEqual(payload["summary"]["conversations"], 24)
        self.assertEqual(len(payload["findings"]), 32)

    def test_csv_output(self):
        code, out, _ = run_main(
            [self.sample("sample.csv"), "--format", "csv"])
        self.assertEqual(code, 1)
        lines = out.strip().splitlines()
        self.assertEqual(
            lines[0],
            "severity,code,row,conversation,message,fix")
        self.assertEqual(len(lines), 33)

    def test_check_flag(self):
        code, _, _ = run_main(
            [self.sample("warnings-only.csv"), "--check"])
        self.assertEqual(code, 0)
        code, _, _ = run_main(
            [self.sample("sample.csv"), "--check"])
        self.assertEqual(code, 1)

    def test_fail_on_never(self):
        code, _, _ = run_main(
            [self.sample("sample.csv"), "--fail-on", "never"])
        self.assertEqual(code, 0)

    def test_fail_on_warning(self):
        code, _, _ = run_main(
            [self.sample("warnings-only.csv"),
             "--fail-on", "warning"])
        self.assertEqual(code, 1)

    def test_missing_file_exit_2(self):
        code, _, err = run_main(["/nonexistent/nope.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_no_id_column_exit_2(self):
        path = write_csv([{"Email": "a@b.example.com"}],
                         header=["Email"])
        try:
            code, _, err = run_main([path])
        finally:
            os.unlink(path)
        self.assertEqual(code, 2)
        self.assertIn("conversation_id", err)

    def test_empty_file_exit_2(self):
        fd, path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        try:
            code, _, err = run_main([path])
        finally:
            os.unlink(path)
        self.assertEqual(code, 2)
        self.assertIn("empty", err)

    def test_header_only_file_is_clean(self):
        path = write_csv([], header=["Conversation ID"])
        try:
            code, out, _ = run_main([path])
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        self.assertIn("Conversations: 0", out)

    def test_review_out_file(self):
        fd, path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        try:
            code, _, _ = run_main(
                [self.sample("sample.csv"),
                 "--review-out", path])
            with open(path, encoding="utf-8") as fh:
                content = fh.read()
        finally:
            os.unlink(path)
        self.assertEqual(code, 1)
        lines = content.strip().splitlines()
        self.assertEqual(lines[0],
                         "conversation_id,row,reasons")
        self.assertEqual(len(lines), 7)
        self.assertIn("conv_3002", content)

    def test_out_file(self):
        fd, path = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        try:
            code, out, _ = run_main(
                [self.sample("clean.csv"), "--out", path])
            with open(path, encoding="utf-8") as fh:
                content = fh.read()
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertIn("Health score: 100/100", content)

    def test_as_of_override_changes_aging(self):
        code, out, _ = run_main(
            [self.sample("clean.csv"),
             "--as-of", "2027-01-16"])
        self.assertIn("As of: 2027-01-16 (--as-of flag)", out)
        self.assertIn("stale_open", out)

    def test_max_examples_and_verbose(self):
        rows = [base_row(**{"Conversation ID": "conv_%d" % i,
                            "Tags": ""}) for i in range(5)]
        path = write_csv(rows)
        try:
            _, out, _ = run_main([path])
            _, verbose, _ = run_main([path, "--verbose"])
        finally:
            os.unlink(path)
        self.assertIn("and 2 more", out)
        self.assertNotIn("and 2 more", verbose)

    def test_invalid_stale_days_rejected(self):
        with self.assertRaises(SystemExit):
            with redirect_stderr(io.StringIO()):
                doc.main([self.sample("clean.csv"),
                          "--stale-days", "0"])

    def test_invalid_low_csat_threshold_rejected(self):
        with self.assertRaises(SystemExit):
            with redirect_stderr(io.StringIO()):
                doc.main([self.sample("clean.csv"),
                          "--low-csat-threshold", "9"])

    def test_version_flag(self):
        out = io.StringIO()
        with self.assertRaises(SystemExit):
            with redirect_stdout(out):
                doc.main(["--version"])
        self.assertIn("intercom-fin-doctor 1.0.0",
                      out.getvalue())


if __name__ == "__main__":
    unittest.main()
