"""The WhatsApp-style assistant: rule-based engine, flows, and regressions."""

import uuid

from tests.conftest import book, fresh_phone, free_slots


def say(client, sid, msg):
    r = client.post("/chat", json={"session_id": sid, "message": msg})
    assert r.status_code == 200, f"{msg!r} -> {r.status_code} {r.text}"
    return r.json()


def test_greeting_offers_menu(client):
    r = say(client, uuid.uuid4().hex, "hi")
    assert "Flow" in r["reply"] and "Book appointment" in r["quick_replies"]


def test_menu_escape_does_not_crash_and_resets_the_flow(client):
    """Regression: 'menu' returned a 3-tuple where 4 were expected (HTTP 500) and skipped saving state."""
    sid = uuid.uuid4().hex
    say(client, sid, "book appointment")
    r = say(client, sid, "menu")
    assert "Namaste" in r["reply"]
    after = say(client, sid, "1")           # would have picked a doctor if the flow were still open
    assert "which date" not in after["reply"].lower()


def test_full_booking_through_chat_appears_in_admin(admin, doctor):
    for _attempt in range(4):        # a parallel test may grab our slot mid-flow; the chat must then refuse
        d, t = free_slots(admin, doctor["id"])[0]
        sid, phone = uuid.uuid4().hex, fresh_phone()
        say(admin, sid, "book appointment")
        r = say(admin, sid, doctor["name"])
        assert "Which date" in r["reply"]
        r = say(admin, sid, d)
        assert r["cards"][0]["type"] == "slots"
        say(admin, sid, t)
        say(admin, sid, "Chat Booked Patient")
        r = say(admin, sid, phone)
        booked = [c for c in r["cards"] if c["type"] == "booking"]
        if booked:
            break
    else:
        raise AssertionError("could not complete a chat booking in 4 attempts")
    ref = booked[0]["payload"]["appointment"]["booking_ref"]
    assert any(c["type"] == "payment" for c in r["cards"])
    row = next(a for a in admin.get("/admin/appointments", params={"q": ref}).json())
    assert row["source"] == "whatsapp" and row["date"] == d and row["time"] == t


def test_chat_cannot_double_book_a_taken_slot(client, doctor):
    d, t = free_slots(client, doctor["id"])[0]
    assert book(client, doctor["id"], slot=(d, t)).status_code == 201
    sid = uuid.uuid4().hex
    say(client, sid, "book appointment"); say(client, sid, doctor["name"]); say(client, sid, d)
    r = say(client, sid, t)       # slot already gone: backend validation must win
    assert not any(c["type"] == "booking" for c in r["cards"])


def test_cancel_and_reschedule_by_booking_id_in_chat(client, doctor):
    a, b = free_slots(client, doctor["id"])[:2]
    ref = book(client, doctor["id"], slot=a).json()["booking_ref"]

    sid = uuid.uuid4().hex
    say(client, sid, f"reschedule {ref}")
    say(client, sid, b[0])
    r = say(client, sid, b[1])
    assert "Updated" in r["reply"]
    assert client.get(f"/appointments/{ref}").json()["time"] == b[1]

    r = say(client, uuid.uuid4().hex, f"cancel my appointment {ref}")
    assert "cancelled" in r["reply"].lower()
    assert client.get(f"/appointments/{ref}").json()["status"] == "cancelled"


def test_chat_accepts_five_char_legacy_ids():
    """Regression: demo bookings seeded with 5-char IDs could never be looked up in chat."""
    from lib.chatbot import REF_RE
    assert REF_RE.search("cancel NC-3K153") and REF_RE.search("NC-ABC123")


def test_faq_answers_come_from_the_database(client):
    r = say(client, uuid.uuid4().hex, "what are your clinic timings?")
    assert "9:00 AM" in r["reply"]
    r = say(client, uuid.uuid4().hex, "do you take insurance")
    assert "cashless" in r["reply"].lower()


def test_unknown_message_never_crashes_and_offers_help(client):
    r = say(client, uuid.uuid4().hex, "asdf qwerty zxcv")
    assert r["reply"] and r["quick_replies"]
    assert say(client, uuid.uuid4().hex, "   ")["reply"]       # blank input is handled, not a 500


def test_ai_status_endpoint_reports_fallback_cleanly(client):
    r = client.get("/chat/ai-status")
    assert r.status_code == 200
    assert r.json()["engine"].startswith(("rule-based", "ollama"))
