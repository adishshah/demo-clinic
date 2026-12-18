// Hand-written mirrors of the backend Pydantic schemas (backend/models/schemas.py).
// Nothing infers across the Python boundary - change these together, in the same edit.

export interface AdminUser {
  id: string;
  email: string;
  name: string;
}

export interface ScheduleIn {
  weekday: number;
  start_time: string;
  end_time: string;
}

export interface ScheduleOut extends ScheduleIn {
  id: string;
}

export interface Doctor {
  id: string;
  name: string;
  specialty: string;
  qualification: string;
  consultation_fee: number;
  avatar_url: string | null;
  bio: string;
  is_active: boolean;
  schedules: ScheduleOut[];
}

export interface Service {
  id: string;
  name: string;
  description: string;
  price: number;
  duration_mins: number;
}

export interface Faq {
  id: string;
  question: string;
  answer: string;
  category: string;
}

export interface Slot {
  time: string;
  available: boolean;
}

export interface Availability {
  doctor_id: string;
  doctor_name: string;
  date: string;
  slots: Slot[];
}

export interface PaymentInfo {
  id: string;
  appointment_id: string;
  amount: number;
  status: string;
  reference: string;
  method: string;
  created_at: string;
  paid_at: string | null;
}

export interface Appointment {
  id: string;
  booking_ref: string;
  patient_id: string;
  patient_name: string;
  phone: string;
  doctor_id: string;
  doctor_name: string;
  specialty: string;
  date: string;
  time: string;
  status: "confirmed" | "cancelled" | "completed" | string;
  fee: number;
  source: string;
  created_at: string;
  payment: PaymentInfo | null;
}

export interface AppointmentEvent {
  id: string;
  event: string;
  detail: string;
  created_at: string;
}

export interface AppointmentDetail extends Appointment {
  events: AppointmentEvent[];
}

export interface PatientRow {
  id: string;
  name: string;
  phone: string;
  email: string | null;
  created_at: string;
  total_visits: number;
  upcoming_visits: number;
  last_visit: string | null;
  next_visit: string | null;
}

export interface PaymentRow {
  id: string;
  appointment_ref: string;
  appointment_status: string;
  patient_name: string;
  doctor_name: string;
  date: string;
  time: string;
  amount: number;
  status: string;
  reference: string;
  method: string;
  created_at: string;
  paid_at: string | null;
}

export interface PaymentInstructions {
  demo_notice: string;
  amount: number;
  reference: string;
  status: string;
  upi_id: string;
  payee: string;
  method: string;
}

export interface ChatCard {
  type: "doctors" | "slots" | "booking" | "payment" | "handoff" | "appointments" | string;
  payload: Record<string, unknown>;
}

export interface ChatResponse {
  reply: string;
  cards: ChatCard[];
  quick_replies: string[];
  engine: string;
}

export interface AiStatus {
  ollama_available: boolean;
  engine: string;
  model: string | null;
}

export interface NotificationRow {
  id: string;
  appointment_id: string | null;
  patient_name: string;
  phone: string;
  type: string;
  message: string;
  channel: string;
  status: string;
  created_at: string;
}

export interface WeekPoint {
  date: string;
  label: string;
  count: number;
}

export interface Stats {
  today_date: string;
  today_appointments: number;
  total_appointments: number;
  confirmed_appointments: number;
  cancelled_appointments: number;
  completed_appointments: number;
  pending_payments: number;
  pending_amount: number;
  open_handoffs: number;
  collected_amount: number;
  patients: number;
  active_doctors: number;
  week_series: WeekPoint[];
  today_schedule: Appointment[];
  recent_notifications: NotificationRow[];
}

export interface PublicSummary {
  clinic_name: string;
  demo_mode: boolean;
  doctors: number;
  services: number;
  today_appointments: number;
  ai_engine: string;
}

export interface ReminderDraft {
  appointment_ref: string;
  patient_name: string;
  phone: string;
  date: string;
  time: string;
  message: string;
}

export interface AdminFaq extends Faq {
  keywords: string;
}

export interface Handoff {
  id: string;
  session_id: string;
  patient_name: string | null;
  phone: string | null;
  kind: "requested" | "unanswered" | string;
  message: string;
  status: "open" | "resolved" | string;
  resolution_note: string;
  resolved_by: string | null;
  created_at: string;
  resolved_at: string | null;
}
