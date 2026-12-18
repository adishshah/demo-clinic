"""Human handoff queue + admin-managed FAQs."""

import uuid

from tests.test_chat import say


def _find(admin, sid, status="all"):
    return [h for h in admin.get("/admin/handoffs", params={"status": status}).json() if h["session_id"] == sid]


def test_handoff_endpoints_require_login(client):
    assert client.get("/admin/handoffs").status_code == 401
    assert client.get("/admin/faqs").status_code == 401
    assert client.post("/admin/faqs", json={"question": "Q?????", "answer": "ans"}).status_code == 401


def test_patient_can_request_a_human_and_staff_can_resolve(admin):
    sid = uuid.uuid4().hex
    r = say(admin, sid, "I want to talk to a person")
    assert "front-desk queue" in r["reply"] and "24/7" not in r["reply"]
    assert any(c["type"] == "handoff" for c in r["cards"])

    (req,) = _find(admin, sid)
    assert req["status"] == "open" and req["kind"] == "requested"
    assert admin.get("/admin/stats").json()["open_handoffs"] >= 1

    done = admin.post(f"/admin/handoffs/{req['id']}/resolve", json={"note": "Called the patient"})
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "resolved" and body["resolved_by"] == "admin@novacare.in" and body["resolved_at"]
    assert admin.post(f"/admin/handoffs/{req['id']}/resolve", json={}).status_code == 400   # already resolved
    assert admin.post("/admin/handoffs/nope/resolve", json={}).status_code == 404
    assert _find(admin, sid, "open") == []


def test_unanswered_question_is_queued_for_staff_not_guessed(admin):
    sid = uuid.uuid4().hex
    r = say(admin, sid, "Do you sell mangoes on Wednesdays")
    assert "front desk" in r["reply"].lower() and "Mon-Sat" in r["reply"]
    (req,) = _find(admin, sid)
    assert req["kind"] == "unanswered" and "mangoes" in req["message"]


def test_repeat_asks_do_not_flood_the_queue(admin):
    sid = uuid.uuid4().hex
    say(admin, sid, "Do you sell mangoes on Wednesdays")
    say(admin, sid, "talk to a person please")
    say(admin, sid, "agent")
    (req,) = _find(admin, sid)                                   # still exactly one open request
    assert req["kind"] == "requested" and "mangoes" in req["message"]


def test_notification_history_records_handoffs(admin):
    sid = uuid.uuid4().hex
    say(admin, sid, "speak to someone")
    assert any(n["type"] == "handoff" for n in admin.get("/admin/notifications").json())


def test_faq_crud_and_patient_retrieval(admin):
    token = uuid.uuid4().hex[:8]
    created = admin.post("/admin/faqs", json={
        "question": f"Is there a wheelchair ramp {token}?",
        "answer": f"Yes, step-free access at the main entrance. ({token})",
        "keywords": f"wheelchair, ramp{token}, Accessibility",
        "category": "Access",
    })
    assert created.status_code == 201, created.text
    faq = created.json()
    assert faq["keywords"] == f"wheelchair,ramp{token},accessibility" and faq["category"] == "access"

    # the patient assistant now answers from it
    r = say(admin, uuid.uuid4().hex, f"do you have a wheelchair ramp{token}")
    assert token in r["reply"] and "step-free" in r["reply"]

    # edit -> new answer is served
    upd = admin.put(f"/admin/faqs/{faq['id']}", json={
        "question": faq["question"], "answer": f"Updated answer {token}", "keywords": faq["keywords"], "category": "access"})
    assert upd.status_code == 200
    assert f"Updated answer {token}" in say(admin, uuid.uuid4().hex, f"wheelchair ramp{token}")["reply"]

    # delete -> no longer served, and the public list drops it
    assert admin.delete(f"/admin/faqs/{faq['id']}").status_code == 200
    assert faq["id"] not in [f["id"] for f in admin.get("/faqs").json()]
    assert admin.delete(f"/admin/faqs/{faq['id']}").status_code == 404
    assert f"Updated answer {token}" not in say(admin, uuid.uuid4().hex, f"wheelchair ramp{token}")["reply"]


def test_faq_without_keywords_still_matches_by_question_wording(admin):
    token = uuid.uuid4().hex[:6]
    faq = admin.post("/admin/faqs", json={
        "question": f"Do you offer vaccination camps {token}", "answer": f"Monthly camps {token}.", "keywords": ""}).json()
    r = say(admin, uuid.uuid4().hex, f"are there vaccination camps {token}")
    assert f"Monthly camps {token}" in r["reply"]
    admin.delete(f"/admin/faqs/{faq['id']}")


def test_faq_validation(admin):
    assert admin.post("/admin/faqs", json={"question": "hi", "answer": "x"}).status_code == 422
    assert admin.post("/admin/faqs", json={"question": "A real question?", "answer": ""}).status_code == 422
