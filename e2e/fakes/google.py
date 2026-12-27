"""Fake Google (sign-in, Calendar) and fake Gemini, kept in memory. For tests only."""
import datetime as dt
import itertools
import json
import time
from urllib.parse import parse_qs

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from jose import jwt

app = FastAPI()

KEY_ID = "e2e"
_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "e2e")])
_now = dt.datetime.now(dt.timezone.utc)
CERT = (
    x509.CertificateBuilder()
    .subject_name(_name)
    .issuer_name(_name)
    .public_key(_key.public_key())
    .serial_number(1)
    .not_valid_before(_now - dt.timedelta(days=1))
    .not_valid_after(_now + dt.timedelta(days=1))
    .sign(_key, hashes.SHA256())
    .public_bytes(serialization.Encoding.PEM)
    .decode()
)
PRIVATE_KEY = _key.private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
).decode()

calendars: dict[str, str] = {}
events: dict[str, dict[str, dict]] = {}
revision = itertools.count(1)
ids = itertools.count(1)
tool_results: list[dict] = []


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/oauth2.googleapis.com/token")
async def token(request: Request):
    form = {k: v[0] for k, v in parse_qs((await request.body()).decode()).items()}
    if form.get("grant_type") == "refresh_token":
        email = form["refresh_token"].removeprefix("rt-")
        return {"access_token": f"at-{email}", "expires_in": 3600, "token_type": "Bearer"}
    # "e2e:<email>" signs in; "e2e-calendar:<email>" also grants Calendar, as the second consent screen does.
    kind, email = form["code"].split(":", 1)
    scope = "openid email profile"
    if kind == "e2e-calendar":
        scope += " https://www.googleapis.com/auth/calendar"
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": form["client_id"],
        "sub": f"sub-{email}",
        "email": email,
        "email_verified": True,
        "name": "E2E User",
        "iat": now,
        "exp": now + 3600,
    }
    return {
        "access_token": f"at-{email}",
        "refresh_token": f"rt-{email}",
        "id_token": jwt.encode(claims, PRIVATE_KEY, algorithm="RS256", headers={"kid": KEY_ID}),
        "scope": scope,
        "expires_in": 3600,
        "token_type": "Bearer",
    }


@app.get("/www.googleapis.com/oauth2/v1/certs")
def certs():
    return {KEY_ID: CERT}


CALENDAR = "/www.googleapis.com/calendar/v3"


def _signed_in(request: Request) -> None:
    if not request.headers.get("authorization", "").startswith("Bearer at-"):
        raise HTTPException(401, "missing access token")


def _event(calendar_id: str, event_id: str) -> dict:
    event = events.get(calendar_id, {}).get(event_id)
    if not event:
        raise HTTPException(404, "not found")
    return event


@app.post(CALENDAR + "/calendars")
async def create_calendar(request: Request):
    _signed_in(request)
    calendar_id = f"cal-{next(ids)}"
    calendars[calendar_id] = (await request.json())["summary"]
    return {"id": calendar_id, "summary": calendars[calendar_id]}


@app.get(CALENDAR + "/users/me/calendarList")
def calendar_list(request: Request):
    _signed_in(request)
    return {"items": [{"id": i, "summary": s} for i, s in calendars.items()]}


@app.get(CALENDAR + "/calendars/{calendar_id}/events")
def list_events(calendar_id: str, request: Request, syncToken: int = 0):
    _signed_in(request)
    items = [e for e in events.get(calendar_id, {}).values() if e["_revision"] > syncToken]
    latest = max((e["_revision"] for e in events.get(calendar_id, {}).values()), default=0)
    return {"items": items, "nextSyncToken": str(max(latest, syncToken))}


def _store(calendar_id: str, event_id: str, body: dict) -> dict:
    event = {**body, "id": event_id, "status": "confirmed", "_revision": next(revision)}
    events.setdefault(calendar_id, {})[event_id] = event
    return event


@app.post(CALENDAR + "/calendars/{calendar_id}/events")
async def insert_event(calendar_id: str, request: Request):
    _signed_in(request)
    return _store(calendar_id, f"ev{next(ids)}", await request.json())


@app.get(CALENDAR + "/calendars/{calendar_id}/events/{event_id}")
def get_event(calendar_id: str, event_id: str, request: Request):
    _signed_in(request)
    return _event(calendar_id, event_id)


@app.put(CALENDAR + "/calendars/{calendar_id}/events/{event_id}")
async def update_event(calendar_id: str, event_id: str, request: Request):
    _signed_in(request)
    _event(calendar_id, event_id)
    return _store(calendar_id, event_id, await request.json())


@app.delete(CALENDAR + "/calendars/{calendar_id}/events/{event_id}")
def delete_event(calendar_id: str, event_id: str, request: Request):
    _signed_in(request)
    _event(calendar_id, event_id).update(status="cancelled", _revision=next(revision))
    return Response(status_code=204)


def _gemini_answer(body: dict) -> dict:
    """Ask for the workouts once, then answer. Enough to exercise the whole tool loop."""
    parts = body["contents"][-1]["parts"]
    results = [p["functionResponse"] for p in parts if "functionResponse" in p]
    if results:
        tool_results.extend(results)
        part = {"text": "E2E answer based on your workouts."}
    else:
        part = {"functionCall": {"name": "get_workouts", "args": {"days": 30}}}
    return {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]}


@app.post("/generativelanguage.googleapis.com/{version}/models/{model_and_method}")
async def gemini(version: str, model_and_method: str, request: Request):
    answer = _gemini_answer(await request.json())
    if model_and_method.endswith(":streamGenerateContent"):
        return StreamingResponse(iter([f"data: {json.dumps(answer)}\r\n\r\n"]), media_type="text/event-stream")
    return JSONResponse(answer)


@app.get("/_fake/events/{calendar_id}")
def all_events(calendar_id: str):
    return list(events.get(calendar_id, {}).values())


@app.get("/_fake/tool-results")
def all_tool_results():
    return tool_results
