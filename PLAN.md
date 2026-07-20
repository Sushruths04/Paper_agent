# Master Plan — Winning the ICML 2026 Reproduction Challenge

**Author:** Claude Fable 5 (planner) · **Date:** 2026-07-20 · **Deadline: 2026-08-02** (13 days)
**Design:** `docs/superpowers/specs/2026-07-20-repro-agent-design.md` · **Build:** `docs/superpowers/plans/2026-07-20-paper-factory.md` · **Tests:** `tests/TEST_PLAN.md`

## 1. The game (verified facts, 2026-07-20)

- Challenge: reproduce major claims of ICML 2026 papers; publish **trackio logbooks** as HF Spaces (tags `icml2026-repro`, `paper-<orid>`; name `repro-*`). Runs 2026-07-15 → 2026-08-02.
- Scoring per claim by LLM judge **GLM-5.2**: verified/falsified = 2 pts, toy = 1, inconclusive = 0. One logbook per paper per user. **Human organizers review top logbooks before awarding prizes** — quality is not optional.
- Prizes: $2,000 / $1,000 / $500 / $500 in HF GPU credits (+ separate $500 OpenResearch track we ignore for now).
- Sponsored GPU credits are closed to newcomers → we bring our own compute (Lightning free tier + Modal free credits).

## 2. Why we can win

Observed state (verify daily): only **44 logbooks judged**; leader has **5 verified claims** but publishes ~15 logbooks/day using automation, nearly all **CPU-scale theory/simulation papers**. Verdict stats: 38.6% inconclusive, 25% toy, 22.7% verified. The losers fail on predictable, *selectable* causes (unreleased data, GPU scale, proprietary APIs). Therefore:

1. **Selection is the highest-leverage decision.** We score 4,578 pre-anchored papers and only attempt ones that can't hit a known failure mode (`reference/paper_selection.md`).
2. **The judge is an LLM reading a document.** We run a judge-simulation (P6 audit, Sonnet) against the real rubric before publishing; predicted-0 logbooks never burn a slot (`reference/judge_rubric.md`).
3. **Volume with a quality gate beats depth.** 40 papers × ~2–4 pts realistic > 10 flagship papers, and the human review pass is satisfied because every logbook is honest, validated, and rerunnable.
4. **Falsification pays the same as verification.** The factory writes up clean contradictions as `falsified` (2 pts) instead of grinding to force agreement.

## 3. Strategy decisions (locked)

| Decision | Choice | Why |
|---|---|---|
| Meta | CPU theory/simulation papers first; `gpu-toy` DL papers second | mirrors every observed verified verdict; zero infra blockers |
| Volume | target 40–60 papers, publish ≤15/day | 20/day platform cap, headroom for updates |
| Models | Haiku 4.5 phases, Sonnet audit | audit is where judgment converts to points |
| Honesty | mandatory toy labels, blockers stated, no number without a run | judge downgrades inflation to 0; humans disqualify fabrication |
| Compute | Lightning studio (host+CPU), Modal T4 ≤2h/paper | free tiers cover the whole plan |
| Updates | improve existing logbook when the judge scores it low | dedup rule makes updating the only path to more points on a paper |

## 4. Schedule (13 days)

| Dates | Milestone |
|---|---|
| Jul 20 | Plan package done (this repo). Push to user's GitHub. |
| Jul 21 | Executor implements pipeline Tasks 1–7 (TDD). Lightning studio provisioned; T0 smoke tests pass. |
| Jul 22 | T1–T2 pass on one real paper; T3 E2E paper published after human review. **Go/no-go.** |
| Jul 23 | T4: 3-paper batch; audit calibration vs real verdicts begins. |
| Jul 24–30 | Production: 6–12 papers/day. Daily: refresh queue + verdicts, compare audit predictions, tune selector/prompts. |
| Jul 31 | Stop admitting new papers. Sweep: update every scored-low logbook that a cheap rerun can upgrade. |
| Aug 1 | Final QA of top logbooks (human-review readiness: bundles, rerun instructions). Buffer day. |
| Aug 2 | Deadline. Freeze. |

## 5. Budget

API $18–37 (≈$0.60/paper Haiku + $0.25 audit Sonnet × 40–60 papers, enforced by `--budget-usd 40`); Modal GPU $0 (free credits, ≤2 T4-h/paper, ~⅓ of papers need any); Lightning + HF hosting $0. Total within the $20–50 cap.

## 6. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Real `claims_anchored.json` schema differs from fixtures | T0.6 records real schema; `normalize_entry()` adapts loader only |
| Judge stricter than our audit sim | T4 calibration loop: compare predictions vs real verdicts, tighten P6 |
| Trackio/challenge tooling changes mid-event | scripts re-downloaded fresh in T0; validator is the contract |
| Publish limit / rate issues | self-cap 15/day, retry with backoff, state machine resumes |
| Organizers frown on high-volume agents | our volume = the current leader's playbook; every logbook honest, validated, rerunnable; nothing spammy: predicted-0 papers are never published |
| Lightning studio sleeps / crashes | state in git; any machine resumes; tmux + hourly state pushes |
| Executor model drift (small model) | phase isolation, JSON contracts, schema validation with one retry, orchestrator owns all control flow |

## 7. Rules of honor (non-negotiable, enforced in prompts + audit)

Never fabricate or massage numbers · label every scale reduction `toy` · state every blocker · prefer official author code and cite it · document all compute · no secrets/caches in bundles · one logbook per paper (update, never duplicate) · cite any other participant's logbook if consulted, never copy it.
