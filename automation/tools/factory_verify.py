#!/usr/bin/env python3
"""
Verify the /factory contract and its run files (wave 1: shape only, no runner yet).

  python automation/tools/factory_verify.py --mode contract
  python automation/tools/factory_verify.py --mode intake  runs/<KEY>/intake.json
  python automation/tools/factory_verify.py --mode session runs/<KEY>/session.json
  python automation/tools/factory_verify.py --mode examples      # every file of docs/factory-examples/

Exit 0 when everything passes, 1 on any finding. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO_ROOT / "docs" / "factory-contract.json"
EXAMPLES_DIR = REPO_ROOT / "docs" / "factory-examples"
STEP_TYPES = {"human", "agent", "script"}
SCOPES = {"run", "story"}
STORIES = {"one", "several", "unknown"}
ONE_STORY_KINDS = {"defect", "change_request"}  # the ticket itself is the story; only a feature is split by its size


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def contract_findings(c: dict) -> list[str]:
    out: list[str] = []
    steps, gates, kinds = c.get("steps", {}), c.get("gates", {}), c.get("kinds", {})
    order = c.get("step_order", [])
    if sorted(order) != sorted(steps):
        out.append(f"step_order and steps differ: {sorted(set(order) ^ set(steps))}")
    if len(set(order)) != len(order):
        out.append("step_order has a duplicate")
    for sid, s in steps.items():
        if s.get("type") not in STEP_TYPES:
            out.append(f"step {sid}: type {s.get('type')!r} is not one of {sorted(STEP_TYPES)}")
        if s.get("scope") not in SCOPES:
            out.append(f"step {sid}: scope {s.get('scope')!r}")
        g = s.get("gate")
        if g is not None and g not in gates:
            out.append(f"step {sid}: unknown gate {g!r}")
        if (s.get("type") == "human") != (g is not None):
            out.append(f"step {sid}: a human step has a gate, and only a human step")
        for k in ("phase", "does", "outputs", "map_node", "wave"):
            if k not in s:
                out.append(f"step {sid}: no {k}")
        if not (isinstance(s.get("what"), str) and s["what"].strip()):
            out.append(f"step {sid}: no what (one line: what the step does)")
        if not (isinstance(s.get("inside"), list) and s["inside"] and all(isinstance(x, str) and x.strip() for x in s["inside"])):
            out.append(f"step {sid}: inside must be a non-empty list of substeps")
        if not (isinstance(s.get("out"), str) and s["out"].strip()):
            out.append(f"step {sid}: no out (what comes out)")
        if s.get("optional") is not None and s["optional"] not in c.get("schemas", {}).get("intake", {}).get("fields", {}):
            out.append(f"step {sid}: optional {s['optional']!r} is not an intake field")
        if s.get("who") != {"human": "you", "agent": "agent", "script": "script"}.get(s.get("type")):
            out.append(f"step {sid}: who must be you / agent / script, matching the type")
    for gid, g in gates.items():
        if g.get("after") not in steps and g.get("after") != "push":
            out.append(f"gate {gid}: 'after' {g.get('after')!r} is not a step")
        if not any(s.get("gate") == gid for s in steps.values()):
            out.append(f"gate {gid}: no step uses it")
    for kid, k in kinds.items():
        for f in ("meaning", "stories", "factory_route", "tests_first"):
            if not k.get(f):
                out.append(f"kind {kid}: no {f}")
    if not re.match(c["key"]["pattern"], "SHOP-142") or not re.match(c["key"]["pattern"], "local-20261207-x"):
        out.append("key.pattern does not take SHOP-142 or local-20261207-x")
    ref = c["suites"]["regression"]["ref_pattern"]
    if not re.match(ref, "regression[dr-1042, SHOP-637, SHOP-113]") or re.match(ref, "regression[]"):
        out.append("suites.regression.ref_pattern: the example in the task is not taken, or an empty list is")
    return out


def after_stories(c: dict, sid: str) -> bool:
    """A run-level step of Finalize: it runs after every story (QA cross-reference, the report)."""
    return c["steps"][sid]["scope"] == "run" and c["steps"][sid].get("phase") == "Finalize"


def step_on(c: dict, sid: str, intake: dict) -> bool:
    """An optional step (its `optional` names an intake flag) runs only when the flag is true."""
    flag = c["steps"][sid].get("optional")
    return flag is None or intake.get(flag) is True


def _need(d: dict, fields: list[str], what: str, out: list[str]) -> None:
    for f in fields:
        if f not in d:
            out.append(f"{what}: missing {f}")


def intake_findings(c: dict, d: dict) -> list[str]:
    out: list[str] = []
    _need(d, c["schemas"]["intake"]["required"], "intake", out)
    if out:
        return out
    if d["schema"] != c["schemas"]["intake"]["schema"]:
        out.append(f"schema {d['schema']} is not {c['schemas']['intake']['schema']}")
    if not re.match(c["key"]["pattern"], str(d["key"])):
        out.append(f"key {d['key']!r} does not match the pattern")
    kind = c["kinds"].get(d["kind"])
    if not kind:
        return out + [f"kind {d['kind']!r} is not one of {sorted(c['kinds'])}"]
    if d["route"] != kind["factory_route"] and not d.get("route_reason"):
        out.append(f"route {d['route']!r} is not {kind['factory_route']!r} for {d['kind']} and has no route_reason")
    mats = d["materials"]
    if not mats:
        out.append("materials: at least one")
    for i, m in enumerate(mats):
        if m.get("type") not in c["material_types"]:
            out.append(f"materials[{i}]: type {m.get('type')!r}")
        if not m.get("ref"):
            out.append(f"materials[{i}]: no ref")
    if d["kind"] == "defect" and not any(m.get("type") in ("ticket", "words") for m in mats):
        out.append("a defect needs a ticket or the operator's words among the materials")
    scope = d["scope"]
    if not any(s.get("in_scope") for s in scope):
        out.append("scope: at least one item in_scope")
    for i, s in enumerate(scope):
        if not s.get("area") or not isinstance(s.get("in_scope"), bool):
            out.append(f"scope[{i}]: area and in_scope (bool)")
    if d["stories_expected"] not in STORIES:
        out.append(f"stories_expected {d['stories_expected']!r}")
    if d["kind"] in ONE_STORY_KINDS and d["stories_expected"] != "one":
        out.append(f"a {d['kind']} is one story: the ticket itself")
    done = d.get("done_stories")
    if done is not None:
        if not (isinstance(done, list) and done and all(isinstance(x, str) and re.fullmatch(r"S\d+", x) for x in done)
                and len(set(done)) == len(done)):
            out.append("done_stories: a non-empty list of unique story ids like S1 (stories done outside this run)")
        if d["kind"] in ONE_STORY_KINDS:
            out.append(f"done_stories: a {d['kind']} is one story; nothing can be done before it")
        if d["stories_expected"] == "one":
            out.append("done_stories needs stories_expected 'several' or 'unknown'")
    kids = d.get("children")
    if kids is not None:
        if d["kind"] != "feature" or d["stories_expected"] == "one":
            out.append("children: an epic's child tickets, for a feature with stories_expected 'several' or 'unknown'")
        if not (isinstance(kids, list) and kids and all(isinstance(k, dict) and k.get("key") and k.get("title") for k in kids)):
            out.append("children: a non-empty list of {key, title, capabilities?}")
        elif len({k["key"] for k in kids}) != len(kids):
            out.append("children: each child ticket once")
        elif any(not re.match(c["key"]["pattern"], str(k["key"])) for k in kids):
            out.append("children: a key does not match the key pattern")
        elif any(not isinstance(k.get("capabilities", []), list) for k in kids):
            out.append("children: capabilities is a list of capability paths")
    if "build_ref" in d and not (isinstance(d["build_ref"], str) and d["build_ref"].strip()):
        out.append("build_ref: a branch, tag or commit")
    if "manual_tests" in d and not isinstance(d["manual_tests"], bool):
        out.append("manual_tests: true or false")
    if d.get("build") not in (None, "once", "per_story"):
        out.append("build: 'once' or 'per_story'")
    only = d.get("only_stories")
    if only is not None:
        if not (isinstance(only, list) and only and all(isinstance(x, str) and re.fullmatch(r"S\d+", x) for x in only)
                and len(set(only)) == len(only)):
            out.append("only_stories: a non-empty list of unique story ids like S1 (the stories this run makes)")
        elif d["kind"] in ONE_STORY_KINDS or d["stories_expected"] == "one":
            out.append("only_stories needs a feature with stories_expected 'several' or 'unknown'")
        elif set(only) & set(done if isinstance(done, list) else []):
            out.append("only_stories and done_stories overlap: a story is either made here or done outside")
    for i, q in enumerate(d["questions"]):
        if "text" not in q or "answer" not in q:
            out.append(f"questions[{i}]: text and answer (null when open)")
    conf = d["confirmed"]
    if not isinstance(conf, dict) or not isinstance(conf.get("by_operator"), bool):
        out.append("confirmed: {by_operator: bool, at}")
    elif conf["by_operator"] and not conf.get("at"):
        out.append("confirmed: by_operator is true but 'at' is empty")
    return out


def session_findings(c: dict, d: dict) -> list[str]:
    out: list[str] = []
    _need(d, c["schemas"]["session"]["required"], "session", out)
    if out:
        return out
    if not re.match(c["key"]["pattern"], str(d["key"])):
        out.append(f"key {d['key']!r} does not match the pattern")
    if d["kind"] not in c["kinds"]:
        out.append(f"kind {d['kind']!r}")
    if d["state"] not in c["states"]["run"]:
        out.append(f"state {d['state']!r}")
    steps = c["steps"]
    sids = {s.get("id") for s in d["stories"]}
    for key, s in d["steps"].items():
        sid, _, story = key.partition("@")
        if sid not in steps:
            out.append(f"steps: unknown step {key!r}")
            continue
        if steps[sid]["scope"] == "story" and story not in sids:
            out.append(f"steps.{key}: a story step is named <step>@<story id>, and the story must be in stories")
        if steps[sid]["scope"] == "run" and story:
            out.append(f"steps.{key}: a run step has no @story")
        if s.get("state") not in c["states"]["step"]:
            out.append(f"steps.{key}: state {s.get('state')!r}")
        if s.get("state") == "waiting" and steps[sid]["type"] not in ("human", "agent"):
            out.append(f"steps.{key}: only a human or an agent step waits")
    waiting = [k.partition("@")[0] for k, s in d["steps"].items() if s.get("state") == "waiting"]
    wf = d.get("waiting_for")
    if d["state"] == "waiting_gate":
        if not wf or wf.get("gate") not in c["gates"]:
            out.append("state waiting_gate needs waiting_for.gate (a gate of the contract)")
        elif not waiting:
            out.append("state waiting_gate but no step waits")
        elif not any(steps[sid]["gate"] == wf["gate"] for sid in waiting):
            out.append(f"waiting_for.gate {wf['gate']!r} is not the gate of a waiting step")
    elif d["state"] == "waiting_agent":
        if not wf or steps.get(wf.get("step"), {}).get("type") != "agent":
            out.append("state waiting_agent needs waiting_for.step (an agent step of the contract)")
        elif wf["step"] not in waiting:
            out.append("state waiting_agent but that agent step does not wait")
        elif not wf.get("brief"):
            out.append("waiting_for.brief (the path of the brief) is missing")
    elif wf:
        out.append("waiting_for is set while the state is not waiting_gate or waiting_agent")
    if d["state"] == "running" and not d.get("pid"):
        out.append("state running needs the runner's pid")
    stories = d["stories"]
    if d["kind"] in ONE_STORY_KINDS and len(stories) > 1:
        out.append(f"a {d['kind']} has at most one story (none before the coverage step)")
    for i, s in enumerate(stories):
        if not s.get("id"):
            out.append(f"stories[{i}]: no id")
    if wf and wf.get("story") is not None and wf["story"] not in sids:
        out.append(f"waiting_for.story {wf['story']!r} is not in stories")
    su = d["suite"]
    if su.get("ref") is not None and not re.match(c["suites"]["regression"]["ref_pattern"], su["ref"]):
        out.append(f"suite.ref {su['ref']!r} is not regression[KEY, ...]")
    if su.get("state") is not None and su["state"] not in c["suites"]["regression"]["pack_states"]:
        out.append(f"suite.state {su['state']!r}")
    return out


def report(name: str, findings: list[str]) -> int:
    if findings:
        for f in findings:
            print(f"FAIL: {name}: {f}", file=sys.stderr)
        return 1
    print(f"OK: {name}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", required=True, choices=["contract", "intake", "session", "examples"])
    ap.add_argument("file", nargs="?")
    a = ap.parse_args()
    c = load(CONTRACT_PATH)
    if a.mode == "contract":
        return report("contract", contract_findings(c))
    if a.mode in ("intake", "session"):
        if not a.file:
            ap.error(f"--mode {a.mode} needs a file")
        fn = intake_findings if a.mode == "intake" else session_findings
        return report(a.file, fn(c, load(Path(a.file))))
    bad = report("contract", contract_findings(c))
    files = sorted(EXAMPLES_DIR.glob("*.json"))
    if not files:
        print(f"FAIL: no examples in {EXAMPLES_DIR}", file=sys.stderr)
        return 1
    for p in files:
        fn = session_findings if p.name.startswith("session-") else intake_findings
        bad |= report(p.name, fn(c, load(p)))
    return bad


if __name__ == "__main__":
    sys.exit(main())
