"""Payment endpoints - 100% SIMULATED (project plan, phase 7).

No gateway, no money, no keys. Every response carries an explicit demo notice so
nobody mistakes this for a live payment integration."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from lib import clinic
from lib.clinic import ClinicError
from lib.database import get_db
from models import entities as ent
from models.schemas import PaymentInstructions, PaymentOut, PaymentRow
from routers.appointments import to_detail, to_out
from routers.auth import current_admin

router = APIRouter(tags=["payments"])


def _instructions(db: Session, appt: ent.Appointment) -> PaymentInstructions:
    pay = clinic.ensure_pending_payment(db, appt)
    return PaymentInstructions(
        amount=pay.amount,
        reference=pay.reference,
        status=pay.status,
        upi_id="novacare@upi (DEMO)",
        payee=clinic.CLINIC_NAME,
        method=pay.method,
    )


def _row(pay: ent.Payment) -> PaymentRow:
    appt = pay.appointment
    return PaymentRow(
        id=pay.id,
        appointment_ref=appt.booking_ref,
        appointment_status=appt.status,
        patient_name=appt.patient.name,
        doctor_name=appt.doctor.name,
        date=appt.date,
        time=appt.time,
        amount=pay.amount,
        status=pay.status,
        reference=pay.reference,
        method=pay.method,
        created_at=pay.created_at,
        paid_at=pay.paid_at,
    )


@router.post("/payments/{ref}/initiate", response_model=PaymentInstructions)
def initiate(ref: str, db: Session = Depends(get_db)):
    """Patient opens the (simulated) payment screen for a booking."""
    try:
        appt = clinic.get_appointment_by_ref(db, ref)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return _instructions(db, appt)


@router.post("/payments/{ref}/simulate-success", response_model=PaymentOut)
def simulate_success(ref: str, db: Session = Depends(get_db)):
    """Demo button: flips the payment to 'paid' and logs the confirmation."""
    try:
        pay = clinic.simulate_payment_success(db, ref)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return PaymentOut(
        id=pay.id, appointment_id=pay.appointment_id, amount=pay.amount, status=pay.status,
        reference=pay.reference, method=pay.method, created_at=pay.created_at, paid_at=pay.paid_at,
    )


@router.get("/admin/payments", response_model=list[PaymentRow])
def admin_payments(
    status: str | None = None,
    q: str | None = None,
    user: ent.AdminUser = Depends(current_admin),
    db: Session = Depends(get_db),
):
    stmt = select(ent.Payment).order_by(ent.Payment.created_at.desc())
    rows = db.scalars(stmt).all()
    if status and status != "all":
        rows = [r for r in rows if r.status == status]
    if q:
        needle = q.lower().strip()
        rows = [
            r for r in rows
            if needle in r.appointment.patient.name.lower()
            or needle in r.appointment.patient.phone
            or needle in r.reference.lower()
            or needle in r.appointment.booking_ref.lower()
        ]
    return [_row(r) for r in rows]


@router.post("/admin/payments/{payment_id}/mark-paid", response_model=PaymentOut)
def mark_paid(
    payment_id: str,
    user: ent.AdminUser = Depends(current_admin),
    db: Session = Depends(get_db),
):
    pay = db.get(ent.Payment, payment_id)
    if not pay:
        raise HTTPException(status_code=404, detail="Payment not found.")
    try:
        pay = clinic.simulate_payment_success(db, pay.appointment.booking_ref)
    except ClinicError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return PaymentOut(
        id=pay.id, appointment_id=pay.appointment_id, amount=pay.amount, status=pay.status,
        reference=pay.reference, method=pay.method, created_at=pay.created_at, paid_at=pay.paid_at,
    )
