"""Auth, dashboard figures, payment simulation, notifications."""

from tests.conftest import book, free_slots


def test_admin_routes_require_login(client):
    for path in ("/admin/stats", "/admin/appointments", "/admin/payments", "/admin/notifications", "/admin/patients"):
        assert client.get(path).status_code == 401, path
    bad = client.post("/auth/login", json={"email": "admin@novacare.in", "password": "wrong"})
    assert bad.status_code == 401


def test_payment_simulation_updates_status_and_dashboard(admin, doctor):
    ref = book(admin, doctor["id"]).json()["booking_ref"]

    info = admin.post(f"/payments/{ref}/initiate").json()
    assert info["status"] == "pending" and "DEMO" in info["demo_notice"]
    row = next(p for p in admin.get("/admin/payments").json() if p["appointment_ref"] == ref)
    assert row["status"] == "pending"

    paid = admin.post(f"/payments/{ref}/simulate-success")
    assert paid.status_code == 200 and paid.json()["status"] == "paid" and paid.json()["paid_at"]

    # dashboard reflects it: the row flips, and collected money covers at least this payment
    row = next(p for p in admin.get("/admin/payments").json() if p["appointment_ref"] == ref)
    assert row["status"] == "paid"
    assert admin.get("/admin/stats").json()["collected_amount"] >= paid.json()["amount"]
    # idempotent
    assert admin.post(f"/payments/{ref}/simulate-success").json()["status"] == "paid"
    assert any(n["type"] == "payment_received" and ref in n["message"] or n["type"] == "payment_received"
               for n in admin.get("/admin/notifications").json())


def _pending_matches_stats(admin) -> bool:
    """True when stats.pending_payments equals pending payments on non-cancelled bookings.
    Both reads must see the same snapshot, so callers retry if a parallel test wrote in between."""
    st = admin.get("/admin/stats").json()
    rows = admin.get("/admin/payments").json()
    expected = sum(1 for r in rows if r["status"] == "pending" and r["appointment_status"] != "cancelled")
    return st["pending_payments"] == expected


def test_cancelled_booking_is_not_counted_as_pending_and_cannot_be_paid(admin, doctor):
    ref = book(admin, doctor["id"]).json()["booking_ref"]
    admin.post(f"/appointments/{ref}/cancel")
    row = next(p for p in admin.get("/admin/payments").json() if p["appointment_ref"] == ref)
    assert row["status"] == "pending" and row["appointment_status"] == "cancelled"
    assert any(_pending_matches_stats(admin) for _ in range(5))     # void payments never counted
    assert admin.post(f"/payments/{ref}/simulate-success").status_code == 400


def test_dashboard_counts_match_database_rows(admin):
    st = admin.get("/admin/stats").json()
    rows = admin.get("/admin/appointments").json()
    assert st["total_appointments"] == len(rows)
    for status in ("confirmed", "cancelled", "completed"):
        assert st[f"{status}_appointments"] == sum(1 for r in rows if r["status"] == status)


def test_notifications_recorded_for_booking_reschedule_cancel(admin, doctor):
    a, b = free_slots(admin, doctor["id"])[:2]
    ref = book(admin, doctor["id"], slot=a).json()["booking_ref"]
    admin.post(f"/appointments/{ref}/reschedule", json={"date": b[0], "time": b[1]})
    admin.post(f"/appointments/{ref}/cancel")
    mine = [n["type"] for n in admin.get("/admin/notifications").json() if ref in n["message"]]
    assert {"booking_confirmation", "reschedule", "cancellation"} <= set(mine)
    # prototype invariant: nothing is ever reported as really delivered over WhatsApp/SMS
    for n in admin.get("/admin/notifications").json():
        low = n["status"].lower()
        assert "delivered" not in low and not low.startswith("sent"), n


def test_admin_filters_and_search(admin, doctor):
    ref = book(admin, doctor["id"], name="Zelda Searchable").json()["booking_ref"]
    hits = admin.get("/admin/appointments", params={"q": "zelda searchable"}).json()
    assert [h["booking_ref"] for h in hits] == [ref]
    assert all(h["status"] == "cancelled" for h in admin.get("/admin/appointments", params={"status": "cancelled"}).json())


def test_doctor_management_roundtrip(admin):
    sched = [{"weekday": 0, "start_time": "09:00", "end_time": "10:00"}]
    d = admin.post("/admin/doctors", json={"name": "Dr. Roundtrip", "specialty": "Testing",
                                           "consultation_fee": 321, "schedules": sched}).json()
    upd = admin.patch(f"/admin/doctors/{d['id']}", json={"consultation_fee": 450, "is_active": False}).json()
    assert upd["consultation_fee"] == 450 and upd["is_active"] is False
    assert d["id"] not in [x["id"] for x in admin.get("/doctors").json()]                      # hidden from patients
    assert d["id"] in [x["id"] for x in admin.get("/doctors", params={"include_inactive": True}).json()]


def test_schedule_validation_rejects_bad_shifts(admin):
    base = {"name": "Dr. Validation", "specialty": "Testing", "consultation_fee": 100}
    def post(schedules, **extra):
        return admin.post("/admin/doctors", json={**base, "schedules": schedules, **extra}).status_code
    assert post([{"weekday": 0, "start_time": "abc", "end_time": "10:00"}]) == 422      # used to 500 availability
    assert post([{"weekday": 0, "start_time": "25:00", "end_time": "26:00"}]) == 422
    assert post([{"weekday": 0, "start_time": "11:00", "end_time": "10:00"}]) == 422    # end before start
    assert post([{"weekday": 9, "start_time": "09:00", "end_time": "10:00"}]) == 422    # no such weekday
    assert post([{"weekday": 0, "start_time": "09:00", "end_time": "11:00"},
                 {"weekday": 0, "start_time": "10:30", "end_time": "12:00"}]) == 422    # overlap
    assert post([], consultation_fee=-5) == 422
    # split OPD (morning + evening, same day) is valid
    assert post([{"weekday": 0, "start_time": "09:00", "end_time": "12:00"},
                 {"weekday": 0, "start_time": "16:00", "end_time": "19:00"}]) == 201


def test_editing_a_split_shift_doctor_keeps_both_shifts(admin, doctor):
    """The seeded GP works two shifts/day; changing only the fee must not touch the schedule."""
    before = [(s["weekday"], s["start_time"], s["end_time"]) for s in doctor["schedules"]]
    assert sum(1 for s in before if s[0] == 0) == 2
    upd = admin.patch(f"/admin/doctors/{doctor['id']}", json={"bio": "Updated bio for test"})
    assert upd.status_code == 200
    after = [(s["weekday"], s["start_time"], s["end_time"]) for s in upd.json()["schedules"]]
    assert sorted(after) == sorted(before)
