# Record of processing activities

> **DRAFT, pending review by the owner and by someone with legal knowledge.** It is not legal advice.
> Based on the code on `main` on 2026-12-27, which may be ahead of what is deployed.
> Part of [the privacy plan](https://github.com/gymhub-org/.github/issues/21).

**Controller:** the project owner. Legal identity and published contact: open decision.
**Data subjects:** people who sign in to GymHub with a Google account. The owner decided that the
assistant is for adults only (18+); `main` does not check age yet
([backend#98](https://github.com/gymhub-org/gymhub-backend/issues/98)).
**Legal bases:** open decision for every activity. Health data also needs a condition for special
categories of data; the app does not record consent per purpose yet
([backend#98](https://github.com/gymhub-org/gymhub-backend/issues/98)).

## Activities

| # | Activity | Data | Purpose | Recipients |
|---|---|---|---|---|
| 1 | Account and sign-in | E-mail, name, picture, language, height, Google account id and access tokens | Identify the user and reach the services they connect | Google |
| 2 | Workout log and Calendar sync | Workouts, exercises, sets, chosen calendar, calendar event ids; events read from and written to the calendar, which can include health metrics | Keep the training log and mirror it in Google Calendar | Google |
| 3 | Body and health data (special category) | Weight, body fat, height, steps, floors, distance, calories, heart rate, activity minutes, sleep, GPS routes | Show health and training analysis | Google (source: Google Health) |
| 4 | Assistant | Chat messages and cards, saved memories, message counts; name, recent workouts and the data the assistant looks up to answer, including health data | Answer questions and act on the user's data; limit usage | Google (Gemini API) |
| 5 | Exercise media and requests | Exercise names; requests for new exercises with their author | Show videos and pictures; grow the catalog | YouTube, Pexels (names only); administrator |
| 6 | Feedback | Message, rating, author | Improve the app | Administrator |
| 7 | Operation and backups | Server logs; full database copies | Run, debug and recover the service | Hosting and backup providers |

The browser also contacts OpenStreetMap (route maps), which receives the IP address.
It keeps the selected calendar and a tutorial flag in local storage.

## Processors and transfers

| Provider | Role |
|---|---|
| Oracle Cloud | Virtual server that runs the app and the database |
| Cloudflare | Traffic in front of the server |
| Backblaze B2 | Off-site database backups |
| Google | Sign-in, Calendar, Health, Gemini |

Open: data-processing terms accepted with each provider, the region where each one keeps the data, the
safeguard for transfers outside the EEA, and whether the Gemini plan in use lets Google use the content.

## Retention

| Data | Today on `main` | Period |
|---|---|---|
| Account, workouts, health data | Kept until deleted by hand; disconnecting Google Health keeps the synced data | Inactive accounts: decided not to delete them automatically for now. Otherwise open |
| Chat history | Kept until the user clears it | Decided: 12 months, applied once the period is configured ([backend#104](https://github.com/gymhub-org/gymhub-backend/issues/104)) |
| Assistant memories, weight entries | Kept until the user deletes each one | Open decision |
| Backups | Daily, rotated (reported: latest 14, to be confirmed on the server) | Open decision |
| Server and provider logs | Not defined | Decided: 30 days, as a target for the hosting; not verified |

The published privacy policy states a deletion period that no automated process implements yet
([frontend#88](https://github.com/gymhub-org/gymhub-frontend/issues/88)).

## Security measures

Sign-in through Google, per-user access to records, administrator-only functions, HTTPS, dependency and
image scanning in CI and daily off-site backups. Planned hardening: steps 4 and 5 of
[the plan](https://github.com/gymhub-org/.github/issues/21).
