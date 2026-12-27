"""What the smoke and load tests share: sign-in, Calendar events and a few checks."""
import datetime as dt
import os

import requests

BACKEND = os.environ["BACKEND_URL"]
AI = os.environ["AI_URL"]
FRONTEND = os.environ["FRONTEND_URL"]
FAKE = os.environ["FAKE_URL"]
CALENDAR = f"{FAKE}/www.googleapis.com/calendar/v3/calendars"


def check(condition, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def ok(response: requests.Response) -> requests.Response:
    check(response.ok, f"{response.request.method} {response.url} -> {response.status_code}: {response.text[:500]}")
    return response


def when(days_ago: int, hour: int = 10) -> str:
    day = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days_ago)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%S")


def sign_in(email: str) -> requests.Session:
    """Sign in with Google. Calendar access and consents are separate steps, as for a real user."""
    session = requests.Session()
    body = ok(session.post(f"{BACKEND}/auth/google", json={"code": f"e2e:{email}"}, timeout=30)).json()
    session.headers["Authorization"] = f"Bearer {body['access_token']}"
    return session


def connect_calendar(session: requests.Session, email: str) -> None:
    ok(session.post(f"{BACKEND}/auth/calendar", json={"code": f"e2e-calendar:{email}"}, timeout=30))


def grant_consents(session: requests.Session) -> None:
    """Accept the current text of every purpose."""
    for consent in ok(session.get(f"{BACKEND}/users/me/consents", timeout=30)).json()["consents"]:
        url = f"{BACKEND}/users/me/consents/{consent['purpose']}"
        ok(session.put(url, json={"version": consent["current_version"]}, timeout=30))


def new_calendar(session: requests.Session) -> str:
    created = ok(session.post(f"{BACKEND}/workouts/create-calendar", params={"name": "E2E"}, timeout=30)).json()
    ok(session.post(f"{BACKEND}/workouts/set-calendar", params={"calendar_id": created["id"]}, timeout=30))
    return created["id"]


FAKE_AUTH = {"Authorization": "Bearer at-runner"}


def event_body(title: str, lines: list[str], days_ago: int) -> dict:
    return {
        "summary": title,
        "description": "\n".join(["[GymHub]", *lines]),
        "start": {"dateTime": when(days_ago) + "Z"},
        "end": {"dateTime": when(days_ago, 11) + "Z"},
    }


def add_event(calendar_id: str, title: str, lines: list[str], days_ago: int) -> str:
    url = f"{CALENDAR}/{calendar_id}/events"
    return ok(requests.post(url, json=event_body(title, lines, days_ago), headers=FAKE_AUTH, timeout=30)).json()["id"]


def sync(session: requests.Session) -> dict:
    return ok(session.post(f"{BACKEND}/workouts/sync-all", timeout=60)).json()


def workouts(session: requests.Session) -> dict[str, dict]:
    return {w["title"]: w for w in ok(session.get(f"{BACKEND}/workouts", timeout=30)).json()}
