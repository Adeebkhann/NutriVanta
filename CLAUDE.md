# NutriVanta

Read [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) before doing anything, follow its rules, and update it before finishing a
meaningful task.

## Current status (2026-12-19)

- End-to-end Dietitian workflow (profile → assessment → 7-day plan → approve → record → progress) is built and passes the browser E2E; see PROJECT_HANDOFF.md.

- Direction: a personalised nutrition and diet-planning app. Do not restart or rebuild; make the smallest change.
- P0 and P1 (profile, energy estimate, personalised daily plan, diabetes food guidance) are done; no weekly plan yet. Wait
  for the user before P2.
- Blockers: few recipes with per-serving estimates (few Indian); no verified, licensed keto recipes; no price data.
- Do not generate recipes or ask the user for video transcripts.
