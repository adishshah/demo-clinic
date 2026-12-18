"""Pydantic v2 request/response schemas.

HAND-WRITTEN CONTRACT: every model here has a matching TypeScript interface in
frontend/src/lib/types.ts. Change them together, in the same edit.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# --- auth -----------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str
    password: str


class AdminUserOut(BaseModel):
    id: str
    email: str
    name: str


# --- doctors / services / faqs --------------------------------------------
class ScheduleIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: str  # "HH:MM"
    end_time: str  # "HH:MM"


class ScheduleOut(BaseModel):
    id: str
    weekday: int
    start_time: str
    end_time: str


class DoctorCreate(BaseModel):
    name: str
    specialty: str
    qualification: str = ""
    consultation_fee: float = 600.0
    avatar_url: str | None = None
    bio: str = ""
    is_active: bool = True
    schedules: list[ScheduleIn] = []


class DoctorUpdate(BaseModel):
    name: str | None = None
    specialty: str | None = None
    qualification: str | None = None
    consultation_fee: float | None = None
    avatar_url: str | None = None
    bio: str | None = None
    is_active: bool | None = None
    schedules: list[ScheduleIn] | None = None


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
