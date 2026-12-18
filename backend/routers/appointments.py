"""Appointment endpoints: public booking / lookup / cancel / reschedule, plus
read+manage endpoints for the admin dashboard. All business rules live in
lib.clinic so the chatbot and the dashboard behave identically."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from lib import clinic
from lib.clinic import ClinicError
from lib.database import get_db
from models import entities as ent
from models.schemas import (
    AppointmentCreate,
    AppointmentDetail,
    AppointmentOut,
    AppointmentStatusUpdate,
    RescheduleCreate,
)
from routers.auth import current_admin

router = APIRouter(tags=["appointments"])


def to_out(appt: ent.Appointment) -> AppointmentOut:
    pay = appt.payment
    return AppointmentOut(
        id=appt.id,
        booking_ref=appt.booking_ref,
        patient_id=appt.patient_id,
        patient_name=appt.patient.name,
        phone=appt.patient.phone,
        doctor_id=appt.doctor_id,
        doctor_name=appt.doctor.name,
        specialty=appt.doctor.specialty,
        date=appt.date,
        time=appt.time,
        status=appt.status,
        fee=appt.fee,
        source=appt.source,
        created_at=appt.created_at,
        payment={
            "id": pay.id, "appointment_id": pay.appointment_id, "amount": pay.amount,
            "status": pay.status, "reference": pay.reference, "method": pay.method,
            "created_at": pay.created_at, "paid_at": pay.paid_at,
        } if pay else None,
    )


def to_detail(appt: ent.Appointment) -> AppointmentDetail:
    base = to_out(appt)
    return AppointmentDetail(
        **base.model_dump(),
        events=[
            {"id": e.id, "event": e.event, "detail": e.detail, "created_at": e.created_at}
            for e in appt.events
        ],
    )


@router.post("/appointments", response_model=AppointmentDetail, status_code=201)
def create_appointment(body: AppointmentCreate, db: Session = Depends(get_db)):
    try:
        appt = clinic.book_appointment(
            db,
            patient_name=body.patient_name,
            phone=body.phone,
            doctor_id=body.doctor_id,
            date=body.date,
            time=body.time,
            service_id=body.service_id,
            source=body.source if body.source in {"whatsapp", "web", "api"} else "api",
        )
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return to_detail(appt)


@router.get("/appointments/{ref}", response_model=AppointmentDetail)
def get_appointment(ref: str, db: Session = Depends(get_db)):
    try:
        appt = clinic.get_appointment_by_ref(db, ref)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return to_detail(appt)


@router.post("/appointments/{ref}/cancel", response_model=AppointmentDetail)
def cancel(ref: str, db: Session = Depends(get_db)):
    try:
        appt = clinic.cancel_appointment(db, ref)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return to_detail(appt)


@router.post("/appointments/{ref}/reschedule", response_model=AppointmentDetail)
def reschedule(ref: str, body: RescheduleCreate, db: Session = Depends(get_db)):
    try:
        appt = clinic.reschedule_appointment(db, ref, body.date, body.time)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return to_detail(appt)


# --------------------------------------------------------------------------
# Admin-side reads and management (cookie session required)
# --------------------------------------------------------------------------

@router.get("/admin/appointments", response_model=list[AppointmentOut])
def admin_appointments(
    status: str | None = None,
    doctor_id: str | None = None,
    date: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    q: str | None = None,
    user: ent.AdminUser = Depends(current_admin),
    db: Session = Depends(get_db),
):
    stmt = select(ent.Appointment).order_by(ent.Appointment.date.desc(), ent.Appointment.time.desc())
    if status and status != "all":
        stmt = stmt.where(ent.Appointment.status == status)
    if doctor_id and doctor_id != "all":
        stmt = stmt.where(ent.Appointment.doctor_id == doctor_id)
    if date:
        stmt = stmt.where(ent.Appointment.date == date)
    if date_from:
        stmt = stmt.where(ent.Appointment.date >= date_from)
    if date_to:
        stmt = stmt.where(ent.Appointment.date <= date_to)
    rows = db.scalars(stmt).all()
    if q:
        needle = q.lower().strip()
        rows = [
            r for r in rows
            if needle in r.patient.name.lower()
            or needle in r.patient.phone
            or needle in r.booking_ref.lower()
            or needle in r.doctor.name.lower()
        ]
    return [to_out(r) for r in rows]


@router.patch("/admin/appointments/{appt_id}/status", response_model=AppointmentDetail)
def admin_set_status(
    appt_id: str,
    body: AppointmentStatusUpdate,
    user: ent.AdminUser = Depends(current_admin),
    db: Session = Depends(get_db),
):
    appt = db.get(ent.Appointment, appt_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    try:
        appt = clinic.set_appointment_status(db, appt, body.status)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return to_detail(appt)
