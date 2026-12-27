# Data protection impact assessment (short)

> **DRAFT, pending review by the owner and by someone with legal knowledge.** It is not legal advice.
> Based on the code on `main` on 2026-12-27. What is processed is listed in the
> [record of processing activities](records-of-processing.md).

## Why it is needed

GymHub processes health data and sends part of it to an AI model. Whether a formal assessment is
legally required at this scale is an open question; it is done anyway.

## Necessity and proportionality

- Workouts and body data are the purpose of the app.
- Google Health is optional, can be disconnected, and Calendar can be left unused after sign-in.
- Open: asking for Calendar access only when used
  ([frontend#92](https://github.com/gymhub-org/gymhub-frontend/issues/92)), writing health metrics to
  Calendar only if chosen ([backend#103](https://github.com/gymhub-org/gymhub-backend/issues/103)),
  legal bases and the retention periods not yet decided (see the
  [record](records-of-processing.md#retention)).
- Decided by the owner: the assistant is for adults only (18+), chat messages are kept 12 months once
  configured, inactive accounts are not deleted automatically for now, and 30 days is the target for
  logs in the hosting. `main` enforces none of these yet.

## Risks and measures

Levels are a first estimate for the reviewer to correct.

| Risk for the person | Level | In place | Planned |
|---|---|---|---|
| Health data used without a clear, informed choice | High | Health connection is a separate, optional step | Consent per purpose and age check ([backend#98](https://github.com/gymhub-org/gymhub-backend/issues/98), [frontend#95](https://github.com/gymhub-org/gymhub-frontend/issues/95), [ai#36](https://github.com/gymhub-org/gymhub-ai/issues/36)) |
| The assistant keeps health details the user did not expect | High | Memories can be listed and deleted | Ask before saving them ([ai#35](https://github.com/gymhub-org/gymhub-ai/issues/35)) |
| A minor uses the assistant | High | None recorded | Limit it to 18+ ([backend#98](https://github.com/gymhub-org/gymhub-backend/issues/98), [frontend#95](https://github.com/gymhub-org/gymhub-frontend/issues/95)) |
| The text shown to users differs from what the app does | High | A privacy policy and terms are published | Update them ([frontend#88](https://github.com/gymhub-org/gymhub-frontend/issues/88)) |
| The person cannot delete or take their data | High | Manual handling, see [procedures](procedures.md) | Self-service deletion and export ([backend#99](https://github.com/gymhub-org/gymhub-backend/issues/99), [#100](https://github.com/gymhub-org/gymhub-backend/issues/100), [#101](https://github.com/gymhub-org/gymhub-backend/issues/101), [#111](https://github.com/gymhub-org/gymhub-backend/issues/111), [frontend#96](https://github.com/gymhub-org/gymhub-frontend/issues/96)) |
| Data kept longer than needed | Medium | Chat history can be cleared | 12 months for chat messages ([backend#104](https://github.com/gymhub-org/gymhub-backend/issues/104)), 30 days for logs; inactive accounts stay |
| Data reaches third parties without need | Medium | Media providers receive exercise names only | Load third-party content only when needed ([frontend#94](https://github.com/gymhub-org/gymhub-frontend/issues/94)) |
| Unauthorized access or leak | High | Google sign-in, per-user access, scanning in CI, backups | Steps 4 and 5 of [the plan](https://github.com/gymhub-org/.github/issues/21) |
| Loss of data | Medium | Daily off-site backups, restore tested on 2026-12-16 | Repeat the restore test periodically |
| Wrong or harmful advice from the assistant | Medium | None recorded | Warn that it can be wrong and is not medical advice ([frontend#88](https://github.com/gymhub-org/gymhub-frontend/issues/88)) |

## Conclusion

Residual risk stays **high** until steps 1 to 3 of the plan are released. Open for the owner: whether to
keep registration open meanwhile, and whether the supervisory authority must be consulted.
