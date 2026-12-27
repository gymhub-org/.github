# Data: backups, restore and migration

## Backups

Dokploy's native PostgreSQL backups copy the database every day to off-site, S3-compatible object
storage (Backblaze B2). Old copies are rotated. The schedule, destination and retention are set in
Dokploy.

A restore into a new, throwaway database was tested on 2026-12-16: all tables and row counts matched.
Repeat that test from time to time; a backup that has not been restored is only a hope.

## The encryption key

Google tokens are stored encrypted. Keep the key **together with the backups, but not inside them**: in a
separate safe place with the same care and for at least as long. A database restored without it keeps
workouts and history, but its Google tokens cannot be read, so every user has to connect Google again.
Restoring the original key recovers the tokens that were not replaced meanwhile.

## Restore

To check a backup, or to recover from data loss:

1. Note the time of the incident and pick the last copy made before it.
2. If the current database still answers, back it up first.
3. Stop the backend, so nothing writes during the restore.
4. Restore into a **new, empty** database of the same PostgreSQL major version, from Dokploy or with
   the PostgreSQL client tools.
5. Compare tables and row counts, and look at a few recent records.
6. Point the backend at the restored database, with the same encryption key, and start it. It migrates
   the database to its own version before serving.
7. Check `/health`, sign in and read your own history.
8. Apply again the account erasures requested after the copy was made.

Google Calendar is not part of the backup: events written after the copy stay in users' calendars.

## Migration from the previous provider

The database was moved once, from Supabase to the PostgreSQL managed by Dokploy, with `pg_dump` and
`pg_restore`, and all 18 tables were verified row by row. The exact commands were not recorded.

The same steps serve any future move:

1. Stop the services that write.
2. `pg_dump` the source in custom format and keep the file.
3. `pg_restore` into an empty database of the same or a newer major version.
4. Compare row counts table by table.
5. Point the backend at the new database, and keep the old one untouched until the new one is confirmed.
