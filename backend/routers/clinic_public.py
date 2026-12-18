"""Public clinic-facing reads: doctors, doctor availability, services, FAQs,
and a small public summary for the landing page."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lib import clinic
from lib.database import get_db
from models import entities as ent
from models.schemas import (
    AvailabilityOut,
    DoctorOut,
    FaqOut,
    PublicSummary,
    ServiceOut,
)
from lib.ollama import ollama_status

router = APIRouter(tags=["clinic"])


def doctor_out(doc: ent.Doctor) -> DoctorOut:
    return DoctorOut(
        id=doc.id,
        name=doc.name,
        specialty=doc.specialty,
        qualification=doc.qualification,
        consultation_fee=doc.consultation_fee,
        avatar_url=doc.avatar_url,
        bio=doc.bio,
        is_active=doc.is_active,
        schedules=[
            {"id": s.id, "weekday": s.weekday, "start_time": s.start_time, "end_time": s.end_time}
            for s in doc.schedules
        ],
    )


@router.get("/doctors", response_model=list[DoctorOut])
def list_doctors(include_inactive: bool = False, db: Session = Depends(get_db)):
    stmt = select(ent.Doctor).order_by(ent.Doctor.name)
    if not include_inactive:
        stmt = stmt.where(ent.Doctor.is_active.is_(True))
    return [doctor_out(d) for d in db.scalars(stmt)]


@router.get("/doctors/{doctor_id}/availability", response_model=AvailabilityOut)
def doctor_availability(
    doctor_id: str,
    date: str = Query(default=None, description="YYYY-MM-DD, clinic-local"),
    db: Session = Depends(get_db),
):
    doc = db.get(ent.Doctor, doctor_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    date = date or clinic.today()
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="Date must be YYYY-MM-DD.")
    return AvailabilityOut(
        doctor_id=doc.id, doctor_name=doc.name, date=date,
        slots=[{"time": s["time"], "available": s["available"]} for s in clinic.slot_map(db, doc, date)],
    )


@router.get("/services", response_model=list[ServiceOut])
def list_services(db: Session = Depends(get_db)):
    return list(db.scalars(select(ent.Service).order_by(ent.Service.name)))


@router.get("/faqs", response_model=list[FaqOut])
def list_faqs(db: Session = Depends(get_db)):
    return list(db.scalars(select(ent.Faq).order_by(ent.Faq.category)))


@router.get("/clinic/summary", response_model=PublicSummary)
def public_summary(db: Session = Depends(get_db)):
    today = clinic.today()
    status = ollama_status()
    return PublicSummary(
        clinic_name=clinic.CLINIC_NAME,
        demo_mode=True,
        doctors=db.scalar(select(func.count()).select_from(ent.Doctor).where(ent.Doctor.is_active.is_(True))) or 0,
        services=db.scalar(select(func.count()).select_from(ent.Service)) or 0,
        today_appointments=db.scalar(
            select(func.count()).select_from(ent.Appointment).where(
                ent.Appointment.date == today, ent.Appointment.status != "cancelled"
            )
        ) or 0,
        ai_engine=f"ollama:{status['model']}" if status["available"] else "rule-based",
    )
