# Design, build, and operate procedure

For a person or an AI agent that has to investigate, design, build, verify, or tear down one modernization path in this repository. The path list and the reading map per aspect are in the [design map](../ja/design-map.md) ([English](../en/design-map.md)). This file gives the order of work and the human approval points. It does not copy figures or steps that another file owns; each step points to that file.

## Order of work

| Step | What to do | Entry point | Approval |
|---|---|---|---|
| 1. Choose the path | Find the row in the design map for the application runtime and the access protocol. Read the five aspect tables for that row | [design map](../en/design-map.md) | none |
| 2. Read the primary sources | Open the AWS [Quotas](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/limits.html) and [Performance](https://docs.aws.amazon.com/fsx/latest/ONTAPGuide/performance.html) pages in full, and write the date you read them. Do not take a limit or a figure from a Hub note or a past record | [primary-sources.md](primary-sources.md) | none |
| 3. Search the records | Search the sibling repositories before writing that something is unconfirmed or unmeasured: `make spoke-search` in the Hub, or `python3 ~/.kiro/hooks/scripts/spoke_knowledge.py search <term>` anywhere | the Hub's [locator of confirmed records](https://github.com/Yoshiki0705/FSx-for-ONTAP-Adoption-Playbook/blob/main/docs/ja/reference/verification-evidence-locator.md) | none |
| 4. Estimate | `python3 scripts/estimate.py --target <base\|stage3\|atx>`. The estimate file is the only input the deploy scripts accept | [reproduce.md](../en/reproduce.md) | A human approves the estimate: configuration, duration, cost |
| 5. Build | `scripts/deploy.sh <base\|stage3> --estimate <file> --approved-at <ISO 8601>`. AWS Transform custom runs only through `scripts/aimf/run-atx.sh` | [reproduce.md](../en/reproduce.md) | Every deployment, each time |
| 6. Verify | `scripts/run-probe.sh`, `scripts/measure/`, `scripts/check-invariant.py`. A measurement without a positive control is not a result | [verification-method-lessons.md](../en/verification-method-lessons.md) | none |
| 7. Record | Write the tier, date, region, ONTAP version, and configuration next to each result. Keep identifiers out of tracked files | [AGENTS.md](../../AGENTS.md) | none |
| 8. Tear down | `scripts/teardown.sh` with an approved estimate. Export the artifacts that teardown destroys before you run it | [reproduce.md](../en/reproduce.md) | Every teardown |

## What an agent does and does not do

- The agent may run the read-only gates, the search, and the estimate generator. `agent-card.json` lists them under `auto_allowed`.
- The agent does not create, change, or delete AWS resources, and does not enable a feature that makes data undeletable (SnapLock, snapshot locking, Object Lock, and the others named in AGENTS.md). If `scripts/guard_irreversible_ops.py` blocks a command, stop and ask.
- The agent does not run `atx` directly. The sanctioned entry is `scripts/aimf/run-atx.sh` with an approved estimate.
- A result stays at the tier of the record it comes from. The design map is an index and raises no tier.

## Keeping the map true

`make design-map` fails when a stage, candidate, or branch document, or an `app/candidate-*/README.md`, has no row; when the Japanese and English pages differ in rows or link targets; or when a cell is empty. Before you change a link, run `python3 tools/check_design_map.py --verify-siblings ~/Projects` to compare every sibling link with `origin/main` of the local clones. A sibling repository that renames or deletes a page surfaces in this check, not in `make all`, because `make all` runs offline.
