"""Pydantic v2 request/response schemas.

HAND-WRITTEN CONTRACT: every model here has a matching TypeScript interface in
frontend/src/lib/types.ts. Change them together, in the same edit.
"""

from datetime import datetime
from typing import Any

import re

from pydantic import BaseModel, Field, field_validator, model_validator


# --- auth -----------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str
    password: str


class AdminUserOut(BaseModel):
    id: str
    email: str
    name: str


# --- doctors / services / faqs --------------------------------------------
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _minutes(t: str) -> int:
    return int(t[:2]) * 60 + int(t[3:])


class ScheduleIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: str  # "HH:MM"
    end_time: str  # "HH:MM"

    @field_validator("start_time", "end_time")
    @classmethod
    def _valid_time(cls, v: str) -> str:
        if not _HHMM.match(v):
            raise ValueError("time must be HH:MM (24-hour)")
        return v

    @model_validator(mode="after")
    def _ordered(self):
        if _minutes(self.end_time) <= _minutes(self.start_time):
            raise ValueError("end_time must be after start_time")
        return self


def _no_overlaps(schedules: list["ScheduleIn"] | None) -> list["ScheduleIn"] | None:
    """Two shifts on the same weekday may not overlap (a split OPD - morning + evening - is fine)."""
    by_day: dict[int, list[ScheduleIn]] = {}
    for sch in schedules or []:
        by_day.setdefault(sch.weekday, []).append(sch)
    for day_shifts in by_day.values():
        day_shifts.sort(key=lambda x: _minutes(x.start_time))
        for a, b in zip(day_shifts, day_shifts[1:]):
            if _minutes(b.start_time) < _minutes(a.end_time):
                raise ValueError("shifts on the same day must not overlap")
    return schedules


class ScheduleOut(BaseModel):
    id: str
    weekday: int
    start_time: str
    end_time: str


class DoctorCreate(BaseModel):
    name: str = Field(min_length=3, max_length=255)
    specialty: str = Field(min_length=2, max_length=255)
    qualification: str = Field(default="", max_length=255)
    consultation_fee: float = Field(default=600.0, ge=0, le=100000)
    avatar_url: str | None = None
    bio: str = Field(default="", max_length=500)
    is_active: bool = True
    schedules: list[ScheduleIn] = []

    _check_shifts = field_validator("schedules")(_no_overlaps)


class DoctorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=255)
    specialty: str | None = Field(default=None, min_length=2, max_length=255)
    qualification: str | None = Field(default=None, max_length=255)
    consultation_fee: float | None = Field(default=None, ge=0, le=100000)
    avatar_url: str | None = None
    bio: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None
    schedules: list[ScheduleIn] | None = None

    _check_shifts = field_validator("schedules")(_no_overlaps)


class DoctorOut(BaseModel):
    id: str
    name: str
    specialty: str
    qualification: str
    consultation_fee: float
    avatar_url: str | None = None
    bio: str
    is_active: bool
    schedules: list[ScheduleOut] = []


class ServiceOut(BaseModel):
    id: str
    name: str
    description: str
    price: float
    duration_mins: int


class FaqOut(BaseModel):
    id: str
    question: str
    answer: str
    category: str


class AdminFaqOut(FaqOut):
    keywords: str = ""


class FaqIn(BaseModel):
    question: str = Field(min_length=5, max_length=500)
    answer: str = Field(min_length=3, max_length=2000)
    keywords: str = Field(default="", max_length=500)  # comma-separated match words
    category: str = Field(default="general", min_length=1, max_length=60)


class HandoffOut(BaseModel):
    id: str
    session_id: str
    patient_name: str | None = None
    phone: str | None = None
    kind: str
    message: str
    status: str
    resolution_note: str = ""
    resolved_by: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None


class HandoffResolve(BaseModel):
    note: str = Field(default="", max_length=500)


# --- availability ----------------------------------------------------------
class SlotOut(BaseModel):
    time: str
    available: bool


class AvailabilityOut(BaseModel):
    doctor_id: str
    doctor_name: str
    date: str
    slots: list[SlotOut]


# --- appointments ----------------------------------------------------------
class AppointmentCreate(BaseModel):
    patient_name: str
    phone: str
    doctor_id: str
    date: str  # YYYY-MM-DD (clinic-local)
    time: str  # HH:MM (24h)
    service_id: str | None = None
    source: str = "api"


class RescheduleCreate(BaseModel):
    date: str
    time: str


class AppointmentStatusUpdate(BaseModel):
    status: str  # confirmed|cancelled|completed


class PaymentOut(BaseModel):
    id: str
    appointment_id: str
    amount: float
    status: str
    reference: str
    method: str
    created_at: datetime
    paid_at: datetime | None = None


class AppointmentEventOut(BaseModel):
    id: str
    event: str
    detail: str
    created_at: datetime


class AppointmentOut(BaseModel):
    id: str
    booking_ref: str
    patient_id: str
    patient_name: str
    phone: str
    doctor_id: str
    doctor_name: str
    specialty: str
    date: str
    time: str
    status: str
    fee: float
    source: str
    created_at: datetime
    payment: PaymentOut | None = None


class AppointmentDetail(AppointmentOut):
    events: list[AppointmentEventOut] = []


class PatientRow(BaseModel):
    id: str
    name: str
    phone: str
    email: str | None = None
    created_at: datetime
    total_visits: int
    upcoming_visits: int
    last_visit: str | None = None
    next_visit: str | None = None


# --- payments ---------------------------------------------------------------
class PaymentRow(BaseModel):
    id: str
    appointment_ref: str
    appointment_status: str = "confirmed"
    patient_name: str
    doctor_name: str
    date: str
    time: str
    amount: float
    status: str
    reference: str
    method: str
    created_at: datetime
    paid_at: datetime | None = None


class PaymentInstructions(BaseModel):
    demo_notice: str = "DEMO - NO REAL PAYMENT. This is a simulated payment screen."
    amount: float
    reference: str
    status: str
    upi_id: str
    payee: str
    method: str


# --- chat -------------------------------------------------------------------
class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatCard(BaseModel):
    type: str  # doctors|slots|booking|payment|handoff|appointments|fees
    payload: dict[str, Any] = {}


class ChatResponse(BaseModel):
    reply: str
    cards: list[ChatCard] = []
    quick_replies: list[str] = []
    engine: str = "rules"


class AiStatusOut(BaseModel):
    ollama_available: bool
    engine: str
    model: str | None = None


# --- notifications ----------------------------------------------------------
class NotificationOut(BaseModel):
    id: str
    appointment_id: str | None
    patient_name: str
    phone: str
    type: str
    message: str
    channel: str
    status: str
    created_at: datetime


class ReminderDraft(BaseModel):
    appointment_ref: str
    patient_name: str
    phone: str
    date: str
    time: str
    message: str


# --- dashboard --------------------------------------------------------------
class WeekPoint(BaseModel):
    date: str
    label: str
    count: int


class StatsOut(BaseModel):
    today_date: str
    today_appointments: int
    total_appointments: int
    confirmed_appointments: int
    cancelled_appointments: int
    completed_appointments: int
    pending_payments: int
    pending_amount: float
    open_handoffs: int = 0
    collected_amount: float
    patients: int
    active_doctors: int
    week_series: list[WeekPoint] = []
    today_schedule: list[AppointmentOut] = []
    recent_notifications: list[NotificationOut] = []


class PublicSummary(BaseModel):
    clinic_name: str
    demo_mode: bool
    doctors: int
    services: int
    today_appointments: int
    ai_engine: str
