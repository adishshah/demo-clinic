"""Booking / cancel / reschedule / double-booking rules enforced by the backend."""

import random

from tests.conftest import book, fresh_phone, free_slots


def test_booking_happy_path(client, doctor):
    r = book(client, doctor["id"], name="Asha Verma")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["booking_ref"].startswith("NC-") and len(body["booking_ref"]) == 9
    assert body["status"] == "confirmed"
    assert body["fee"] == doctor["consultation_fee"]
    assert body["payment"]["status"] == "pending"
    assert body["payment"]["reference"].startswith("CF-DEMO-")
    assert [e["event"] for e in body["events"]] == ["booked"]


def test_booking_ids_are_unique(client, doctor):
    refs = {book(client, doctor["id"]).json()["booking_ref"] for _ in range(4)}
    assert len(refs) == 4


def test_slot_disappears_from_availability_after_booking(client, doctor):
    d, t = free_slots(client, doctor["id"])[0]
    assert book(client, doctor["id"], slot=(d, t)).status_code == 201
    av = client.get(f"/doctors/{doctor['id']}/availability", params={"date": d}).json()
    assert next(s for s in av["slots"] if s["time"] == t)["available"] is False


def test_double_booking_is_rejected(client, doctor):
    slot = free_slots(client, doctor["id"])[0]
    assert book(client, doctor["id"], slot=slot).status_code == 201
    second = book(client, doctor["id"], slot=slot)
    assert second.status_code == 409
    assert "taken" in second.json()["detail"].lower()


def test_server_side_validation(client, doctor):
    d, t = free_slots(client, doctor["id"])[0]
    base = {"patient_name": "Valid Name", "phone": fresh_phone(), "doctor_id": doctor["id"], "date": d, "time": t}
    assert client.post("/appointments", json={**base, "phone": "12"}).status_code == 400
    assert client.post("/appointments", json={**base, "patient_name": "A"}).status_code == 400
    assert client.post("/appointments", json={**base, "date": "2020-01-01"}).status_code == 400
    assert client.post("/appointments", json={**base, "date": "not-a-date"}).status_code == 400
    assert client.post("/appointments", json={**base, "time": "03:07"}).status_code == 400  # not a real slot
    assert client.post("/appointments", json={**base, "doctor_id": "nope"}).status_code == 404
    assert client.post("/appointments", json={"patient_name": "x"}).status_code == 422


def test_cancel_frees_slot_and_logs_history(client, doctor):
    slot = free_slots(client, doctor["id"])[0]
    ref = book(client, doctor["id"], slot=slot).json()["booking_ref"]
    r = client.post(f"/appointments/{ref}/cancel")
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert [e["event"] for e in r.json()["events"]] == ["booked", "cancelled"]
    # slot is bookable again
    assert book(client, doctor["id"], slot=slot).status_code == 201


def test_invalid_cancellations(client, doctor):
    assert client.post("/appointments/NC-ZZZZZZ/cancel").status_code == 404
    ref = book(client, doctor["id"]).json()["booking_ref"]
    assert client.post(f"/appointments/{ref}/cancel").status_code == 200
    again = client.post(f"/appointments/{ref}/cancel")
    assert again.status_code == 400 and "already cancelled" in again.json()["detail"]


def test_reschedule_releases_old_slot_and_reserves_new(client, doctor):
    slots = free_slots(client, doctor["id"])
    old, new = slots[0], slots[1]
    ref = book(client, doctor["id"], slot=old).json()["booking_ref"]
    r = client.post(f"/appointments/{ref}/reschedule", json={"date": new[0], "time": new[1]})
    assert r.status_code == 200, r.text
    assert (r.json()["date"], r.json()["time"]) == new
    assert r.json()["events"][-1]["event"] == "rescheduled"

    def available(slot):
        av = client.get(f"/doctors/{doctor['id']}/availability", params={"date": slot[0]}).json()
        return next(s for s in av["slots"] if s["time"] == slot[1])["available"]

    assert available(old) is True      # old slot released
    assert available(new) is False     # new slot reserved


def test_reschedule_conflict_and_noop_rejected(client, doctor):
    a, b = free_slots(client, doctor["id"])[:2]
    ref_a = book(client, doctor["id"], slot=a).json()["booking_ref"]
    book(client, doctor["id"], slot=b)
    conflict = client.post(f"/appointments/{ref_a}/reschedule", json={"date": b[0], "time": b[1]})
    assert conflict.status_code == 409
    same = client.post(f"/appointments/{ref_a}/reschedule", json={"date": a[0], "time": a[1]})
    assert same.status_code == 400
    # the original booking is untouched
    got = client.get(f"/appointments/{ref_a}").json()
    assert (got["date"], got["time"]) == a and got["status"] == "confirmed"


def test_cancelled_booking_cannot_be_rescheduled(client, doctor):
    a, b = free_slots(client, doctor["id"])[:2]
    ref = book(client, doctor["id"], slot=a).json()["booking_ref"]
    client.post(f"/appointments/{ref}/cancel")
    assert client.post(f"/appointments/{ref}/reschedule", json={"date": b[0], "time": b[1]}).status_code == 400


def test_reconfirming_cancelled_booking_onto_taken_slot_is_409_not_500(admin, doctor):
    """Regression: used to raise an unhandled IntegrityError (HTTP 500)."""
    slot = free_slots(admin, doctor["id"])[0]
    first = book(admin, doctor["id"], slot=slot).json()
    admin.post(f"/appointments/{first['booking_ref']}/cancel")
    assert book(admin, doctor["id"], slot=slot).status_code == 201     # someone else takes it
    r = admin.patch(f"/admin/appointments/{first['id']}/status", json={"status": "confirmed"})
    assert r.status_code == 409, r.text


def test_inactive_doctor_cannot_be_booked(admin, client):
    created = admin.post("/admin/doctors", json={
        "name": "Dr. Test Paused", "specialty": "Testing", "consultation_fee": 100,
        "schedules": [{"weekday": d, "start_time": "09:00", "end_time": "12:00"} for d in range(6)],
        "is_active": False,
    }).json()
    d, t = free_slots(client, created["id"])[0]
    r = client.post("/appointments", json={
        "patient_name": "Some Patient", "phone": fresh_phone(), "doctor_id": created["id"], "date": d, "time": t})
    assert r.status_code == 400
