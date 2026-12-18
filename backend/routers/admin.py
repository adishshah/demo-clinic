"""Admin dashboard endpoints: stats, patients, doctor management, payments,
notifications, reminder previews and demo reset. All require the staff cookie."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lib import clinic
from lib.clinic import ClinicError
from lib.database import get_db
from models import entities as ent
from models.schemas import (
    AdminFaqOut,
    AppointmentOut,
    DoctorCreate,
    DoctorOut,
    DoctorUpdate,
    FaqIn,
    HandoffOut,
    HandoffResolve,
    NotificationOut,
    PatientRow,
    ReminderDraft,
    StatsOut,
    WeekPoint,
)
from routers.appointments import to_out
from routers.auth import current_admin
from routers.clinic_public import doctor_out

import lib.clinic as cl

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(current_admin)])


# ---------------------------------------------------------------- stats
@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    today = cl.today()
    total = db.scalar(select(func.count()).select_from(ent.Appointment)) or 0
    confirmed = db.scalar(select(func.count()).select_from(ent.Appointment).where(ent.Appointment.status == "confirmed")) or 0
    cancelled = db.scalar(select(func.count()).select_from(ent.Appointment).where(ent.Appointment.status == "cancelled")) or 0
    completed = db.scalar(select(func.count()).select_from(ent.Appointment).where(ent.Appointment.status == "completed")) or 0
    today_appts = db.scalar(
        select(func.count()).select_from(ent.Appointment).where(
            ent.Appointment.date == today, ent.Appointment.status != "cancelled"
        )
    ) or 0
    # A cancelled booking owes nothing, so it must not inflate "pending payments".
    pending = db.scalars(
        select(ent.Payment).join(ent.Appointment).where(
            ent.Payment.status == "pending", ent.Appointment.status != "cancelled"
        )
    ).all()
    collected = db.scalar(
        select(func.coalesce(func.sum(ent.Payment.amount), 0.0)).where(ent.Payment.status == "paid")
    ) or 0.0

    week = []
    from datetime import datetime, timedelta

    start = datetime.strptime(today, "%Y-%m-%d").date() - timedelta(days=6)
    for i in range(7):
        d = start + timedelta(days=i)
        ds = d.isoformat()
        count = db.scalar(
            select(func.count()).select_from(ent.Appointment).where(
                ent.Appointment.date == ds, ent.Appointment.status != "cancelled"
            )
        ) or 0
        week.append(WeekPoint(date=ds, label=d.strftime("%a"), count=count))

    today_schedule = db.scalars(
        select(ent.Appointment)
        .where(ent.Appointment.date == today, ent.Appointment.status != "cancelled")
        .order_by(ent.Appointment.time)
    ).all()
    recent = db.scalars(select(ent.Notification).order_by(ent.Notification.created_at.desc()).limit(6)).all()

    return StatsOut(
        today_date=today,
        today_appointments=today_appts,
        total_appointments=total,
        confirmed_appointments=confirmed,
        cancelled_appointments=cancelled,
        completed_appointments=completed,
        pending_payments=len(pending),
        pending_amount=sum(p.amount for p in pending),
        open_handoffs=db.scalar(
            select(func.count()).select_from(ent.HandoffRequest).where(ent.HandoffRequest.status == "open")
        ) or 0,
        collected_amount=float(collected),
        patients=db.scalar(select(func.count()).select_from(ent.Patient)) or 0,
        active_doctors=db.scalar(select(func.count()).select_from(ent.Doctor).where(ent.Doctor.is_active.is_(True))) or 0,
        week_series=week,
        today_schedule=[to_out(a) for a in today_schedule],
        recent_notifications=[
            NotificationOut(
                id=n.id, appointment_id=n.appointment_id, patient_name=n.patient_name,
                phone=n.phone, type=n.type, message=n.message, channel=n.channel,
                status=n.status, created_at=n.created_at,
            )
            for n in recent
        ],
    )


# ---------------------------------------------------------------- patients
@router.get("/patients", response_model=list[PatientRow])
def patients(q: str | None = None, db: Session = Depends(get_db)):
    today = cl.today()
    rows = db.scalars(select(ent.Patient).order_by(ent.Patient.created_at.desc())).all()
    out = []
    for p in rows:
        appts = sorted(p.appointments, key=lambda a: (a.date, a.time))
        past = [a for a in appts if a.date < today or (a.date == today and a.status == "completed")]
        upcoming = [a for a in appts if a.date >= today and a.status == "confirmed"]
        last = past[-1].date if past else None
        nxt = upcoming[0].date if upcoming else None
        out.append(PatientRow(
            id=p.id, name=p.name, phone=p.phone, email=p.email, created_at=p.created_at,
            total_visits=len([a for a in appts if a.status != "cancelled"]),
            upcoming_visits=len(upcoming), last_visit=last, next_visit=nxt,
        ))
    if q:
        needle = q.lower().strip()
        out = [r for r in out if needle in r.name.lower() or needle in r.phone]
    return out


# ---------------------------------------------------------------- doctors
@router.get("/doctors", response_model=list[DoctorOut])
def all_doctors(db: Session = Depends(get_db)):
    return [doctor_out(d) for d in db.scalars(select(ent.Doctor).order_by(ent.Doctor.name))]


@router.post("/doctors", response_model=DoctorOut, status_code=201)
def create_doctor(body: DoctorCreate, db: Session = Depends(get_db)):
    doc = ent.Doctor(
        name=body.name.strip(), specialty=body.specialty.strip(),
        qualification=body.qualification, consultation_fee=body.consultation_fee,
        avatar_url=body.avatar_url, bio=body.bio, is_active=body.is_active,
    )
    for s in body.schedules:
        doc.schedules.append(ent.DoctorSchedule(weekday=s.weekday, start_time=s.start_time, end_time=s.end_time))
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doctor_out(doc)


@router.patch("/doctors/{doctor_id}", response_model=DoctorOut)
def update_doctor(doctor_id: str, body: DoctorUpdate, db: Session = Depends(get_db)):
    doc = db.get(ent.Doctor, doctor_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    for field in ("name", "specialty", "qualification", "consultation_fee", "avatar_url", "bio", "is_active"):
        val = getattr(body, field)
        if val is not None:
            setattr(doc, field, val)
    if body.schedules is not None:
        doc.schedules.clear()
        for s in body.schedules:
            doc.schedules.append(ent.DoctorSchedule(weekday=s.weekday, start_time=s.start_time, end_time=s.end_time))
    db.commit()
    db.refresh(doc)
    return doctor_out(doc)


# ---------------------------------------------------------------- notifications
@router.get("/notifications", response_model=list[NotificationOut])
def notifications(limit: int = 100, db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ent.Notification).order_by(ent.Notification.created_at.desc()).limit(min(limit, 300))
    ).all()
    return [
        NotificationOut(
            id=n.id, appointment_id=n.appointment_id, patient_name=n.patient_name,
            phone=n.phone, type=n.type, message=n.message, channel=n.channel,
            status=n.status, created_at=n.created_at,
        )
        for n in rows
    ]


@router.post("/notifications/reminders/preview", response_model=list[ReminderDraft])
def reminder_previews(db: Session = Depends(get_db)):
    """Draft tomorrow's reminder messages. Logged as previews - nothing is sent."""
    tomorrow = cl.tomorrow_iso()
    rows = db.scalars(
        select(ent.Appointment).where(
            ent.Appointment.date == tomorrow, ent.Appointment.status == "confirmed"
        )
    ).all()
    drafts = []
    for appt in rows:
        message = (
            f"Hi {appt.patient.name}, a reminder about your {cl.CLINIC_NAME} appointment with "
            f"{appt.doctor.name} TOMORROW {cl.human_date(appt.date)} at {cl.human_time(appt.time)} "
            f"(Booking ID: {appt.booking_ref}). Reply 1 to confirm, or use this chat to reschedule. - NovaCare desk"
        )
        existing = db.scalars(
            select(ent.Notification).where(
                ent.Notification.appointment_id == appt.id,
                ent.Notification.type == "reminder",
            )
        ).first()
        if not existing:
            cl.log_notification(db, appt, "reminder", message, status="preview (draft, not sent)")
            db.commit()
        drafts.append(ReminderDraft(
            appointment_ref=appt.booking_ref, patient_name=appt.patient.name,
            phone=appt.patient.phone, date=appt.date, time=appt.time, message=message,
        ))
    return drafts


# ---------------------------------------------------------------- FAQs
def _faq_clean(body: FaqIn) -> dict:
    kws = ",".join(k.strip().lower() for k in body.keywords.split(",") if k.strip())
    return {"question": body.question.strip(), "answer": body.answer.strip(),
            "keywords": kws, "category": body.category.strip().lower()}


@router.get("/faqs", response_model=list[AdminFaqOut])
def admin_faqs(db: Session = Depends(get_db)):
    return list(db.scalars(select(ent.Faq).order_by(ent.Faq.category, ent.Faq.question)))


@router.post("/faqs", response_model=AdminFaqOut, status_code=201)
def create_faq(body: FaqIn, db: Session = Depends(get_db)):
    row = ent.Faq(**_faq_clean(body))
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.put("/faqs/{faq_id}", response_model=AdminFaqOut)
def update_faq(faq_id: str, body: FaqIn, db: Session = Depends(get_db)):
    row = db.get(ent.Faq, faq_id)
    if not row:
        raise HTTPException(status_code=404, detail="FAQ not found.")
    for k, v in _faq_clean(body).items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/faqs/{faq_id}")
def delete_faq(faq_id: str, db: Session = Depends(get_db)):
    row = db.get(ent.Faq, faq_id)
    if not row:
        raise HTTPException(status_code=404, detail="FAQ not found.")
    db.delete(row)
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- human handoff
@router.get("/handoffs", response_model=list[HandoffOut])
def handoffs(status: str | None = None, db: Session = Depends(get_db)):
    stmt = select(ent.HandoffRequest).order_by(ent.HandoffRequest.created_at.desc())
    if status and status != "all":
        stmt = stmt.where(ent.HandoffRequest.status == status)
    return list(db.scalars(stmt))


@router.post("/handoffs/{handoff_id}/resolve", response_model=HandoffOut)
def resolve_handoff(
    handoff_id: str, body: HandoffResolve,
    user: ent.AdminUser = Depends(current_admin), db: Session = Depends(get_db),
):
    try:
        return cl.resolve_handoff(db, handoff_id, user.email, body.note)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)


# ---------------------------------------------------------------- demo reset
@router.post("/reset")
def reset_demo(db: Session = Depends(get_db)):
    """Wipes and reseeds the demo database - handy before a client presentation."""
    from seed import ensure_seed_data

    ensure_seed_data(reset=True)
    return {"ok": True, "message": "Demo data reset."}
