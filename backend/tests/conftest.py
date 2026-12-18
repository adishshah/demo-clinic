"""Pre-scaffolded pytest fixtures for the FastAPI backend.

Tests hit the live uvicorn process managed by supervisor (not an in-process ASGI app), so
the app under test is the same one the frontend and Playwright see. Do NOT re-create this
file — add app-specific fixtures below the marker at the bottom.
"""

import os

import httpx
import pytest
import pytest_asyncio

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8001")
API_URL = f"{BACKEND_URL}/api"


def api_url(path: str = "") -> str:
    """Absolute URL for an /api route: api_url("/status") -> http://localhost:8001/api/status."""
    return f"{API_URL}{path}"


@pytest.fixture(scope="session")
def backend_url() -> str:
    return BACKEND_URL


@pytest.fixture
def client():
    """Sync httpx client rooted at /api — the default for endpoint tests.

    Example:
        def test_status(client):
            assert client.get("/status").status_code == 200
    """
    with httpx.Client(base_url=API_URL, timeout=30.0) as c:
        yield c


@pytest_asyncio.fixture
async def aclient():
    """Async variant, for tests that also await motor/backend helpers directly."""
    async with httpx.AsyncClient(base_url=API_URL, timeout=30.0) as c:
        yield c


# --- app-specific fixtures below this line ---
import random
from datetime import date, timedelta

ADMIN_EMAIL = "admin@novacare.in"
ADMIN_PASSWORD = "nova1234"


@pytest.fixture
def admin(client):
    """Same client, signed in as the seeded demo admin (cookie session)."""
    r = client.post("/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return client


@pytest.fixture
def doctor(client):
    """The seeded General Physician (works Mon-Sat, two shifts a day)."""
    docs = client.get("/doctors").json()
    return next(d for d in docs if d["specialty"] == "General Physician")


def fresh_phone() -> str:
    return "9" + "".join(random.choices("0123456789", k=9))


def free_slots(client, doctor_id: str, days_ahead: int = 2, span: int = 14) -> list[tuple[str, str]]:
    """(date, time) pairs that are bookable right now, starting `days_ahead` days out."""
    out = []
    for i in range(days_ahead, days_ahead + span):
        d = (date.today() + timedelta(days=i)).isoformat()
        av = client.get(f"/doctors/{doctor_id}/availability", params={"date": d}).json()
        out += [(d, s["time"]) for s in av["slots"] if s["available"]]
    random.shuffle(out)
    return out


def book(client, doctor_id: str, *, name="Test Patient", phone=None, slot=None, tries=8):
    """Book a random free slot; retries on 409 so parallel workers never make tests flaky."""
    for _ in range(tries):
        d, t = slot or random.choice(free_slots(client, doctor_id))
        r = client.post("/appointments", json={
            "patient_name": name, "phone": phone or fresh_phone(),
            "doctor_id": doctor_id, "date": d, "time": t, "source": "web",
        })
        if r.status_code != 409 or slot:
            return r
    raise AssertionError("could not secure a free slot")
