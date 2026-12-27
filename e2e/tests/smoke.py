"""End-to-end smoke test of the three services together."""
import json

import requests

from client import (
    AI, BACKEND, CALENDAR, FAKE, FAKE_AUTH, FRONTEND,
    add_event, check, connect_calendar, event_body, grant_consents, new_calendar, ok, sign_in, sync, when, workouts,
)

ONE = [(10, 40.0)]
SEVERAL = [(10, 40.0), (8, 45.0), (6, 50.0)]

# All pairs of direction x language x number of sets x operation, in six cases instead of 24.
CASES = [
    ("push", "en", ONE, "create"),
    ("push", "es", SEVERAL, "update"),
    ("push", "en", SEVERAL, "delete"),
    ("pull", "es", SEVERAL, "create"),
    ("pull", "en", ONE, "update"),
    ("pull", "es", ONE, "delete"),
]


def lines(sets):
    """Sets are written as weight x reps in the Calendar."""
    return ["Pecho - E2E Press " + ", ".join(f"{weight:g}x{reps}" for reps, weight in sets)]


def stored(workout):
    return sorted((s["reps"], s["weight_kg"]) for s in workout["exercise_sets"])


def event(calendar_id, event_id):
    events = ok(requests.get(f"{FAKE}/_fake/events/{calendar_id}", timeout=30)).json()
    return next((e for e in events if e["id"] == event_id), None)


def check_printed(calendar_id, event_id, sets):
    description = event(calendar_id, event_id)["description"]
    for reps, weight in sets:
        check(f"{weight:g}x{reps}" in description, f"set {weight:g}x{reps} missing in the event: {description}")


def push(session, calendar_id, number, sets, operation, exercise_id):
    title = f"Push {number}"
    payload = {
        "title": title,
        "start_time": when(number),
        "end_time": when(number, 11),
        "exercise_sets": [{"exercise_id": exercise_id, "reps": r, "weight_kg": w} for r, w in sets],
    }
    created = ok(session.post(f"{BACKEND}/workouts", json=payload, timeout=30)).json()
    event_id = created["google_event_id"]
    check(event_id, "the workout was not written to the Calendar")
    check_printed(calendar_id, event_id, sets)
    if operation == "update":
        changed = [(reps + 1, weight) for reps, weight in sets]
        payload["exercise_sets"] = [{"exercise_id": exercise_id, "reps": r, "weight_kg": w} for r, w in changed]
        ok(session.put(f"{BACKEND}/workouts/{created['id']}", json=payload, timeout=30))
        check_printed(calendar_id, event_id, changed)
    if operation == "delete":
        ok(session.delete(f"{BACKEND}/workouts/{created['id']}", timeout=30))
        check(event(calendar_id, event_id)["status"] == "cancelled", "the event survived the delete")


def pull(session, calendar_id, number, sets, operation):
    title = f"Pull {number}"
    event_id = add_event(calendar_id, title, lines(sets), number)
    sync(session)
    check(stored(workouts(session)[title]) == sorted(sets), f"{title}: wrong sets after import")
    url = f"{CALENDAR}/{calendar_id}/events/{event_id}"
    if operation == "update":
        changed = [(reps + 1, weight) for reps, weight in sets]
        ok(requests.put(url, json=event_body(title, lines(changed), number), headers=FAKE_AUTH, timeout=30))
        sync(session)
        check(stored(workouts(session)[title]) == sorted(changed), f"{title}: the change was not imported")
    if operation == "delete":
        ok(requests.delete(url, headers=FAKE_AUTH, timeout=30))
        sync(session)
        check(title not in workouts(session), f"{title}: the workout survived the event")


def check_frontend():
    ok(requests.get(f"{FRONTEND}/health", timeout=30))
    ok(requests.get(FRONTEND, timeout=30))
    check(BACKEND in ok(requests.get(f"{FRONTEND}/env.js", timeout=30)).text, "env.js does not name the backend")


def check_chat(session):
    """AI server -> Gemini -> MCP tool -> backend -> Gemini -> stored answer."""
    token = session.headers["Authorization"]
    response = ok(requests.post(
        f"{AI}/chat", json={"message": "How did my workouts go?"}, headers={"Authorization": token}, timeout=90
    ))
    stream = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    check(not [e for e in stream if e["type"] == "error"], f"the chat failed: {stream}")
    answer = "".join(e.get("text", "") for e in stream if e["type"] == "text")
    check("E2E answer" in answer, f"unexpected answer: {stream}")
    seen = json.dumps(ok(requests.get(f"{FAKE}/_fake/tool-results", timeout=30)).json())
    check("Pull 4" in seen, "the MCP tool did not return the user's workouts to the model")
    history = ok(session.get(f"{BACKEND}/assistant/history", timeout=30)).json()
    check(any("E2E answer" in m["content"] for m in history), "the answer was not stored")


def main():
    check_frontend()
    print("ok  frontend serves the app and points at the backend")
    session = sign_in("smoke@example.com")
    check(not ok(session.get(f"{BACKEND}/auth/me", timeout=30)).json()["has_calendar"], "sign-in granted a calendar")
    connect_calendar(session, "smoke@example.com")
    calendar_id = new_calendar(session)
    print("ok  sign-in, calendar connection and selection")

    # An imported event is how a fresh catalog gets its first exercise.
    add_event(calendar_id, "Seed", lines(ONE), 20)
    sync(session)
    exercise_id = workouts(session)["Seed"]["exercise_sets"][0]["exercise_id"]

    for number, (direction, locale, sets, operation) in enumerate(CASES, start=1):
        ok(session.put(f"{BACKEND}/users/me/locale", json={"locale": locale}, timeout=30))
        if direction == "push":
            push(session, calendar_id, number, sets, operation, exercise_id)
        else:
            pull(session, calendar_id, number, sets, operation)
        print(f"ok  calendar {direction} {operation}, {len(sets)} set(s), {locale}")

    refused = session.get(f"{BACKEND}/assistant/history", timeout=30)
    check(refused.status_code == 403 and "consent_required" in refused.text,
          f"the assistant answered without consent: {refused.status_code} {refused.text[:200]}")
    grant_consents(session)
    print("ok  the assistant is refused until the user consents")

    check_chat(session)
    print("ok  chat answers with data read through MCP")


if __name__ == "__main__":
    main()
