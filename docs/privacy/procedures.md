# Procedures: user requests and security incidents

> **DRAFT, pending review by the owner and by someone with legal knowledge.** It is not legal advice.
> Based on the code on `main` on 2026-12-27.

**Responsible:** the project owner. **Contact for users:** open decision; it must be the one in the
published privacy policy. Keep request and incident records in a private place, never in a public
repository or issue.

## User requests

Access, rectification, erasure, restriction, portability, objection and withdrawal of consent.

1. Record the date, the person and what they ask.
2. Confirm the identity: the request should come from, or be confirmed through, the account's e-mail.
   Do not ask for identity documents unless there is real doubt.
3. Answer within **one month**. It can be extended by two more for complex requests, telling the person
   why within the first month.
4. Act (table below), then answer in writing with what was done, what was kept and why, and the right to
   complain to the supervisory authority.

| Request | How, today |
|---|---|
| Access or copy | No export exists ([backend#101](https://github.com/gymhub-org/gymhub-backend/issues/101)): the owner extracts every record linked to the user, without access tokens, and sends it through a secure channel |
| Rectification | In the app where possible, otherwise by the owner in the database |
| Erasure of the account | No self-service yet ([backend#99](https://github.com/gymhub-org/gymhub-backend/issues/99)): see below |
| Erasure of part of the data | Chat history, memories, workouts and weight entries in the app; synced health data by the owner ([backend#100](https://github.com/gymhub-org/gymhub-backend/issues/100)) |
| Disconnect Google | Health in Settings (keeps synced data); any access at Google account permissions |
| Withdraw consent or object | Stop the processing concerned; where no switch exists yet, agree on disconnection or erasure |

### Erasing an account by hand

1. Take a fresh backup and rehearse on a restored copy the first time.
2. Revoke the Google tokens of the account.
3. Delete the user record. The models declare that the user's records are deleted with it; check that no
   row is left, and review the catalog entries that came from that person's calendar.
4. Tell the person that events in their Google Calendar stay there, and that backups keep a copy until
   they rotate.
5. Keep the list of erased accounts privately, so that a restored backup can be cleaned again.

## Security incidents

An incident is any loss, change, disclosure or unauthorized access to personal data.

1. **Record** when it was noticed, by whom and what is known.
2. **Contain:** stop the affected service or feature, revoke tokens, rotate the affected
   credentials and keep logs and a copy as evidence.
3. **Assess:** which data, how many people, whether health data is involved and the likely harm.
4. **Notify the supervisory authority within 72 hours** of becoming aware, unless the breach is unlikely
   to be a risk to people. A first notice can be completed later. Which authority: open decision
   (confirm whether it is the Spanish AEPD).
5. **Tell the people affected** without undue delay when the risk to them is high: what happened, likely
   consequences, measures taken, what they can do and whom to contact.
6. **Recover** from a verified backup and check erased accounts again.
7. **Review:** cause, fix and follow-up. Every incident is recorded, notified or not.

Report a suspected vulnerability privately to the owner, never in a public issue. The private channel is
an open decision.

## Open decisions

- Published contact and private channel for vulnerability reports.
- Supervisory authority.
- Retention of request and incident records.
- Legal bases and the retention periods not yet decided (see the [record](records-of-processing.md)).
