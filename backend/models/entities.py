"""SQLAlchemy entities — the ClinicFlow data model (project plan, phase 2).

Conventions:
- Every id is a string uuid4 (JSON-friendly, mirrors what the frontend receives).
- Dates/times that the UI renders are plain ISO strings ("2026-02-05", "10:30") —
  the clinic's local calendar, never UTC math in the browser.
- Money is INR floats (rupees).
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from lib.database import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    """Aware UTC now — stored aware so serialisation always carries the offset."""
    return datetime.now(timezone.utc)


class AdminUser(Base):
    __tablename__ = "admin_users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    password_hash: Mapped[str] = mapped_column(String(255))


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(20), index=True)
    email: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)

    appointments: Mapped[list["Appointment"]] = relationship(back_populates="patient")


class Doctor(Base):
    __tablename__ = "doctors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(255))
    specialty: Mapped[str] = mapped_column(String(255))
    qualification: Mapped[str] = mapped_column(String(255), default="")
    consultation_fee: Mapped[float] = mapped_column(Float, default=600.0)
    avatar_url: Mapped[str | None] = mapped_column(String(500), default=None)
    bio: Mapped[str] = mapped_column(String(500), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    schedules: Mapped[list["DoctorSchedule"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan", lazy="selectin"
    )


class DoctorSchedule(Base):
    """One row per weekly shift: weekday 0=Monday … 6=Sunday, times as "HH:MM"."""

    __tablename__ = "doctor_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    weekday: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[str] = mapped_column(String(5))
    end_time: Mapped[str] = mapped_column(String(5))

    doctor: Mapped["Doctor"] = relationship(back_populates="schedules")


class Service(Base):
    __tablename__ = "services"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(String(500), default="")
    price: Mapped[float] = mapped_column(Float)
    duration_mins: Mapped[int] = mapped_column(Integer, default=30)


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        # Double-booking prevention at the database level: one ACTIVE appointment per
        # doctor per date per time. Cancelled appointments free the slot.
        Index(
            "uq_active_slot",
            "doctor_id",
            "date",
            "time",
            unique=True,
            sqlite_where=text("status != 'cancelled'"),
        ),
        Index("ix_appointments_date_status", "date", "status"),
        Index("ix_appointments_patient", "patient_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    booking_ref: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"), index=True)
    doctor_id: Mapped[str] = mapped_column(ForeignKey("doctors.id"), index=True)
    date: Mapped[str] = mapped_column(String(10))
    time: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(20), default="confirmed")  # confirmed|cancelled|completed
    fee: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(20), default="whatsapp")  # whatsapp|web|api
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)

    patient: Mapped["Patient"] = relationship(lazy="selectin")
    doctor: Mapped["Doctor"] = relationship(lazy="selectin")
    payment: Mapped["Payment | None"] = relationship(
        back_populates="appointment", uselist=False, cascade="all, delete-orphan", lazy="selectin"
    )
    events: Mapped[list["AppointmentEvent"]] = relationship(
        back_populates="appointment", cascade="all, delete-orphan", lazy="selectin",
        order_by="AppointmentEvent.created_at",
    )


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    appointment_id: Mapped[str] = mapped_column(ForeignKey("appointments.id"), unique=True, index=True)
    amount: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|paid
    reference: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    method: Mapped[str] = mapped_column(String(40), default="UPI (simulated)")
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    paid_at: Mapped[datetime | None] = mapped_column(default=None)

    appointment: Mapped["Appointment"] = relationship(back_populates="payment")


class Faq(Base):
    __tablename__ = "faqs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    question: Mapped[str] = mapped_column(String(500))
    answer: Mapped[str] = mapped_column(Text)
    keywords: Mapped[str] = mapped_column(String(500), default="")  # comma-separated match words
    category: Mapped[str] = mapped_column(String(60), default="general")


class Notification(Base):
    """In-app audit log of messages the clinic WOULD send on WhatsApp. Never a real send."""

    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    appointment_id: Mapped[str | None] = mapped_column(String(36), default=None, index=True)
    patient_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(20))
    type: Mapped[str] = mapped_column(String(40))  # booking_confirmation|cancellation|reschedule|payment_received|reminder|handoff
    message: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(60), default="WhatsApp (simulated)")
    status: Mapped[str] = mapped_column(String(60), default="logged - not sent")
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class AppointmentEvent(Base):
    """Audit trail per appointment: booked / rescheduled / cancelled / payment_paid / completed."""

    __tablename__ = "appointment_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    appointment_id: Mapped[str] = mapped_column(ForeignKey("appointments.id"), index=True)
    event: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(default=utc_now)

    appointment: Mapped["Appointment"] = relationship(back_populates="events")


class ChatSession(Base):
    """Server-side state for one patient's chat conversation (survives restarts)."""

    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)  # == client session_id
    patient_name: Mapped[str | None] = mapped_column(String(255), default=None)
    phone: Mapped[str | None] = mapped_column(String(20), default=None)
    state: Mapped[str] = mapped_column(Text, default="{}")  # JSON blob, owned by lib.chatbot
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)


class HandoffRequest(Base):
    """A patient message the assistant could not (or should not) handle - queued for staff.

    kind: "requested"  - the patient asked for a person
          "unanswered" - the question matched no FAQ / intent
    status: open | resolved. Nothing here implies a human is online 24/7; the desk hours are
    shown to the patient in the chat reply.
    """

    __tablename__ = "handoff_requests"
    __table_args__ = (Index("ix_handoff_status_created", "status", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    patient_name: Mapped[str | None] = mapped_column(String(255), default=None)
    phone: Mapped[str | None] = mapped_column(String(20), default=None)
    kind: Mapped[str] = mapped_column(String(20), default="requested")
    message: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")
    resolution_note: Mapped[str] = mapped_column(String(500), default="")
    resolved_by: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    resolved_at: Mapped[datetime | None] = mapped_column(default=None)
