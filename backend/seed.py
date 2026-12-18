"""Seed / reset the ClinicFlow demo database (fictional data only).

Usage:
    cd /app/backend && python seed.py            # first-run seed (idempotent)
    cd /app/backend && python seed.py --reset    # wipe + reseed for a fresh demo

The server also seeds automatically on first boot (see server.py lifespan).
All patient data is FICTIONAL. The admin login is a demo credential, shown on
the login screen.
"""

import argparse
import random
import sys
from datetime import datetime, timedelta

from passlib.hash import pbkdf2_sha256
from sqlalchemy import select
from sqlalchemy.orm import Session

from lib import clinic as cl
from lib.database import SessionLocal, init_db
from models import entities as ent

DEMO_EMAIL = "admin@novacare.in"
DEMO_PASSWORD = "nova1234"

DOCTORS = [
    {
        "name": "Dr. Rajesh Sharma", "specialty": "General Physician",
        "qualification": "MD (Internal Medicine), 14 yrs exp",
        "consultation_fee": 600.0,
        "avatar_url": "https://images.unsplash.com/photo-1758691463582-11aea602cd4a?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2NzV8MHwxfHNlYXJjaHw0fHxkb2N0b3IlMjBtZWRpY2FsJTIwcG9ydHJhaXR8ZW58MHx8fHwxNzk3NTY0OTUxfDA&ixlib=rb-4.1.0&q=85",
        "bio": "Family medicine, diabetes and hypertension management.",
        "schedules": [(0, "09:00", "13:00"), (0, "16:00", "19:00"), (1, "09:00", "13:00"), (1, "16:00", "19:00"),
                      (2, "09:00", "13:00"), (2, "16:00", "19:00"), (3, "09:00", "13:00"), (3, "16:00", "19:00"),
                      (4, "09:00", "13:00"), (4, "16:00", "19:00"), (5, "10:00", "14:00")],
    },
    {
        "name": "Dr. Priya Deshmukh", "specialty": "Pediatrician",
        "qualification": "MD (Pediatrics), 9 yrs exp",
        "consultation_fee": 750.0,
        "avatar_url": "https://images.unsplash.com/photo-1659353888906-adb3e0041693?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2NzV8MHwxfHNlYXJjaHwyfHxkb2N0b3IlMjBtZWRpY2FsJTIwcG9ydHJhaXR8ZW58MHx8fHwxNzk3NTY0OTUxfDA&ixlib=rb-4.1.0&q=85",
        "bio": "Child health, vaccinations and growth monitoring.",
        "schedules": [(0, "10:00", "13:00"), (0, "17:00", "20:00"), (1, "10:00", "13:00"), (1, "17:00", "20:00"),
                      (2, "10:00", "13:00"), (2, "17:00", "20:00"), (3, "10:00", "13:00"), (3, "17:00", "20:00"),
                      (4, "10:00", "13:00"), (4, "17:00", "20:00"), (5, "10:00", "13:00")],
    },
    {
        "name": "Dr. Amit Verma", "specialty": "Orthopedic Surgeon",
        "qualification": "MS (Orthopedics), 12 yrs exp",
        "consultation_fee": 900.0,
        "avatar_url": "https://images.unsplash.com/photo-1637059824899-a441006a6875?crop=entropy&cs=srgb&fm=jpg&ixid=M3w3NTY2NzV8MHwxfHNlYXJjaHwzfHxkb2N0b3IlMjBtZWRpY2FsJTIwcG9ydHJhaXR8ZW58MHx8fHwxNzk3NTY0OTUxfDA&ixlib=rb-4.1.0&q=85",
        "bio": "Joint pain, sports injuries and fracture care.",
        "schedules": [(0, "09:00", "12:30"), (0, "15:00", "18:00"), (1, "09:00", "12:30"), (1, "15:00", "18:00"),
                      (2, "09:00", "12:30"), (2, "15:00", "18:00"), (3, "09:00", "12:30"), (3, "15:00", "18:00"),
                      (4, "09:00", "12:30"), (5, "10:00", "13:00")],
    },
    {
        "name": "Dr. Ananya Roy", "specialty": "Dermatologist",
        "qualification": "MD (Dermatology), 8 yrs exp",
        "consultation_fee": 800.0,
        "avatar_url": "https://images.pexels.com/photos/32115905/pexels-photo-32115905.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940",
        "bio": "Skin, hair and cosmetic dermatology.",
        "schedules": [(1, "11:00", "14:00"), (1, "16:00", "19:00"), (2, "11:00", "14:00"), (2, "16:00", "19:00"),
                      (3, "11:00", "14:00"), (3, "16:00", "19:00"), (4, "11:00", "14:00"), (4, "16:00", "19:00"),
                      (5, "11:00", "15:00")],
    },
]

SERVICES = [
    ("General Consultation", " consultation with a general physician", 600.0, 30),
    ("Pediatric Consultation", "Child health check and vaccination advice", 750.0, 30),
    ("Dermatology Consultation", "Skin, hair and nail consultation", 800.0, 30),
    ("Orthopedic Consultation", "Bone, joint and muscle consultation", 900.0, 30),
    ("Full Body Health Check-up", "Blood panel, vitals and physician review", 2500.0, 90),
]

FAQS = [
    ("What are the clinic timings?", "We are open Monday to Saturday, 9:00 AM to 8:00 PM. The lab opens at 8:00 AM. We are closed on Sundays.",
     "timing,timings,hours,open,close,when,sunday,working", "timings"),
    ("Where is the clinic located? Is parking available?", "We are at 12 Wellness Avenue, HSR Layout, Bengaluru 560102. Free basement parking is available for patients.",
     "location,address,where,parking,reach,directions,landmark", "location"),
    ("Do you accept health insurance?", "We support cashless treatment with major insurers (Star, HDFC Ergo, ICICI Lombard, Niva Bupa). Bring your policy card and a photo ID; the front desk pre-authorises for you.",
     "insurance,cashless,claim,policy,tpa,cover", "insurance"),
    ("Are lab tests done at the clinic?", "Yes - NABL-accredited lab on site. Blood tests, X-ray, ECG and ultrasound. Reports for morning tests are ready by 6 PM the same day on WhatsApp.",
     "lab,laboratory,blood,test,x-ray,xray,ecg,ultrasound,scan,report,reports", "lab"),
    ("What payment methods do you accept?", "Cash, UPI, cards and insurance. In this demo, payments are SIMULATED - no real money moves.",
     "payment,pay,payment method,cash,upi,card,bill,receipt", "payments"),
    ("Do you handle emergencies?", "For life-threatening emergencies call 108 or go to the nearest hospital. We handle walk-in urgent cases during clinic hours; call +91 80 4567 8900 ahead so we can prepare.",
     "emergency,urgent,ambulance,108,serious,accident", "emergency"),
    ("Can I get a doctor's certificate or medical report?", "Yes, our doctors issue fitness and sickness certificates during consultation. Ask at the desk.",
     "certificate,certificates,report,medical fitness,sick leave", "documents"),
    ("Do you do home visits or teleconsultation?", "Teleconsultation is available for follow-ups (Rs.500). Home visits only for registered patients within 5 km, Mon-Sat mornings.",
     "home visit,teleconsultation,video call,online,home", "services"),
]

# Fictional patients: (name, phone)
PATIENTS = [
    ("Anita Rao", "+919845012345"),
    ("Suresh Iyer", "+919845076543"),
    ("Meera Nair", "+919845034567"),
    ("Vikram Singh", "+919845090123"),
    ("Kavita Joshi", "+919845056789"),
    ("Rahul Menon", "+919845023456"),
]


def ensure_seed_data(reset: bool = False) -> None:
    """Idempotent seed. With reset=True it drops all ClinicFlow tables first."""
    init_db()
    db = SessionLocal()
    try:
        if reset:
            _wipe(db)
        _seed(db)
    finally:
        db.close()


def _wipe(db: Session) -> None:
    for model in (
        ent.AppointmentEvent, ent.Notification, ent.Payment, ent.Appointment,
        ent.ChatSession, ent.HandoffRequest, ent.DoctorSchedule, ent.Patient, ent.Doctor,
        ent.Service, ent.Faq, ent.AdminUser,
    ):
        db.query(model).delete()
    db.commit()
    print("[seed] all tables wiped")


def _seed(db: Session) -> None:
    # --- admin (always ensured) -------------------------------------------
    admin = db.scalars(select(ent.AdminUser).where(ent.AdminUser.email == DEMO_EMAIL)).first()
    if not admin:
        db.add(ent.AdminUser(
            email=DEMO_EMAIL, name="Front Desk (Demo)",
            password_hash=pbkdf2_sha256.hash(DEMO_PASSWORD),
        ))

    # --- doctors ------------------------------------------------------------
    if not db.scalars(select(ent.Doctor)).first():
        for spec in DOCTORS:
            doc = ent.Doctor(
                name=spec["name"], specialty=spec["specialty"], qualification=spec["qualification"],
                consultation_fee=spec["consultation_fee"], avatar_url=spec["avatar_url"],
                bio=spec["bio"], is_active=True,
            )
            db.add(doc)
            db.flush()
            for weekday, start, end in spec["schedules"]:
                db.add(ent.DoctorSchedule(doctor_id=doc.id, weekday=weekday, start_time=start, end_time=end))

    # --- services / faqs ------------------------------------------------------
    if not db.scalars(select(ent.Service)).first():
        for name, desc, price, dur in SERVICES:
            db.add(ent.Service(name=name.strip(), description=desc.strip(), price=price, duration_mins=dur))
    if not db.scalars(select(ent.Faq)).first():
        for q, a, kws, cat in FAQS:
            db.add(ent.Faq(question=q, answer=a, keywords=kws, category=cat))

    db.commit()

    # --- demo appointments ----------------------------------------------------
    if db.scalars(select(ent.Appointment)).first():
        print("[seed] appointments already present - skipping (use --reset to reseed)")
        _print_credentials()
        return

    doctors = {d.specialty: d for d in db.scalars(select(ent.Doctor))}
    today = datetime.strptime(cl.today(), "%Y-%m-%d").date()

    # (patient_idx, specialty, day_offset, time, status, payment_status, source)
    plan = [
        (0, "General Physician", 0, "10:00", "confirmed", "paid", "whatsapp"),
        (1, "Pediatrician", 0, "11:30", "confirmed", "pending", "whatsapp"),
        (2, "Dermatologist", 0, "17:00", "confirmed", "pending", "whatsapp"),
        (3, "Orthopedic Surgeon", 0, "16:00", "confirmed", "paid", "web"),
        (4, "General Physician", 0, "09:00", "cancelled", "pending", "whatsapp"),
        (5, "General Physician", -1, "10:30", "completed", "paid", "whatsapp"),
        (1, "General Physician", -2, "12:00", "completed", "paid", "web"),
        (0, "Pediatrician", 1, "10:30", "confirmed", "pending", "whatsapp"),
        (2, "Orthopedic Surgeon", 2, "15:30", "confirmed", "pending", "whatsapp"),
        (3, "General Physician", 3, "17:30", "confirmed", "pending", "web"),
    ]

    def appt_date(offset: int) -> str:
        return (today + timedelta(days=offset)).isoformat()

    for p_idx, specialty, offset, time, status, pay_status, source in plan:
        doc = doctors[specialty]
        # skip if the clinic is closed that weekday (doctor has no schedule)
        date_str = appt_date(offset)
        if not cl.day_slots(db, doc, date_str):
            continue
        name, phone = PATIENTS[p_idx]
        patient = db.scalars(select(ent.Patient).where(ent.Patient.phone == phone)).first()
        if not patient:
            patient = ent.Patient(name=name, phone=phone)
            db.add(patient)
            db.flush()
        appt = ent.Appointment(
            booking_ref=cl.unique_booking_ref(db),
            patient_id=patient.id, doctor_id=doc.id, date=date_str, time=time,
            status=status, fee=doc.consultation_fee, source=source,
        )
        db.add(appt)
        db.flush()
        pay = ent.Payment(
            appointment_id=appt.id, amount=appt.fee,
            reference=cl.unique_payment_ref(db),
            status=pay_status if status != "cancelled" else "pending",
        )
        if pay_status == "paid" and status != "cancelled":
            pay.paid_at = ent.utc_now()
        db.add(pay)
        db.add(ent.AppointmentEvent(
            appointment_id=appt.id, event="booked",
            detail=f"Booked via {source} for {cl.human_date(date_str)} {cl.human_time(time)}",
        ))
        if status == "cancelled":
            db.add(ent.AppointmentEvent(appointment_id=appt.id, event="cancelled", detail="Cancelled by patient (demo history)"))
        if status == "completed":
            db.add(ent.AppointmentEvent(appointment_id=appt.id, event="completed", detail="Consultation completed"))
        if pay_status == "paid" and status != "cancelled":
            db.add(ent.AppointmentEvent(appointment_id=appt.id, event="payment_paid", detail=f"Simulated payment {pay.reference} marked paid (demo)"))

    # --- notification history -------------------------------------------------
    appts = db.scalars(select(ent.Appointment)).all()
    for appt in appts[:6]:
        db.add(ent.Notification(
            appointment_id=appt.id, patient_name=appt.patient.name, phone=appt.patient.phone,
            type="booking_confirmation",
            message=f"Hi {appt.patient.name}, your appointment with {appt.doctor.name} on "
                    f"{appt.date} {appt.time} is CONFIRMED (Booking ID: {appt.booking_ref}).",
            status="logged - not sent",
        ))
    # --- front-desk queue (fictional): one open, one resolved ------------------------
    if not db.scalars(select(ent.HandoffRequest)).first():
        db.add(ent.HandoffRequest(
            session_id="demo-seed-1", patient_name="Meera Nair", phone="+919845034567", kind="unanswered",
            message="Can I bring my father's old X-ray films for the orthopedic review?",
        ))
        db.add(ent.HandoffRequest(
            session_id="demo-seed-2", patient_name="Rahul Menon", phone="+919845023456", kind="requested",
            message="I would like to speak to someone about moving my family's appointments.",
            status="resolved", resolution_note="Called back and moved both bookings.",
            resolved_by=DEMO_EMAIL, resolved_at=ent.utc_now(),
        ))
    db.commit()
    count = len(db.scalars(select(ent.Appointment)).all())
    print(f"[seed] demo data ready: {count} appointments, {len(DOCTORS)} doctors, {len(FAQS)} FAQs")
    _print_credentials()


def _print_credentials() -> None:
    print(f"[seed] admin demo login -> email: {DEMO_EMAIL} | password: {DEMO_PASSWORD}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed or reset the ClinicFlow demo database.")
    parser.add_argument("--reset", action="store_true", help="wipe all data and reseed")
    args = parser.parse_args()
    ensure_seed_data(reset=args.reset)
    sys.exit(0)
