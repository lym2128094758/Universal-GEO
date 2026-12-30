"""Historical arithmetic and mutation tests, using public tables and the standard library."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from scripts import geo007_parent_check as check


def datum(ordinal, value, obs="O1", mapping="S1=T0", key="Q1"):
    return {
        "family": "synthetic",
        "ordinal": str(ordinal),
        "observation": obs,
        "request": key,
        "source_map": mapping,
        "source_target": value,
        "answer_match": value,
    }


class HistoricalParents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = check.slot_join()
        cls.pairs, cls.summary = check.recount(cls.rows)

    def test_published_tables(self):
        self.assertEqual(check.run(), self.summary)
        self.assertEqual(len(self.rows), 21)
        self.assertEqual(len(self.pairs), 44)

    def test_independent_cost_totals(self):
        charges = self.summary["costs_by_parent"]
        self.assertEqual(charges[check.BASE]["tokens_006"], 0)
        self.assertEqual(charges[check.LEAD]["local_attempts_006"], 8)
        self.assertEqual(charges[check.LEAD]["tokens_006"], 3613)
        self.assertEqual(charges[check.LEAD]["seconds_006"], "36.827")
        self.assertEqual(charges[check.SUMMARY]["tokens_006"], 409)
        self.assertEqual(charges[check.SUMMARY]["seconds_006"], "0.313")
        self.assertEqual(self.summary["costs_all"]["distinct_requests"], 18)
        self.assertEqual(self.summary["unselected_previews"]["slots"], 11)
        self.assertEqual(self.summary["selected_previews"]["local_attempts_006"], 0)

    def test_same_parent_not_cherry_picked(self):
        (row,) = [
            x
            for x in self.pairs
            if x["family"] == "R083" and x["metric"] == "citation_located"
        ]
        self.assertEqual((row["left_ordinals"], row["delta"]), ("0|5", "-1/2"))
        self.assertEqual(row["left_mean"], "1/2")
        lead = self.summary["contrasts"][check.LEAD + "_minus_ORIGINAL"]
        for m, w, l, t, avg in [
            ("answer_match", 1, 1, 7, "0"),
            ("citation_located", 2, 1, 6, "1/6"),
            ("source_target", 0, 0, 7, "0"),
            ("strict", 1, 1, 7, "0"),
        ]:
            self.assertEqual(
                [lead[m][k] for k in ("wins", "losses", "ties", "mean_delta")],
                [w, l, t, avg],
            )
        self.assertEqual(lead["source_target"]["mean_bounds"], ["0", "2/9"])
        self.assertEqual(lead["source_target"]["right_mean_bounds"], ["7/9", "1"])

    def test_cross_parent_overlap_is_one_family(self):
        cross = [x for x in self.pairs if check.SUMMARY in (x["left"], x["right"])]
        self.assertEqual(len(cross), 8)
        self.assertEqual({(r["family"], r["delta"]) for r in cross}, {("R019", "0")})

    def test_selector_does_not_take_diagnostic_wins(self):
        accepted = [
            x
            for x in self.rows
            if x["parent"] != check.BASE and x["selected_by"] != "NONE"
        ]
        self.assertEqual(
            [(x["family"], x["ordinal"], x["selected_by"]) for x in accepted],
            [("R125", "2", "A|C")],
        )
        self.assertEqual(
            len({x["request"] for x in self.rows if x["family"] == "R125"}), 1
        )
        self.assertTrue(
            all(
                x["selected_by"] == "NONE"
                for x in self.rows
                if x["parent"] != check.BASE and x["family"] in {"R016", "R118"}
            )
        )

    def test_denominator_and_missing_weight(self):
        a = datum(1, "1")
        b = datum(2, "UNKNOWN", "O2")
        c = datum(3, "0", "O3")
        r = check.contrast([a, b], [c], "source_target")
        self.assertEqual((r["delta"], r["low"], r["high"]), ("UNKNOWN", "1/2", "1"))
        reversed_pair = check.contrast([c], [a, b], "source_target")
        self.assertEqual((reversed_pair["low"], reversed_pair["high"]), ("-1", "-1/2"))
        out = check.summarize([{"family": "X", **r}])
        self.assertEqual(
            (out["observed"], out["ties"], out["mean_delta"]), (0, 0, "UNKNOWN")
        )

    def test_shared_missing_and_remapped_sources(self):
        a, b = datum(1, "UNKNOWN"), datum(2, "UNKNOWN", mapping="S1=C0")
        for field, bounds in [
            ("answer_match", ("0", "0")),
            ("source_target", ("-1", "1")),
        ]:
            r = check.contrast([a], [b], field)
            self.assertEqual((r["low"], r["high"]), bounds)
            self.assertEqual(r["delta"], "UNKNOWN")
        a["observation"] = b["observation"] = "UNKNOWN"
        r = check.contrast([a], [b], "answer_match")
        self.assertEqual((r["low"], r["high"]), ("-1", "1"))

    def test_no_repeated_family_or_unpaired_input(self):
        with self.assertRaises(ValueError):
            check.summarize([self.pairs[0], self.pairs[0]])
        with self.assertRaises(ValueError):
            check.contrast([datum(1, "1")], [], "answer_match")
        with self.assertRaises(ValueError):
            check.contrast([datum(1, "2")], [datum(2, "1")], "answer_match")

    def test_reject_duplicated_slot_body_charge_or_winner(self):
        for field, value in [
            ("body", "B0"),
            ("tokens", "1"),
            ("seconds", "nan"),
            ("selected_by", "A"),
            ("observation", "O16"),
        ]:
            rows = deepcopy(self.rows)
            i = 1 if field == "body" else 0
            rows[i][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                check.verify_slots(rows)
        with self.assertRaises(ValueError):
            check.verify_slots(self.rows + [self.rows[0]])

    def test_reject_public_join_mismatch(self):
        original = check.read
        for filename, field, value in [
            ("transfer_slots.csv", "source_map", "S1=C9"),
            ("history_joined.csv", "method", "FORGED"),
            ("paired.csv", "source_target", "1"),
            ("paired_requests.csv", "request_class", "8"),
            ("history_observations.csv", "config", "other"),
            ("paired.csv", "strict", "1"),
        ]:

            def altered(path, filename=filename, field=field, value=value):
                result = original(path)
                if path.name == filename:
                    row = next(
                        r
                        for r in result
                        if r["family"] == "R016" and r.get("question", "3") == "3"
                    )
                    row[field] = value
                return result

            with (
                self.subTest(filename=filename, field=field),
                patch.object(check, "read", altered),
                self.assertRaises(ValueError),
            ):
                check.slot_join()
