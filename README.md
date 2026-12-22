# QA factory

A demonstration of one idea: **a foreman for delivery**. It is an illustration of the approach, not a product to install.

## The idea

A change goes through about ten steps: intake, scenarios, review, tests, code, sign-off, a walk through the build, autotests, manual cases, a final cross-check.

| Level | Who does the steps |
|---|---|
| By hand | A person does every step. |
| With a code factory | Agents do one step, the code. The other nine stay manual. |
| With the QA factory | A runner drives all the steps. Agents and scripts do the routine ones. A person answers three gates. |

A code factory automates one step. The QA factory works one level above: it runs the whole process and calls a code factory as one of its steps.

## What a foreman adds

- **"Done" is fixed before the code.** Scenarios and tests are written and reviewed first; the code step has to turn a frozen red test green.
- **Nobody checks their own work.** The model that writes a test does not try to break it; the step that wrote the code does not accept it.
- **Gates sit outside the model.** A gate is answered by a person. The runner refuses an approval that comes from an agent's shell.
- **The run has a state.** Every step, wait and decision is in a session file and a ledger, so a run survives a closed chat or a usage limit and resumes where it stood.

## The cycle

| Step | Who | Comes out |
|---|---|---|
| intake | **person** (gate) | kind, materials and scope, confirmed |
| coverage | script | scenarios, test ids, stories |
| coverage_review | **person** (gate) | approved coverage |
| tests_first | script, through the code factory | a frozen red test |
| code | script, through the code factory | a branch, nothing published |
| acceptance | **person** (gate) | the story accepted |
| qa_walk | agent | the scenarios walked on a local stack |
| qa_write | agent | autotests |
| qa_run | script | the run's results with evidence |
| manual_cases | agent (optional) | manual cases in the team's format |
| qa_xref | agent | manual cases and autotests cross-checked |
| report | script | coverage, tests, open questions P1 to P3 |

Publishing (push, pull request, ticket comment) is always the person's own act.

## What is here

| Path | What |
|---|---|
| [docs/factory-contract.json](docs/factory-contract.json) | The contract: kinds of work, steps, gates, states, schemas of the run files |
| [.cursor/commands/factory.md](.cursor/commands/factory.md) | The command: intake with the operator, then orchestration between the gates |
| [automation/tools/factory_verify.py](automation/tools/factory_verify.py) | The verifier: checks the contract and the run files against it. Standard library only |
| [docs/factory-examples/](docs/factory-examples/) | Synthetic intake and session files |

```text
python automation/tools/factory_verify.py --mode contract
python automation/tools/factory_verify.py --mode examples
python -m pytest automation/tools/tests
```

Not here: the runner, the ledger, the Run view and the code factory itself. They are tied to one environment and would not run elsewhere.

## Related

- [qa-assistant](https://github.com/heatdance/qa-assistant): explores a system and keeps a map of it.
- [qa-engineer](https://github.com/heatdance/qa-engineer): writes one autotest per session from that map. The factory's `qa_walk` and `qa_write` steps follow its phases.
- [Case study](https://heatdance.github.io/factory.html)
