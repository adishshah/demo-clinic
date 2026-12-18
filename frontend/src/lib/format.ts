// Display-only formatting helpers (client-side presentation of server data).
// "Today" and all clinic dates come from the backend (Asia/Kolkata) - no date math here.

export function inr(amount: number): string {
  return `\u20B9${amount.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export function fmtTime(t: string): string {
  const [h, m] = t.split(":").map(Number);
  const ampm = h < 12 ? "AM" : "PM";
  const hh = h % 12 || 12;
  return `${hh}:${String(m).padStart(2, "0")} ${ampm}`;
}

export function fmtDate(d: string): string {
  const date = new Date(`${d}T00:00:00`);
  return date.toLocaleDateString("en-IN", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function fmtDateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  });
}

export function chatClock(ts: string): string {
  return new Date(ts).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export const NOTIF_LABELS: Record<string, string> = {
  booking_confirmation: "Booking confirmed",
  cancellation: "Cancellation",
  reschedule: "Reschedule",
  payment_received: "Payment received",
  reminder: "Reminder",
  handoff: "Human handoff",
};

export const NOTIF_STYLES: Record<string, string> = {
  booking_confirmation: "bg-sky-50 text-sky-700 border-sky-200",
  cancellation: "bg-rose-50 text-rose-700 border-rose-200",
  reschedule: "bg-amber-50 text-amber-700 border-amber-200",
  payment_received: "bg-emerald-50 text-emerald-700 border-emerald-200",
  reminder: "bg-violet-50 text-violet-700 border-violet-200",
  handoff: "bg-slate-100 text-slate-700 border-slate-200",
};

export const STATUS_STYLES: Record<string, string> = {
  confirmed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  cancelled: "bg-rose-50 text-rose-700 border-rose-200",
  completed: "bg-slate-100 text-slate-600 border-slate-200",
  paid: "bg-emerald-50 text-emerald-700 border-emerald-200",
  pending: "bg-amber-50 text-amber-700 border-amber-200",
};
