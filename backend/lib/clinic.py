"""ClinicFlow domain service layer.

One place owns every business rule — booking validation, double-booking prevention,
cancellation, rescheduling, payment state — and it is shared by the REST API, the
admin dashboard AND the chatbot, so the chat can never bypass validation.
"""

import random
import re
import string
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lib.dates import today_iso
from models import entities as ent

CLINIC_NAME = "NovaCare Family Clinic"
CLINIC_ADDRESS = "12 Wellness Avenue, HSR Layout, Bengaluru 560102"
CLINIC_PHONE = "+91 80 4567 8900"
FRONT_DESK_HOURS = "Mon-Sat 9:00 AM - 8:00 PM, Sunday closed"

SLOT_MINUTES = 30
PHONE_RE = re.compile(r"^\+?[0-9][0-9\s\-]{7,14}$")


class ClinicError(Exception):
    """Business-rule violation with an HTTP status; routers + chatbot both handle it."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def clinic_now() -> datetime:
    """Current wall-clock in the clinic's timezone (APP_TZ, default Asia/Kolkata)."""
    import os

    return datetime.now(ZoneInfo(os.environ.get("APP_TZ", "Asia/Kolkata")))


def today() -> str:
    return today_iso()


# --------------------------------------------------------------------- slots
def schedule_slots(schedule: ent.DoctorSchedule) -> list[str]:
    start_h, start_m = map(int, schedule.start_time.split(":"))
    end_h, end_m = map(int, schedule.end_time.split(":"))
    start = start_h * 60 + start_m
    end = end_h * 60 + end_m
    return [
        f"{(start + m) // 60:02d}:{(start + m) % 60:02d}"
        for m in range(0, max(end - start, 0), SLOT_MINUTES)
    ]


def day_slots(db: Session, doctor: ent.Doctor, date_str: str) -> list[str]:
    """All slot times the doctor theoretically offers on that date."""
    weekday = datetime.strptime(date_str, "%Y-%m-%d").weekday()
    out: list[str] = []
    for sched in doctor.schedules:
        if sched.weekday == weekday:
            out.extend(schedule_slots(sched))
    return sorted(set(out))


def slot_map(db: Session, doctor: ent.Doctor, date_str: str) -> list[dict]:
    """Slots for a date, each marked available/ taken. Past slots today are unavailable."""
    taken = set(
        db.scalars(
            select(ent.Appointment.time).where(
                ent.Appointment.doctor_id == doctor.id,
                ent.Appointment.date == date_str,
                ent.Appointment.status != "cancelled",
            )
        )
    )
    now = clinic_now()
    is_today = date_str == now.strftime("%Y-%m-%d")
    cutoff = (now + timedelta(minutes=15)).strftime("%H:%M")
    slots = []
    for t in day_slots(db, doctor, date_str):
        if is_today and t <= cutoff:
            slots.append({"time": t, "available": False})
        else:
            slots.append({"time": t, "available": t not in taken})
    return slots


def next_available_dates(db: Session, doctor: ent.Doctor, days: int = 7) -> list[str]:
    out = []
    d = datetime.strptime(today(), "%Y-%m-%d")
    for i in range(days):
        ds = (d + timedelta(days=i)).strftime("%Y-%m-%d")
        if day_slots(db, doctor, ds):
            out.append(ds)
    return out[:3]


# ----------------------------------------------------------------- reference
def unique_booking_ref(db: Session, prefix: str = "NC-", length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(50):
        ref = prefix + "".join(random.choices(alphabet, k=length))
        if not db.scalars(
            select(ent.Appointment.id).where(ent.Appointment.booking_ref == ref)
        ).first():
            return ref
    raise ClinicError(500, "could not allocate a booking reference")


def unique_payment_ref(db: Session) -> str:
    for _ in range(50):
        ref = "CF-DEMO-" + "".join(random.choices(string.digits + string.ascii_uppercase, k=6))
        if not db.scalars(select(ent.Payment.id).where(ent.Payment.reference == ref)).first():
            return ref
    raise ClinicError(500, "could not allocate a payment reference")


# ---------------------------------------------------------------- logging
def log_notification(
    db: Session,
    appt: ent.Appointment | None,
    notif_type: str,
    message: str,
    status: str = "logged - not sent",
) -> ent.Notification:
    row = ent.Notification(
        appointment_id=appt.id if appt else None,
        patient_name=appt.patient.name if appt else "Unknown",
        phone=appt.patient.phone if appt else "-",
        type=notif_type,
        message=message,
        channel="WhatsApp (simulated)",
        status=status,
    )
    db.add(row)
    return row


def log_event(db: Session, appt: ent.Appointment, event: str, detail: str = "") -> None:
    db.add(ent.AppointmentEvent(appointment_id=appt.id, event=event, detail=detail))


def _commit_slot(db: Session, doctor: ent.Doctor, date: str, time: str) -> None:
    """Commit a change that claims a slot. The partial unique index `uq_active_slot` is the
    final guard against two simultaneous requests both passing the availability check -
    the loser gets a clean 409 instead of a 500."""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ClinicError(
            409, f"{human_time(time)} on {human_date(date)} was just taken. Pick another slot."
        )


def human_time(t: str) -> str:
    h, m = map(int, t.split(":"))
    ampm = "AM" if h < 12 else "PM"
    hh = h % 12 or 12
    return f"{hh}:{m:02d} {ampm}"


def human_date(d: str) -> str:
    return datetime.strptime(d, "%Y-%m-%d").strftime("%a, %d %b %Y")


# ---------------------------------------------------------------- validation
def validate_phone(phone: str) -> str:
    p = phone.strip()
    if not PHONE_RE.match(p) or len(re.sub(r"\D", "", p)) < 10:
        raise ClinicError(400, "Please provide a valid phone number (at least 10 digits).")
    return p


def validate_name(name: str) -> str:
    n = name.strip()
    if len(n) < 3 or not re.search(r"[A-Za-z]{3}", n):
        raise ClinicError(400, "Please provide the patient's full name.")
    return n


def validate_date(date_str: str) -> str:
    try:
        d = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ClinicError(400, "Invalid date. Expected YYYY-MM-DD.")
    if d.strftime("%Y-%m-%d") < today():
        raise ClinicError(400, "That date is in the past. Please pick today or a future date.")
    return d.strftime("%Y-%m-%d")


def get_doctor(db: Session, doctor_id: str) -> ent.Doctor:
    doc = db.get(ent.Doctor, doctor_id)
    if not doc:
        raise ClinicError(404, "Doctor not found.")
    return doc


def get_appointment_by_ref(db: Session, ref: str) -> ent.Appointment:
    ref = ref.strip().upper()
    appt = db.scalars(
        select(ent.Appointment).where(ent.Appointment.booking_ref == ref)
    ).first()
    if not appt:
        raise ClinicError(404, f"No appointment found with booking ID {ref}.")
    return appt


# ------------------------------------------------------------------ booking
def book_appointment(
    db: Session,
    *,
    patient_name: str,
    phone: str,
    doctor_id: str,
    date: str,
    time: str,
    service_id: str | None = None,
    source: str = "whatsapp",
) -> ent.Appointment:
    doctor = get_doctor(db, doctor_id)
    if not doctor.is_active:
        raise ClinicError(400, f"{doctor.name} is not accepting appointments right now.")

    name = validate_name(patient_name)
    phone = validate_phone(phone)
    date = validate_date(date)
    time = time.strip()

    offered = {s["time"] for s in slot_map(db, doctor, date) if s["available"]}
    if time not in offered:
        if time in {s["time"] for s in slot_map(db, doctor, date)}:
            raise ClinicError(409, f"{human_time(time)} on {human_date(date)} was just taken. Pick another slot.")
        raise ClinicError(
            400,
            f"{doctor.name} does not have a {human_time(time)} slot on {human_date(date)}.",
        )

    patient = db.scalars(select(ent.Patient).where(ent.Patient.phone == phone)).first()
    if not patient:
        patient = ent.Patient(name=name, phone=phone)
        db.add(patient)
        db.flush()
    else:
        patient.name = name  # keep the freshest spelling

    fee = doctor.consultation_fee
    if service_id:
        svc = db.get(ent.Service, service_id)
        if svc:
            fee = svc.price

    appt = ent.Appointment(
        booking_ref=unique_booking_ref(db),
        patient_id=patient.id,
        doctor_id=doctor.id,
        date=date,
        time=time,
        fee=fee,
        source=source,
        status="confirmed",
    )
    db.add(appt)
    db.flush()

    db.add(
        ent.Payment(
            appointment_id=appt.id,
            amount=fee,
            reference=unique_payment_ref(db),
            status="pending",
        )
    )
    log_event(db, appt, "booked", f"Booked via {source} for {human_date(date)} {human_time(time)}")
    log_notification(
        db,
        appt,
        "booking_confirmation",
        f"Hi {name}, your {CLINIC_NAME} appointment with {doctor.name} on "
        f"{human_date(date)} at {human_time(time)} is CONFIRMED. Booking ID: {appt.booking_ref}. "
        f"Consultation fee Rs.{fee:.0f} (pay at clinic or via the demo payment screen). "
        "Please arrive 10 minutes early. - NovaCare desk",
    )
    _commit_slot(db, doctor, date, time)
    db.refresh(appt)
    return appt


# --------------------------------------------------------------- cancellation
def cancel_appointment(db: Session, ref: str, reason: str = "") -> ent.Appointment:
    appt = get_appointment_by_ref(db, ref)
    if appt.status == "cancelled":
        raise ClinicError(400, f"Booking {appt.booking_ref} is already cancelled.")
    if appt.status == "completed":
        raise ClinicError(400, f"Booking {appt.booking_ref} is already completed and cannot be cancelled.")
    appt.status = "cancelled"
    log_event(db, appt, "cancelled", reason or "Cancelled by patient")
    log_notification(
        db,
        appt,
        "cancellation",
        f"Hi {appt.patient.name}, your {CLINIC_NAME} appointment with {appt.doctor.name} on "
        f"{human_date(appt.date)} at {human_time(appt.time)} has been CANCELLED "
        f"(Booking ID: {appt.booking_ref}). The slot is now free. We hope to see you soon. - NovaCare desk",
    )
    db.commit()
    db.refresh(appt)
    return appt


# --------------------------------------------------------------- reschedule
def reschedule_appointment(db: Session, ref: str, date: str, time: str) -> ent.Appointment:
    appt = get_appointment_by_ref(db, ref)
    if appt.status == "cancelled":
        raise ClinicError(400, f"Booking {appt.booking_ref} was cancelled - please make a new booking.")
    if appt.status == "completed":
        raise ClinicError(400, f"Booking {appt.booking_ref} is completed and cannot be rescheduled.")

    date = validate_date(date)
    time = time.strip()
    doctor = appt.doctor

    offered = {s["time"] for s in slot_map(db, doctor, date) if s["available"]}
    if appt.date == date and appt.time == time:
        raise ClinicError(400, "That is already the booked slot - nothing to change.")
    if time not in offered:
        if time in {s["time"] for s in slot_map(db, doctor, date)}:
            raise ClinicError(409, f"{human_time(time)} on {human_date(date)} was just taken. Pick another slot.")
        raise ClinicError(400, f"{doctor.name} does not have a {human_time(time)} slot on {human_date(date)}.")

    old = f"{human_date(appt.date)} {human_time(appt.time)}"
    appt.date = date
    appt.time = time
    log_event(db, appt, "rescheduled", f"Moved from {old} to {human_date(date)} {human_time(time)}")
    log_notification(
        db,
        appt,
        "reschedule",
        f"Hi {appt.patient.name}, your {CLINIC_NAME} appointment with {doctor.name} has been "
        f"RESCHEDULED from {old} to {human_date(date)} at {human_time(time)} "
        f"(Booking ID: {appt.booking_ref}). - NovaCare desk",
    )
    _commit_slot(db, doctor, date, time)
    db.refresh(appt)
    return appt


# ------------------------------------------------------------------- payments
def ensure_pending_payment(db: Session, appt: ent.Appointment) -> ent.Payment:
    pay = appt.payment
    if not pay:
        pay = ent.Payment(
            appointment_id=appt.id,
            amount=appt.fee,
            reference=unique_payment_ref(db),
            status="pending",
        )
        db.add(pay)
        db.commit()
        db.refresh(pay)
    return pay


def simulate_payment_success(db: Session, ref: str) -> ent.Payment:
    """Demo action: flips a pending payment to paid. Clearly labelled as simulated in the UI."""
    appt = get_appointment_by_ref(db, ref)
    if appt.status == "cancelled":
        raise ClinicError(400, f"Booking {appt.booking_ref} is cancelled - there is nothing to pay.")
    pay = ensure_pending_payment(db, appt)
    if pay.status == "paid":
        return pay
    pay.status = "paid"
    pay.paid_at = utc_now_db()
    log_event(db, appt, "payment_paid", f"Simulated payment {pay.reference} marked paid (demo, no real money)")
    log_notification(
        db,
        appt,
        "payment_received",
        f"Hi {appt.patient.name}, we have received your consultation fee of Rs.{pay.amount:.0f} "
        f"for {appt.doctor.name} on {human_date(appt.date)} at {human_time(appt.time)} "
        f"(Payment ref: {pay.reference}). Receipt: DEMO - NO REAL PAYMENT. - NovaCare desk",
    )
    db.commit()
    db.refresh(pay)
    return pay


def utc_now_db():
    from models.entities import utc_now

    return utc_now()


# ----------------------------------------------------------------- admin ops
def set_appointment_status(db: Session, appt: ent.Appointment, status: str) -> ent.Appointment:
    if status not in {"confirmed", "cancelled", "completed"}:
        raise ClinicError(400, "Status must be confirmed, cancelled or completed.")
    if status == appt.status:
        return appt
    if status == "cancelled":
        return cancel_appointment(db, appt.booking_ref, reason="Updated by front desk")
    if appt.status == "completed" and status == "confirmed":
        raise ClinicError(400, f"Booking {appt.booking_ref} is completed and cannot be re-confirmed.")
    if appt.status == "cancelled":
        # Re-activating: the slot may have been re-booked (or the past) since the cancellation.
        validate_date(appt.date)
        free = {s["time"] for s in slot_map(db, appt.doctor, appt.date) if s["available"]}
        if appt.time not in free:
            raise ClinicError(409, f"{human_time(appt.time)} on {human_date(appt.date)} is no longer free, "
                                   "so this cancelled booking cannot be re-confirmed. Make a new booking.")
    appt.status = status
    log_event(db, appt, status, f"Status set to {status} by front desk")
    _commit_slot(db, appt.doctor, appt.date, appt.time)
    db.refresh(appt)
    return appt


def tomorrow_iso() -> str:
    return (datetime.strptime(today(), "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")


# ------------------------------------------------------------------ handoff
def create_handoff(
    db: Session, *, session_id: str, message: str, kind: str = "requested",
    patient_name: str | None = None, phone: str | None = None,
) -> ent.HandoffRequest:
    """Queue a message for the front desk. One OPEN request per chat session: a repeat
    ask updates the existing request instead of flooding the staff queue."""
    existing = db.scalars(
        select(ent.HandoffRequest).where(
            ent.HandoffRequest.session_id == session_id, ent.HandoffRequest.status == "open"
        )
    ).first()
    message = message.strip()[:1000]
    if existing:
        if kind == "requested":          # an explicit ask outranks an unanswered question
            existing.kind = "requested"
        if message and message not in existing.message:
            existing.message = (existing.message + "\n---\n" + message)[:1000]
        existing.patient_name = existing.patient_name or patient_name
        existing.phone = existing.phone or phone
        db.commit()
        return existing
    row = ent.HandoffRequest(
        session_id=session_id, message=message, kind=kind, patient_name=patient_name, phone=phone,
    )
    db.add(row)
    db.add(ent.Notification(
        appointment_id=None, patient_name=patient_name or "Chat visitor", phone=phone or "-",
        type="handoff",
        message=("Patient asked for a person: " if kind == "requested" else "Unanswered question queued for staff: ")
        + (message[:200] or "(no text)"),
        channel="Front desk queue (internal)", status="open - awaiting staff",
    ))
    db.commit()
    db.refresh(row)
    return row


def resolve_handoff(db: Session, handoff_id: str, staff_email: str, note: str = "") -> ent.HandoffRequest:
    row = db.get(ent.HandoffRequest, handoff_id)
    if not row:
        raise ClinicError(404, "Enquiry not found.")
    if row.status == "resolved":
        raise ClinicError(400, "This enquiry is already resolved.")
    row.status = "resolved"
    row.resolution_note = note.strip()[:500]
    row.resolved_by = staff_email
    row.resolved_at = utc_now_db()
    db.commit()
    db.refresh(row)
    return row
