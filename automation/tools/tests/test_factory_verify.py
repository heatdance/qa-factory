#!/usr/bin/env python3
"""Tests for factory_verify: the /factory contract, intake.json and session.json shapes."""

from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS_DIR))

import factory_verify as fv  # noqa: E402

C = fv.load(fv.CONTRACT_PATH)
EX = fv.EXAMPLES_DIR


def ex(name: str) -> dict:
    return json.loads((EX / name).read_text(encoding="utf-8"))


class ContractTest(unittest.TestCase):
    def test_contract_is_consistent(self) -> None:
        self.assertEqual(fv.contract_findings(C), [])

    def test_every_step_describes_itself(self) -> None:
        for sid, s in C["steps"].items():
            self.assertTrue(s["what"].strip() and s["inside"] and s["out"].strip(), sid)
        c = copy.deepcopy(C)
        del c["steps"]["tests_first"]["what"]
        c["steps"]["code"]["inside"] = []
        c["steps"]["qa_walk"]["who"] = "script"
        f = fv.contract_findings(c)
        self.assertTrue(any("tests_first: no what" in x for x in f), f)
        self.assertTrue(any("code: inside" in x for x in f), f)
        self.assertTrue(any("qa_walk: who" in x for x in f), f)

    def test_a_step_missing_from_the_order_is_found(self) -> None:
        c = copy.deepcopy(C)
        c["step_order"].remove("qa_run")
        self.assertTrue(any("step_order" in f for f in fv.contract_findings(c)))

    def test_a_human_step_without_a_gate_is_found(self) -> None:
        c = copy.deepcopy(C)
        c["steps"]["acceptance"]["gate"] = None
        self.assertTrue(any("human step has a gate" in f for f in fv.contract_findings(c)))


class IntakeTest(unittest.TestCase):
    def test_examples_pass(self) -> None:
        for p in sorted(EX.glob("intake-*.json")):
            self.assertEqual(fv.intake_findings(C, ex(p.name)), [], p.name)

    def test_defect_with_several_stories_fails(self) -> None:
        d = ex("intake-defect-words.json")
        d["stories_expected"] = "several"
        self.assertTrue(any("defect is one story" in f for f in fv.intake_findings(C, d)))

    def test_route_other_than_the_kinds_needs_a_reason(self) -> None:
        d = ex("intake-feature-shop-142.json")
        d["route"] = "feature"
        self.assertTrue(any("route_reason" in f for f in fv.intake_findings(C, d)))
        d["route_reason"] = "no acceptance contract"
        self.assertEqual(fv.intake_findings(C, d), [])

    def test_done_stories(self) -> None:
        d = ex("intake-feature-shop-142.json")
        d["done_stories"] = ["S1"]
        self.assertEqual(fv.intake_findings(C, d), [])
        for bad in ([], ["s1"], ["S1", "S1"], "S1"):
            d["done_stories"] = bad
            self.assertTrue(any("done_stories" in f for f in fv.intake_findings(C, d)), bad)
        d = ex("intake-defect-words.json")
        d["done_stories"] = ["S1"]
        self.assertTrue(any("done_stories" in f for f in fv.intake_findings(C, d)))

    def test_only_stories(self) -> None:
        d = ex("intake-feature-shop-142.json")
        d["only_stories"] = ["S1"]
        self.assertEqual(fv.intake_findings(C, d), [])
        for bad in ([], ["s1"], ["S1", "S1"], "S1"):
            d["only_stories"] = bad
            self.assertTrue(any("only_stories" in f for f in fv.intake_findings(C, d)), bad)
        d["only_stories"], d["done_stories"] = ["S2"], ["S2"]
        self.assertTrue(any("overlap" in f for f in fv.intake_findings(C, d)))
        d = ex("intake-defect-words.json")
        d["only_stories"] = ["S1"]
        self.assertTrue(any("only_stories" in f for f in fv.intake_findings(C, d)))

    def test_confirmed_without_a_time_fails(self) -> None:
        d = ex("intake-feature-shop-142.json")
        d["confirmed"]["at"] = None
        self.assertTrue(any("'at' is empty" in f for f in fv.intake_findings(C, d)))

    def test_no_scope_in_scope_fails(self) -> None:
        d = ex("intake-change-request.json")
        d["scope"][0]["in_scope"] = False
        self.assertTrue(any("in_scope" in f for f in fv.intake_findings(C, d)))


class SessionTest(unittest.TestCase):
    def test_examples_pass(self) -> None:
        for p in sorted(EX.glob("session-*.json")):
            self.assertEqual(fv.session_findings(C, ex(p.name)), [], p.name)

    def test_waiting_gate_must_match_the_waiting_step(self) -> None:
        d = ex("session-feature-coverage-gate.json")
        d["waiting_for"]["gate"] = "acceptance"
        self.assertTrue(any("not the gate of a waiting step" in f for f in fv.session_findings(C, d)))

    def test_a_script_step_cannot_wait(self) -> None:
        d = ex("session-feature-coverage-gate.json")
        d["steps"]["coverage"]["state"] = "waiting"
        self.assertTrue(any("only a human or an agent step waits" in f for f in fv.session_findings(C, d)))

    def test_an_agent_wait_is_valid_and_checked(self) -> None:
        d = ex("session-feature-agent-wait.json")
        self.assertEqual(fv.session_findings(C, d), [])
        d["waiting_for"]["step"] = "code"
        self.assertTrue(any("waiting_agent needs waiting_for.step" in f for f in fv.session_findings(C, d)))
        d = ex("session-feature-agent-wait.json")
        d["waiting_for"]["brief"] = ""
        self.assertTrue(any("brief" in f for f in fv.session_findings(C, d)))
        d = ex("session-feature-agent-wait.json")
        d["steps"]["qa_walk@S1"]["state"] = "running"
        self.assertTrue(any("does not wait" in f for f in fv.session_findings(C, d)))
    def test_bad_suite_ref_fails(self) -> None:
        d = ex("session-feature-coverage-gate.json")
        d["suite"]["ref"] = "regression[]"
        self.assertTrue(any("suite.ref" in f for f in fv.session_findings(C, d)))

    def test_task_example_of_the_suite_ref_is_valid(self) -> None:
        d = ex("session-feature-coverage-gate.json")
        d["suite"]["ref"] = "regression[dr-1042, SHOP-637, SHOP-113]"
        self.assertEqual(fv.session_findings(C, d), [])


if __name__ == "__main__":
    unittest.main()
