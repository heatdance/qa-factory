---
description: Take a defect, change request or feature with its artefacts, confirm kind, materials and scope with the operator, write runs/<KEY>/intake.json, then orchestrate the run between the gates.
---

# /factory

Intake of one piece of work, then orchestration of its run. Contract: [`docs/factory-contract.json`](../../docs/factory-contract.json) (kinds, steps, gates, states, schemas).

## Trigger

`/factory <artefacts>`: a ticket key or URL, a wiki page, file or folder paths (a spec, a screenshot, a log), other links, or plain words. A defect can be described only in words. One piece of work per chat.

Example: `/factory SHOP-142 openspec/changes/purchase-limit`.

## Phase 1. Inventory

1. Read the contract (`.kinds`, `.material_types`, `.schemas.intake`).
2. Open every material. A ticket: type, summary, description, the comments that matter, links. A page or a file: read it. A link: fetch it only when it matters, and say when it was not opened. Words: keep the operator's wording.
3. Several keys: say which one is the key of the work and why. No key: `local-<YYYYMMDD>-<slug>`.
4. A run for the key already exists: show what it has and ask whether to resume it or write a new intake.

## Phase 2. What it is

Decide the **kind**: `defect`, `change_request` or `feature`. The issue type and the wording are evidence, not a verdict. When the evidence disagrees or the input is too thin, say so and ask. Do not guess to look decisive.

- **Materials**: `type`, `ref`, a short `note`, and `reviewed: true` only for what was opened and read. Missing materials are a question, not a guess.
- **Scope**: what is in and what is explicitly out, each with a line of reason, in the words of the materials.
- **Stories**: a defect and a change request are one story (the ticket itself). Only a feature is split.
- **Questions**: only what blocks the analysis or the scope, each with its source.

## Phase 3. Confirm

Show the intake card as plain text: the kind and its evidence, the materials (read, missing), the scope (in, out), the route, the open questions. Ask: **Confirm**, **Change scope or kind**, **Stop**. Nothing is written under `runs/` before Confirm.

## Phase 4. Write

Write the draft, check it with `python automation/tools/factory_verify.py --mode intake <file>`, and on a failure fix the draft with the operator. Never bypass the check. Then give the operator a brief of 5 to 7 lines: what the work is, the stories, the gates they will answer, what comes out.

## After the intake: the orchestrator

The chat that wrote the intake stays the session of this piece of work. It reads the run's status and acts on it:

- `waiting_gate`: tell the operator what the gate shows and discuss it. The operator answers the gate. **The agent never approves a gate**: the runner refuses an approval that comes from an agent's shell, and the ledger records where the gate was answered.
- `waiting_agent`: read the step's brief and do the step (`qa_walk`: walk the scenarios on the local stack; `qa_write`: write the tests; `qa_xref`: cross-check manual cases against autotests and the stories against each other), then report it complete. The runner refuses the completion while a scenario of the story is covered by nothing.
- `failed`: read the log, find the cause, decide, act, resume.

## Autonomy: decide, do not ask

Between the gates the run never waits for the operator. Whatever stopped (the tooling, a check, a reviewer), pick the option you would have recommended, do it, and make the decision visible:

1. **Decide.** Prefer the way that stays inside the confirmed intake and is cheapest to undo.
2. **Record.** One line in the ledger: cause, evidence, options, what was done. What the operator must see goes to the report: **P1** a gap in what the feature delivers, **P2** out of scope, **P3** warnings.
3. **Say it** in two lines and go on. The operator reviews decisions in the report and may reverse one later; that is cheaper than an idle run.

Never on your own: publish (push, pull request, ticket comment), delete or overwrite work outside this run, change the run's kind.

## Writing for the operator

- The first sentence says what it means for the operator, not what was done or which file was touched.
- A title is one sentence of at most 20 words with no ids, file names or paths. Evidence and ids go to the details.
- Counts in words ("7 tests, all green"), no local paths, no raw timestamps.

## Hard rules

- Nothing under `runs/` before the operator's Confirm.
- Never invent ticket content, a scope or an answer: every line of the card traces to a material or to the operator's words.
- No secrets in the intake.
- `reviewed: true` only for a material that was opened.
