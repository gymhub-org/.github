# Specs and plans

Cross-cutting specs. They were written in the monorepo, so file paths inside them use the old layout:

| Old path | Now |
|---|---|
| `backend/…` | repository `gymhub-backend`, same path without the `backend/` prefix |
| `frontend-react/…` | repository `gymhub-frontend`, same path without the prefix |
| `ai-server/…`, `gymhub-mcp/…` | repository `gymhub-ai`, unchanged |
| `docs/UI/…`, `docs/new-implementations/refactor-analytics-4-states.md` | repository `gymhub-frontend` |

- [`migration-google-health-api.md`](migration-google-health-api.md) — Fitbit → Google Health API migration (active).
- [`feature-ai-chatbot.md`](feature-ai-chatbot.md) — AI chatbot design (historical).
- [`fix-security-hardening.md`](fix-security-hardening.md) — security hardening plan (historical).
- [`exercise-catalog.md`](exercise-catalog.md) — global exercise catalog, aliases, open library import and set-value validation (proposal).
- [`chat-generative-ui.md`](chat-generative-ui.md) — GymChat generative UI: cards, charts and an add-it-with-a-button weekly plan (proposal).
- [`calendar-refactor.md`](calendar-refactor.md) — Calendar audit and 14-PR plan: must-fix bugs first, then refactor and redesign (proposal, awaiting the owner's go; proposed v1.4.0).
