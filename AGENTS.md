# Local Divination Agent — Project Governance

## Scope

This project is a divination reference tool. It turns birth/time inputs into structured Zi Wei Dou Shu, bazi, Mei Hua, deterministic rule matches, and prompt packages for report generation.

## Hard Rules

- This is a public reference implementation. When contributing, keep generated readings under `data/records/readings/` (gitignored).
- Generated readings are private local artifacts. Keep `data/records/readings/**` ignored by git.
- Do not commit real client names, reports, birth data, or generated PDFs/HTML/Markdown readings unless the operator explicitly requests a sanitized fixture.
- Rules must remain deterministic: facts come from `extract_facts.py`, rule matches from `match_rules.py`, and reports from the generated prompt package.
- After changing rules, run `verify_rules.py`. Use `--update` only for intentional baseline changes and document the reason.
- After changing chart/facts engines, run `verify_golden.py`.
- Do not edit `.env*`, credential files, or secret-bearing configs without explicit operator approval.

## Workflow

1. Inspect current files and git status before changing code.
2. Keep planning artifacts, handoffs, and status notes under `tasks/`.
3. Use focused commits after verification.
4. No `git push` without an explicit push confirmation.

## Runtime

- Python 3.10+.
- Existing local development used Python 3.12 and `iztro-py`.

## Output Organization

Every generated reading should live under:

```text
data/records/readings/<YYYYMMDD_HHMMSS>_<name-or-topic>/
```

Examples:

```text
data/records/readings/20260705_164926_林保罗/
data/records/readings/20260705_180000_测试命主-panorama/
data/records/readings/20260705_180100_财运-2026年财运如何/
```
