"""ClinicFlow conversational engine (patient WhatsApp assistant).

Reliability contract (project plan, phase 9):
- A rule-based intent engine ALWAYS runs and always answers.
- Ollama is optional: when running locally it may refine intent classification for
  messages the rules could not match. The AI never touches appointment data and
  never bypasses validation - every action goes through the same `lib.clinic`
  service layer the REST API and admin dashboard use.

Conversation state lives in the `chat_sessions` table (JSON blob), so a mid-flow
demo survives a server restart.
"""

import json
import logging
import re
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from lib import clinic
from lib.clinic import ClinicError, CLINIC_ADDRESS, CLINIC_NAME, CLINIC_PHONE, FRONT_DESK_HOURS
from lib.ollama import classify_intent, ollama_status
from models import entities as ent

logger = logging.getLogger(__name__)

MENU_QUICK = ["Book appointment", "Doctor availability", "Consultation fees", "Clinic timings", "Talk to staff"]
GREETING = (
    f"Namaste! I'm *Flow*, the {CLINIC_NAME} assistant.\n"
    "I can book, reschedule or cancel appointments, check doctor availability and fees, "
    "share payment details and answer clinic questions.\n\nHow can I help you today?"
)

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]
ESCAPES = {"menu", "stop", "start over", "never mind", "nevermind", "forget it", "exit", "no thanks"}
REF_RE = re.compile(r"\bNC-[A-Z0-9]{5,8}\b", re.IGNORECASE)
PHONE_RE = re.compile(r"(\+?\d[\d\s\-]{8,14}\d)")


# ------------------------------------------------------------------ parsing
def _parse_date(text: str, now: datetime) -> str | None:
    low = text.lower().strip()
    day = now.date()
    if "day after" in low:
        return (day + timedelta(days=2)).isoformat()
    if "tomorrow" in low or low == "tmrw":
        return (day + timedelta(days=1)).isoformat()
    if "today" in low:
        return day.isoformat()
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", low)
    if m:
        try:
            return datetime(int(m[1]), int(m[2]), int(m[3])).date().isoformat()
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{4}))?\b", low)
    if m:
        try:
            year = int(m[3]) if m[3] else day.year
            return datetime(year, int(m[1]), int(m[2])).date().isoformat()
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(mo[:3] for mo in MONTHS) + r")\w*\b", low)
    if m:
        try:
            month = next(i for i, mo in enumerate(MONTHS) if mo.startswith(m[2]))
            return datetime(day.year, month + 1, int(m[1])).date().isoformat()
        except ValueError:
            return None
    for i, name in enumerate(WEEKDAYS):
        if name in low or name[:3] in low:
            delta = (i - now.weekday()) % 7
            return (day + timedelta(days=delta)).isoformat()
    return None


def _parse_time(text: str) -> str | None:
    low = text.lower().strip()
    if "noon" in low:
        return "12:00"
    m = re.search(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\b", low)
    if not m:
        return None
    hour = int(m[1])
    minute = int(m[2] or 0)
    mer = (m[3] or "").replace(".", "")
    if mer.startswith("p") and hour < 12:
        hour += 12
    elif mer.startswith("a") and hour == 12:
        hour = 0
    if not mer and "evening" in low and hour < 12:
        hour += 12
    if 0 <= hour <= 23 and 0 <= minute <= 59:
        return f"{hour:02d}:{minute:02d}"
    return None


ORDINALS = {"1": 0, "first": 0, "1st": 0, "2": 1, "second": 1, "2nd": 1,
            "3": 2, "third": 2, "3rd": 2, "4": 3, "fourth": 3, "4th": 3}


def _parse_doctor(text: str, doctors: list[ent.Doctor]) -> ent.Doctor | None:
    low = text.lower()
    for word, idx in ORDINALS.items():
        if re.search(rf"\b{word}\b", low) and idx < len(doctors):
            return doctors[idx]
    for doctor in doctors:
        tokens = [t for t in re.split(r"[\s.]+", doctor.name.lower()) if len(t) > 2]
        if any(t in low for t in tokens):
            return doctor
    spec_words = {
        "child": "pediatric", "kids": "pediatric", "bone": "ortho", "bones": "ortho",
        "joint": "ortho", "skin": "derma", "hair": "derma", "general": "general",
        "physician": "general", "fever": "general",
    }
    for word, key in spec_words.items():
        if word in low:
            for doctor in doctors:
                if key in doctor.specialty.lower():
                    return doctor
    return None


def _parse_phone(text: str) -> str | None:
    m = PHONE_RE.search(text)
    if not m:
        return None
    digits = re.sub(r"\D", "", m[1])
    if 10 <= len(digits) <= 13:
        return digits
    return None


def _has(text: str, *words: str) -> bool:
    return any(re.search(rf"\b{w}", text) for w in words)


# ------------------------------------------------------------------ helpers
_STOP = {"what", "when", "where", "which", "does", "have", "with", "your", "about", "there", "that",
         "this", "from", "will", "would", "could", "should", "the", "and", "for", "are", "you", "can", "how"}


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 3 and t not in _STOP}


def _faq_answer(db: Session, low: str) -> str | None:
    """Best FAQ for a message. Admin-set keywords weigh most; question wording is the fallback so
    an FAQ added without keywords still works. Needs a real signal - never guesses."""
    msg_tokens = _tokens(low)
    best, score = None, 0
    for faq in db.scalars(select(ent.Faq)):
        kw_hits = sum(1 for kw in faq.keywords.split(",") if kw.strip() and kw.strip() in low)
        overlap = len(msg_tokens & _tokens(faq.question))
        s = kw_hits * 3 + overlap
        if (kw_hits or overlap >= 2) and s > score:
            best, score = faq, s
    return best.answer if best else None


def _doctors_card(db: Session) -> tuple[str, list]:
    doctors = db.scalars(
        select(ent.Doctor).where(ent.Doctor.is_active.is_(True)).order_by(ent.Doctor.name)
    ).all()
    lines = "\n".join(
        f"{i + 1}. *{d.name}* - {d.specialty} (Rs.{d.consultation_fee:.0f})"
        for i, d in enumerate(doctors)
    )
    reply = f"Here are our doctors. Which one would you like to see?\n\n{lines}"
    card = {"type": "doctors", "payload": {
        "doctors": [
            {"id": d.id, "name": d.name, "specialty": d.specialty,
             "qualification": d.qualification, "fee": d.consultation_fee}
            for d in doctors
        ]
    }}
    return reply, [card]


def _slots_reply(db: Session, doctor: ent.Doctor, date: str) -> tuple[str, list]:
    slots = clinic.slot_map(db, doctor, date)
    free = [s["time"] for s in slots if s["available"]]
    if not slots:
        return (
            f"{doctor.name} does not see patients on {clinic.human_date(date)}. "
            "Which other day works for you?",
            [],
        )
    if not free:
        return (
            f"All of {doctor.name}'s slots on {clinic.human_date(date)} are booked. "
            "Try another day - just tell me the date.",
            [],
        )
    pretty = ", ".join(clinic.human_time(t) for t in free)
    reply = (
        f"{doctor.name} has these free slots on {clinic.human_date(date)}:\n{pretty}\n\n"
        "Which time works for you?"
    )
    card = {"type": "slots", "payload": {
        "doctor_id": doctor.id, "doctor_name": doctor.name, "date": date,
        "slots": slots,
    }}
    return reply, [card]


def _booking_done(db: Session, appt: ent.Appointment) -> tuple[str, list, list]:
    reply = (
        f"Done! Your appointment is confirmed.\n\n"
        f"Booking ID: *{appt.booking_ref}*\n"
        f"{appt.doctor.name} - {clinic.human_date(appt.date)} at {clinic.human_time(appt.time)}\n"
        f"Fee: Rs.{appt.fee:.0f}\n\n"
        "You can pay at the clinic, or tap *Pay consultation fee* below to see the "
        "demo payment screen. Need anything else?"
    )
    cards = [
        {"type": "booking", "payload": {"appointment": _appt_payload(appt)}},
        {"type": "payment", "payload": _payment_payload(db, appt)},
    ]
    quick = ["Pay consultation fee", "My appointments", "Reschedule", "Menu"]
    return reply, cards, quick


def _appt_payload(appt: ent.Appointment) -> dict:
    pay = appt.payment
    return {
        "id": appt.id, "booking_ref": appt.booking_ref,
        "patient_name": appt.patient.name, "phone": appt.patient.phone,
        "doctor_id": appt.doctor.id, "doctor_name": appt.doctor.name,
        "specialty": appt.doctor.specialty, "date": appt.date, "time": appt.time,
        "status": appt.status, "fee": appt.fee, "source": appt.source,
        "payment": {
            "reference": pay.reference, "status": pay.status, "amount": pay.amount,
            "method": pay.method,
        } if pay else None,
    }


def _payment_payload(db: Session, appt: ent.Appointment) -> dict:
    pay = clinic.ensure_pending_payment(db, appt)
    return {
        "booking_ref": appt.booking_ref,
        "patient_name": appt.patient.name,
        "doctor_name": appt.doctor.name,
        "date": appt.date,
        "time": appt.time,
        "amount": pay.amount,
        "reference": pay.reference,
        "status": pay.status,
        "upi_id": "novacare@upi (DEMO)",
        "payee": CLINIC_NAME,
        "method": pay.method,
        "demo_notice": "DEMO - NO REAL PAYMENT. No money moves in this prototype.",
    }


def _my_appointments_reply(db: Session, phone: str) -> tuple[str, list]:
    rows = db.scalars(
        select(ent.Appointment).where(ent.Appointment.patient.has(phone=phone))
        .order_by(ent.Appointment.date.desc(), ent.Appointment.time.desc())
        .limit(10)
    ).all()
    if not rows:
        return f"I couldn't find any appointments for {phone}. Want me to book one?", []
    lines = []
    for a in rows:
        mark = {"confirmed": "OK", "cancelled": "CANCELLED", "completed": "DONE"}.get(a.status, a.status)
        lines.append(
            f"- {a.booking_ref}: {a.doctor.name}, {clinic.human_date(a.date)} at "
            f"{clinic.human_time(a.time)} [{mark}]"
        )
    reply = "Here are your appointments:\n" + "\n".join(lines)
    card = {"type": "appointments", "payload": {"appointments": [_appt_payload(a) for a in rows]}}
    return reply, [card]


# ------------------------------------------------------------------- flows
def _reset() -> dict:
    return {"flow": None, "step": None, "data": {}, "misses": 0}


def _start_booking(db: Session, state: dict) -> tuple[str, list, list]:
    state.update({"flow": "booking", "step": "doctor", "data": {}, "misses": 0})
    reply, cards = _doctors_card(db)
    return reply, cards, ["1", "2", "3", "4"]


def _flow_booking(db: Session, state: dict, low: str, raw: str) -> tuple[str, list, list]:
    data = state["data"]
    doctors = db.scalars(
        select(ent.Doctor).where(ent.Doctor.is_active.is_(True)).order_by(ent.Doctor.name)
    ).all()
    step = state["step"]

    if step == "doctor":
        doc = _parse_doctor(raw, doctors)
        if not doc:
            state["misses"] += 1
            if state["misses"] >= 3:
                state.update(_reset())
                return "No problem. Type *book appointment* whenever you're ready.", [], MENU_QUICK
            reply, cards = _doctors_card(db)
            return "Which doctor would you like? Tap or type a name/number:\n" + reply, cards, ["1", "2", "3", "4"]
        data["doctor_id"] = doc.id
        data["doctor_name"] = doc.name
        state["step"] = "date"
        return (
            f"{doc.name} it is. Which date? You can say *today*, *tomorrow* or a date like *25/06*.",
            [], ["Today", "Tomorrow", "Day after"],
        )

    if step == "date":
        date = _parse_date(raw, clinic.clinic_now())
        if not date:
            state["misses"] += 1
            if state["misses"] >= 3:
                state.update(_reset())
                return "Let's try that later. Type *book appointment* to start again.", [], MENU_QUICK
            return "I didn't catch the date. Try *today*, *tomorrow* or like *25/06*.", [], ["Today", "Tomorrow"]
        doc = next((d for d in doctors if d.id == data["doctor_id"]), None)
        if not doc:
            state.update(_reset())
            return "Something went wrong - let's start again.", [], MENU_QUICK
        reply, cards = _slots_reply(db, doc, date)
        if not cards:
            state["misses"] += 1
            return reply, cards, ["Today", "Tomorrow"]
        data["date"] = date
        state["step"] = "time"
        return reply, cards, [s["time"] for s in cards[0]["payload"]["slots"] if s["available"]][:4]

    if step == "time":
        time = _parse_time(raw)
        doc = next((d for d in doctors if d.id == data["doctor_id"]), None)
        if not doc:
            state.update(_reset())
            return "Something went wrong - let's start again.", [], MENU_QUICK
        if not time:
            reply, cards = _slots_reply(db, doc, data["date"])
            return "Pick one of the available slots please:\n" + reply, cards, []
        # Slot captured; patient identity comes next (booking is validated only at the end).
        state["step"] = "name"
        data["time"] = time
        return f"{clinic.human_time(time)} on {clinic.human_date(data['date'])} - noted. What's the patient's full name?", [], []

    if step == "name":
        try:
            data["name"] = clinic.validate_name(raw)
        except ClinicError:
            state["misses"] += 1
            if state["misses"] >= 3:
                state.update(_reset())
                return "No worries - type *book appointment* to try again.", [], MENU_QUICK
            return "Could you share the patient's full name (as on ID)?", [], []
        state["step"] = "phone"
        return (
            f"Thanks, {data['name'].split(' ')[0]}. What's the best mobile number to reach you? "
            "(e.g. 98765 43210)",
            [], [],
        )

    if step == "phone":
        phone = _parse_phone(raw)
        if not phone:
            state["misses"] += 1
            if state["misses"] >= 3:
                state.update(_reset())
                return "No problem - type *book appointment* to start again.", [], MENU_QUICK
            return "That number didn't look right. Please share a 10-digit mobile number.", [], []
        try:
            appt = clinic.book_appointment(
                db, patient_name=data["name"], phone=phone, doctor_id=data["doctor_id"],
                date=data["date"], time=data["time"], source="whatsapp",
            )
        except ClinicError as exc:
            if exc.status_code == 409:
                doc = next((d for d in doctors if d.id == data["doctor_id"]), None)
                state["step"] = "time"
                state["data"].pop("time", None)
                if doc:
                    reply, cards = _slots_reply(db, doc, data["date"])
                    return ("Sorry, that slot was just taken. Pick another one:\n" + reply, cards,
                            [s["time"] for s in cards[0]["payload"]["slots"] if s["available"]][:4] if cards else [])
            state["misses"] += 1
            return f"{exc.detail} Could you re-check that?", [], []
        state["patient_name"], state["phone"] = appt.patient.name, phone
        state.update(_reset())
        state["phone"] = phone  # remember for "my appointments"
        return _booking_done(db, appt)

    state.update(_reset())
    return "Let's start fresh - type *book appointment*.", [], MENU_QUICK


def _flow_cancel(db: Session, state: dict, low: str, raw: str) -> tuple[str, list, list]:
    ref = REF_RE.search(raw.upper())
    if not ref:
        state["misses"] += 1
        if state["misses"] >= 3:
            state.update(_reset())
            return "No problem. You can find your Booking ID in the confirmation message. Type *menu* to start over.", [], MENU_QUICK
        return (
            "Sure, I can cancel that. What's the Booking ID? (it looks like *NC-4F9K2Q*; "
            "it's in your confirmation message)",
            [], [],
        )
    try:
        appt = clinic.cancel_appointment(db, ref[0])
    except ClinicError as exc:
        if exc.status_code == 404:
            state["misses"] += 1
            return f"{exc.detail} Could you double-check the Booking ID?", [], []
        state.update(_reset())
        return exc.detail, [], MENU_QUICK
    state.update(_reset())
    return (
        f"Your appointment {appt.booking_ref} with {appt.doctor.name} on "
        f"{clinic.human_date(appt.date)} at {clinic.human_time(appt.time)} has been cancelled. "
        "The slot is free again. Anything else?",
        [],
        ["Book appointment", "Menu"],
    )


def _flow_reschedule(db: Session, state: dict, low: str, raw: str) -> tuple[str, list, list]:
    data = state["data"]
    step = state["step"]

    if step == "ref":
        ref = REF_RE.search(raw.upper())
        if not ref and state.get("phone"):
            appt = _latest_confirmed(db, state["phone"])
            if appt:
                ref = appt.booking_ref
        if not ref:
            state["misses"] += 1
            if state["misses"] >= 3:
                state.update(_reset())
                return "No worries - the Booking ID is in your confirmation message. Type *menu* to start over.", [], MENU_QUICK
            return "What's the Booking ID on the appointment you'd like to move? (e.g. NC-4F9K2Q)", [], []
        try:
            appt = clinic.get_appointment_by_ref(db, ref[0])
        except ClinicError as exc:
            state["misses"] += 1
            return f"{exc.detail} Please re-check the Booking ID.", [], []
        if appt.status != "confirmed":
            state.update(_reset())
            return f"Booking {appt.booking_ref} is {appt.status}, so it can't be rescheduled. Book a new slot instead?", [], ["Book appointment", "Menu"]
        data["ref"] = appt.booking_ref
        state["step"] = "date"
        return (
            f"Found it: {appt.doctor.name}, {clinic.human_date(appt.date)} at "
            f"{clinic.human_time(appt.time)}. Which new date?",
            [], ["Today", "Tomorrow", "Day after"],
        )

    if step == "date":
        date = _parse_date(raw, clinic.clinic_now())
        if not date:
            state["misses"] += 1
            return "I didn't catch the date. Try *today*, *tomorrow* or like *25/06*.", [], ["Today", "Tomorrow"]
        try:
            appt = clinic.get_appointment_by_ref(db, data["ref"])
        except ClinicError as exc:
            state.update(_reset())
            return exc.detail, [], MENU_QUICK
        reply, cards = _slots_reply(db, appt.doctor, date)
        if not cards:
            state["misses"] += 1
            return reply, cards, ["Today", "Tomorrow"]
        data["date"] = date
        state["step"] = "time"
        return reply, cards, [s["time"] for s in cards[0]["payload"]["slots"] if s["available"]][:4]

    if step == "time":
        time = _parse_time(raw)
        if not time:
            reply, cards = _slots_reply(db, clinic.get_appointment_by_ref(db, data["ref"]).doctor, data["date"])
            return "Pick one of the available slots please:\n" + reply, cards, []
        try:
            appt = clinic.reschedule_appointment(db, data["ref"], data["date"], time)
        except ClinicError as exc:
            if exc.status_code == 409:
                state["step"] = "time"
                appt = clinic.get_appointment_by_ref(db, data["ref"])
                reply, cards = _slots_reply(db, appt.doctor, data["date"])
                return "That slot was just taken. Pick another:\n" + reply, cards, []
            state["misses"] += 1
            return f"{exc.detail}", [], []
        state.update(_reset())
        return (
            f"Updated! {appt.booking_ref} is now {appt.doctor.name} on "
            f"{clinic.human_date(appt.date)} at {clinic.human_time(appt.time)}. "
            "A confirmation has been sent to your WhatsApp (demo log). Anything else?",
            [{"type": "booking", "payload": {"appointment": _appt_payload(appt)}}],
            ["My appointments", "Menu"],
        )

    state.update(_reset())
    return "Let's start fresh - type *reschedule*.", [], MENU_QUICK


def _latest_confirmed(db: Session, phone: str) -> ent.Appointment | None:
    return db.scalars(
        select(ent.Appointment)
        .where(ent.Appointment.patient.has(phone=phone), ent.Appointment.status == "confirmed")
        .order_by(ent.Appointment.created_at.desc())
        .limit(1)
    ).first()


def _flow_payment(db: Session, state: dict, low: str, raw: str) -> tuple[str, list, list]:
    ref = REF_RE.search(raw.upper())
    if not ref and state.get("phone"):
        appt = _latest_confirmed(db, state["phone"])
        if appt:
            ref = appt.booking_ref  # convenience: pay for the appointment just booked
    if not ref:
        state["misses"] += 1
        if state["misses"] >= 3:
            state.update(_reset())
            return "No problem - type *menu* to see everything I can do.", [], MENU_QUICK
        return "Sure! Which appointment is the payment for? Share the Booking ID (e.g. NC-4F9K2Q).", [], []
    try:
        appt = clinic.get_appointment_by_ref(db, ref[0])
    except ClinicError as exc:
        state["misses"] += 1
        return f"{exc.detail} Please re-check the Booking ID.", [], []
    state.update(_reset())
    payload = _payment_payload(db, appt)
    reply = (
        f"Consultation fee for {appt.doctor.name} ({clinic.human_date(appt.date)} "
        f"{clinic.human_time(appt.time)}): *Rs.{payload['amount']:.0f}*.\n"
        f"Payment reference: {payload['reference']}.\n\n"
        "DEMO - NO REAL PAYMENT. Tap *Pay consultation fee* to open the simulated payment screen."
    )
    return reply, [{"type": "payment", "payload": payload}], ["Pay consultation fee", "My appointments", "Menu"]


def _flow_availability(db: Session, state: dict, low: str, raw: str) -> tuple[str, list, list]:
    data = state["data"]
    step = state["step"]
    doctors = db.scalars(
        select(ent.Doctor).where(ent.Doctor.is_active.is_(True)).order_by(ent.Doctor.name)
    ).all()

    if step == "doctor":
        doc = _parse_doctor(raw, doctors)
        if not doc:
            state["misses"] += 1
            if state["misses"] >= 3:
                state.update(_reset())
                return "Type *availability* anytime to check slots.", [], MENU_QUICK
            reply, cards = _doctors_card(db)
            return "Which doctor's availability? Tap or type a name:\n" + reply, cards, ["1", "2", "3", "4"]
        state["step"] = "date"
        data["doctor_id"] = doc.id
        return f"{doc.name} - which day? Say *today*, *tomorrow* or a date like *25/06*.", [], ["Today", "Tomorrow"]

    if step == "date":
        date = _parse_date(raw, clinic.clinic_now())
        doc = next((d for d in doctors if d.id == data.get("doctor_id")), None)
        if not doc:
            state.update(_reset())
            return "Let's start again - type *availability*.", [], MENU_QUICK
        if not date:
            state["misses"] += 1
            return "I didn't catch the date. Try *today*, *tomorrow* or like *25/06*.", [], ["Today", "Tomorrow"]
        state.update(_reset())
        reply, cards = _slots_reply(db, doc, date)
        return reply, cards, ["Book appointment", "Consultation fees"]

    state.update(_reset())
    return "Type *availability* to check doctor slots.", [], MENU_QUICK


def _flow_appointments_by_phone(db: Session, state: dict, low: str, raw: str) -> tuple[str, list, list]:
    phone = _parse_phone(raw)
    if not phone:
        state["misses"] += 1
        if state["misses"] >= 3:
            state.update(_reset())
            return "No problem - type *menu* to see everything I can do.", [], MENU_QUICK
        return "Please share the mobile number the booking was made with.", [], []
    state.update(_reset())
    state["phone"] = phone
    reply, cards = _my_appointments_reply(db, phone)
    return reply, cards, ["Book appointment", "Reschedule", "Cancel appointment", "Menu"]


# ------------------------------------------------------------------- router
def _detect_intent(db: Session, low: str, raw: str) -> str:
    if re.match(r"^(hi|hello|hey|namaste|namaskar|good\s*(morning|afternoon|evening))\b", low):
        return "greeting"
    if _has(low, "cancel", "cancellation") and ("appointment" in low or "booking" in low or low.startswith("cancel")):
        return "cancel"
    if _has(low, "reschedule", "reschdule", "postpone", r"change .*(time|slot|date)"):
        return "reschedule"
    if _has(low, r"my (appointments?|bookings?)\b", r"appointment status", r"booking status", r"upcoming"):
        return "my_appointments"
    if _has(low, "book", "appointment", "schedule a", "confirm a", r"want to (see|visit|consult)"):
        return "book"
    if _has(low, "available", "availability", "slot", "free time"):
        return "availability"
    if _has(low, "fee", "fees", "price", "cost", "charges", "charge", "how much"):
        return "fees"
    if _has(low, "pay", "payment", "upi", "gpay", "phonepe", "paytm", "bill"):
        return "payment"
    if _has(low, "human", "agent", "person", "executive", "representative", "front desk", r"talk to (someone|staff|a person)", "call me", "speak to"):
        return "human"
    return "faq"


def _answer_faq(db: Session, session: ent.ChatSession, raw: str, low: str) -> tuple[str, list, list]:
    ans = _faq_answer(db, low)
    if ans:
        return ans, [], ["Book appointment", "Doctor availability", "Talk to staff"]
    # No FAQ and no intent matched: never guess. Queue it for the front desk and say so plainly.
    clinic.create_handoff(
        db, session_id=session.id, message=raw, kind="unanswered",
        patient_name=session.patient_name, phone=session.phone,
    )
    return (
        "I don't have a reliable answer to that, so I've passed your question to our front desk. "
        f"They reply during desk hours ({FRONT_DESK_HOURS}); for anything urgent please call "
        f"{CLINIC_PHONE}.\n\nIn the meantime I can help with appointments, fees, timings, "
        "availability and payments.",
        [{"type": "handoff", "payload": {"phone": CLINIC_PHONE, "hours": FRONT_DESK_HOURS,
                                         "address": CLINIC_ADDRESS, "queued": True}}],
        MENU_QUICK,
    )


def handle_message(db: Session, session: ent.ChatSession, message: str) -> tuple[str, list, list, str]:
    raw = message.strip()
    low = raw.lower()
    state = json.loads(session.state or "{}") or _reset()
    for key in ("flow", "step", "data", "misses"):
        state.setdefault(key, _reset()[key])
    engine = "rules"

    try:
        # Escape hatch works from any state.
        if low in ESCAPES:
            # Persisted below like every other branch (an early return here used to skip
            # state saving - and returned the wrong tuple size, crashing the endpoint).
            state.update(_reset())
            reply, cards, quick = "Okay, cleared. " + GREETING, [], MENU_QUICK
        elif state["flow"] == "booking":
            reply, cards, quick = _flow_booking(db, state, low, raw)
        elif state["flow"] == "cancel":
            reply, cards, quick = _flow_cancel(db, state, low, raw)
        elif state["flow"] == "reschedule":
            reply, cards, quick = _flow_reschedule(db, state, low, raw)
        elif state["flow"] == "payment":
            reply, cards, quick = _flow_payment(db, state, low, raw)
        elif state["flow"] == "availability":
            reply, cards, quick = _flow_availability(db, state, low, raw)
        elif state["flow"] == "appointments_by_phone":
            reply, cards, quick = _flow_appointments_by_phone(db, state, low, raw)
        else:
            intent = _detect_intent(db, low, raw)
            if intent == "faq":
                ollama_label = classify_intent(raw)
                if ollama_label and ollama_label != "faq":
                    intent = ollama_label
                    engine = f"ollama:{ollama_status()['model']}"
            if intent == "greeting":
                reply, cards, quick = GREETING, [], MENU_QUICK
            elif intent == "book":
                reply, cards, quick = _start_booking(db, state)
            elif intent == "cancel":
                state.update({"flow": "cancel", "step": "ref", "data": {}, "misses": 0})
                reply, cards, quick = _flow_cancel(db, state, low, raw)
            elif intent == "reschedule":
                state.update({"flow": "reschedule", "step": "ref", "data": {}, "misses": 0})
                reply, cards, quick = _flow_reschedule(db, state, low, raw)
            elif intent == "availability":
                state.update({"flow": "availability", "step": "doctor", "data": {}, "misses": 0})
                reply, cards, quick = _flow_availability(db, state, low, raw)
            elif intent == "payment":
                state.update({"flow": "payment", "step": "ref", "data": {}, "misses": 0})
                reply, cards, quick = _flow_payment(db, state, low, raw)
            elif intent == "my_appointments":
                phone_known = state.get("phone")
                if phone_known:
                    state.update(_reset())
                    state["phone"] = phone_known
                    reply, cards = _my_appointments_reply(db, phone_known)
                    quick = ["Book appointment", "Reschedule", "Cancel appointment", "Menu"]
                else:
                    state.update({"flow": "appointments_by_phone", "step": "phone", "data": {}, "misses": 0})
                    reply, cards, quick = _flow_appointments_by_phone(db, state, low, raw)
            elif intent == "fees":
                doctors = db.scalars(
                    select(ent.Doctor).where(ent.Doctor.is_active.is_(True)).order_by(ent.Doctor.name)
                ).all()
                lines = "\n".join(
                    f"- *{d.name}* ({d.specialty}): Rs.{d.consultation_fee:.0f}" for d in doctors
                )
                services = db.scalars(select(ent.Service)).all()
                svc_lines = "\n".join(
                    f"- {s.name}: Rs.{s.price:.0f} ({s.duration_mins} min)" for s in services
                )
                reply = f"Consultation fees:\n{lines}\n\nOther services:\n{svc_lines}\n\nAll-inclusive, pay at the clinic or via the demo payment screen."
                cards, quick = [], ["Book appointment", "Menu"]
            elif intent == "human":
                clinic.create_handoff(
                    db, session_id=session.id, message=raw, kind="requested",
                    patient_name=session.patient_name, phone=session.phone,
                )
                reply = (
                    "Of course - I've added your request to the NovaCare front-desk queue.\n\n"
                    f"The desk is staffed {FRONT_DESK_HOURS}; a team member will follow up "
                    f"during those hours. For anything urgent, please call {CLINIC_PHONE}.\n"
                    "(Demo: the request is stored in the dashboard - no real message is sent.)"
                )
                cards = [{"type": "handoff", "payload": {"phone": CLINIC_PHONE, "hours": FRONT_DESK_HOURS,
                                                         "address": CLINIC_ADDRESS, "queued": True}}]
                quick = ["Book appointment", "Menu"]
            else:
                reply, cards, quick = _answer_faq(db, session, raw, low)
    except ClinicError as exc:
        state.setdefault("data", {})
        reply, cards, quick = exc.detail, [], MENU_QUICK

    # persist state + any identity learned (so later handoffs tell staff who is asking)
    session.patient_name = state.get("patient_name") or session.patient_name
    session.phone = state.get("phone") or session.phone
    session.state = json.dumps(state)
    db.add(session)
    db.commit()
    return reply, cards, quick, engine
