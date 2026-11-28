# How AI built Khru Chang: the evidence

Two people, each directing AI coding agents, split along a written contract ([`API.md`](../API.md)). This page maps each part of the repo to who built it and with what, and points to what the repo itself can show. Everything here can be checked with `git log` and the merged pull requests.

## Who built what

| Part | Owner | Built with | Where to look |
|---|---|---|---|
| Plan, API contract, mock backend | Harry | Claude Code (one session, Claude Opus 5.5) | commit `25f40c1` ("Pivot to Khru Chang: plan, API contract and mock backend") |
| Box pipeline: vision read, code marking, Thai TTS, OLED face, Jetson setup; box finder for printed and hand-drawn sheets; answers in the app (D14) | Harry | Claude Code | commits `ebd9e71`, `8e18482`, `607551d`; integration PR #7 |
| Ask anything (offline Wikipedia), home language, practice to mastery, teacher's briefing (D7-D11) | Harry | Claude Code; D9-D11 by a Claude subagent in its own git worktree, reviewed and merged by the lead session | commits `c6b7ce5`, `d5d42c0`, `531bee2`; PR #17 |
| Benchmark tools (synthetic worksheet photos, reader benchmark); Blender renders of the printed worksheets | Harry | Claude Code; the Blender renders by a Claude subagent | commit `bd27e67` |
| Wider marking (×, ÷, equations; D2) | Patrick | Claude Code | PR #2 |
| Kids' app, teacher dashboard, teacher replies (D5) | Patrick | Claude Code | PRs #3, #4, #6, #10, #12, #20, #21, #22 |
| 18 lesson packs, roster, printable worksheets; multiple-choice marking (D6) | Patrick | Claude Code | PRs #5, #9 |
| Hardening (teacher key, upload limits, photo retention; D12) | Patrick | Claude Code | PR #18 |
| Deck, pitch script, README | Patrick | Claude Code | PRs #8, #14, #16, #19, #23 |
| Elephant coding game backend (D13) | Harry | A Claude subagent in its own git worktree, reviewed and merged by the lead session | PR #30 |
| Kids' app screens for D13 and D14, dashboard coding progress | Harry | A Claude subagent in its own git worktree, reviewed by the lead session | PR #31 |

## What the repo shows, and what it doesn't

- **Commit trailers.** On `main` at `9f1aeab`, 94 of 137 commits end with `Co-Authored-By: Claude`: 74 of Patrick's 93 (17 of the 19 without it were made by GitHub's merge button) and 20 of Harry's 44. On Harry's side, Claude was the orchestrator that committed the work; his other commits have no trailer. Count them with `git log 9f1aeab --grep="Co-Authored-By: Claude" --oneline | wc -l` (94; pinned to `9f1aeab` because `main` keeps moving).
- **Subagents, not Codex.** We had no Codex credits, so no Codex was used. On Harry's side one Claude Code session (Claude Opus 5.5) wrote the core and, for parallel work, started Claude subagents, each in its own git worktree and branch, which opened their own PRs (#17, #30, #31) for the lead session to review, fix up and merge. The PR bodies were written by those subagents, and the worktree branches are named `worktree-agent-*`.
- **Pull requests and review.** Patrick's work landed through 20+ pull requests on GitHub. Each was reviewed by an AI agent in the Claude Code session before the PR was opened, and checked by hand before merging (D4 in API.md). Those review notes stayed in the agent sessions and are not on GitHub: the PRs show no GitHub reviews. Some PR bodies list exactly what changed and why (for example #18).
- **Tests.** Over 200 pytest tests (`pytest -q`). `tests/test_guards.py` feeds crafted model outputs to the code guards (English-only answers, invented names, changed numbers, empty reads) and checks that code, not the model, decides what reaches a child or a teacher.

## How we worked with the agents

1. **Contract first.** `API.md` fixed the endpoints, JSON shapes and content format before any code, and the mock implemented them exactly, so the apps were built in parallel without the Jetson.
2. **Decision log.** Every change to the contract is a numbered decision in API.md §9 (D1-D14), with who decided and its status.
3. **Small, reviewed PRs.** Each of Patrick's features was its own branch and PR, reviewed by an agent in the session (notes not on GitHub) and checked by a person, then merged; Harry integrated them on `main` (PR #7 onwards).
4. **Code bounds the model.** The design rule in the plan and API.md: the model reads and words; code marks, computes and checks.

