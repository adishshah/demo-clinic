// Rich cards the ClinicFlow assistant sends inside the WhatsApp-style chat.
// Every card is driven by server payloads (lib/chatbot.py); the frontend only renders.

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { CalendarCheck2, CircleAlert, PhoneCall, ShieldCheck } from "lucide-react";
import { apiPost } from "@/lib/api";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { fmtDate, fmtTime, inr, STATUS_STYLES } from "@/lib/format";
import type { Appointment, ChatCard } from "@/lib/types";

// Shape of each entry in a "doctors" chat card (see lib/chatbot.py::_doctors_card).
interface DoctorOption {
  id: string;
  name: string;
  specialty: string;
  qualification: string;
  fee: number;
}

interface CardProps {
  card: ChatCard;
  onAction: (text: string) => void;
  onPaid: (card: ChatCard) => void;
}

function StatusPill({ status }: { status: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold",
        STATUS_STYLES[status] ?? "bg-slate-100 text-slate-600 border-slate-200"
      )}
      data-testid={`chat-status-${status}`}
    >
      {status}
    </span>
  );
}

function DoctorsCard({ card, onAction }: CardProps) {
  const doctors = (card.payload.doctors as DoctorOption[]) ?? [];
  return (
    <div className="w-72 rounded-xl border border-[#E9EDEF] bg-white p-1 shadow-sm" data-testid="chat-card-doctors">
      {doctors.map((d, i) => (
        <button
          key={d.id}
          onClick={() => onAction(d.name)}
          data-testid={`chat-doctor-option-${i + 1}`}
          className="flex w-full items-center justify-between gap-3 rounded-lg px-3 py-2.5 text-left transition-colors hover:bg-[#F0F2F5]"
        >
          <span>
            <span className="block text-sm font-semibold text-[#111B21]">{d.name}</span>
            <span className="block text-xs text-[#667781]">{d.specialty}</span>
          </span>
          <span className="text-xs font-bold text-[#008069]">{inr(d.fee)}</span>
        </button>
      ))}
    </div>
  );
}

function SlotsCard({ card, onAction }: CardProps) {
  const date = card.payload.date as string;
  const name = card.payload.doctor_name as string;
  const slots = (card.payload.slots as { time: string; available: boolean }[]) ?? [];
  return (
    <div className="w-72 rounded-xl border border-[#E9EDEF] bg-white p-3 shadow-sm" data-testid="chat-card-slots">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#667781]">
        {name} &middot; {fmtDate(date)}
      </p>
      <div className="flex flex-wrap gap-1.5">
        {slots.map((s) => (
          <button
            key={s.time}
            disabled={!s.available}
            onClick={() => onAction(s.time)}
            data-testid={`chat-slot-${s.time}`}
            className={cn(
              "rounded-full border px-2.5 py-1 text-xs font-medium transition-colors",
              s.available
                ? "border-[#008069]/30 text-[#008069] hover:bg-[#008069]/10"
                : "cursor-not-allowed border-slate-200 text-slate-300 line-through"
            )}
          >
            {fmtTime(s.time)}
          </button>
        ))}
      </div>
    </div>
  );
}

function BookingCard({ card }: CardProps) {
  const appt = card.payload.appointment as Appointment;
  return (
    <div className="w-72 overflow-hidden rounded-xl border border-[#E9EDEF] bg-white shadow-sm" data-testid="chat-card-booking">
      <div className="flex items-center gap-2 bg-emerald-50 px-3 py-2">
        <CalendarCheck2 className="h-4 w-4 text-emerald-700" />
        <span className="text-xs font-bold uppercase tracking-wider text-emerald-800">Appointment confirmed</span>
      </div>
      <div className="space-y-1 px-3 py-2.5 text-sm text-[#111B21]">
        <p className="font-mono text-xs font-bold text-[#008069]" data-testid="chat-booking-ref">{appt.booking_ref}</p>
        <p className="font-semibold">{appt.doctor_name}</p>
        <p className="text-xs text-[#667781]">{appt.specialty}</p>
        <p className="pt-1 text-xs">
          {fmtDate(appt.date)} &middot; {fmtTime(appt.time)}
        </p>
        <div className="flex items-center justify-between pt-1">
          <span className="text-xs text-[#667781]">Fee {inr(appt.fee)}</span>
          <StatusPill status={appt.status} />
        </div>
      </div>
    </div>
  );
}

function PaymentCard({ card, onPaid }: CardProps) {
  const [busy, setBusy] = useState(false);
  const paid = card.payload.status === "paid";
  const qc = useQueryClient();
  const ref = card.payload.booking_ref as string;

  async function simulate() {
    setBusy(true);
    try {
      const updated = await apiPost<{ status: string; reference: string }>(
        `/payments/${ref}/simulate-success`
      );
      onPaid({ ...card, payload: { ...card.payload, status: updated.status } });
      toast.success("Demo payment recorded — no real money moved", {
        description: `Reference ${updated.reference}`,
      });
      qc.invalidateQueries({ queryKey: ["summary"] });
      qc.invalidateQueries({ queryKey: ["admin"] });
    } catch {
      toast.error("Could not reach the demo payment service. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="w-72 overflow-hidden rounded-xl border border-[#E9EDEF] bg-white shadow-sm" data-testid="chat-card-payment">
      <div className="flex items-center gap-2 bg-amber-100 px-3 py-1.5" data-testid="chat-payment-demo-badge">
        <CircleAlert className="h-3.5 w-3.5 text-amber-700" />
        <span className="text-[11px] font-bold uppercase tracking-wider text-amber-800">DEMO - NO REAL PAYMENT</span>
      </div>
      <div className="space-y-1.5 px-3 py-2.5 text-sm text-[#111B21]">
        <p className="text-2xl font-bold tracking-tight">{inr(card.payload.amount as number)}</p>
        <p className="text-xs text-[#667781]">{card.payload.doctor_name as string} &middot; {fmtDate(card.payload.date as string)} &middot; {fmtTime(card.payload.time as string)}</p>
        <p className="font-mono text-xs text-[#008069]" data-testid="chat-payment-ref">{card.payload.reference as string}</p>
        <p className="text-xs text-[#667781]">UPI (simulated): <span className="font-mono">{card.payload.upi_id as string}</span></p>
        <div className="flex items-center justify-between pt-1.5">
          <StatusPill status={card.payload.status as string} />
          {!paid && (
            <button
              onClick={simulate}
              disabled={busy}
              data-testid="chat-payment-simulate-button"
              className="rounded-lg bg-[#008069] px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[#00785C] disabled:opacity-50"
            >
              {busy ? "Processing..." : "Simulate successful payment"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function HandoffCard({ card }: CardProps) {
  return (
    <div className="w-72 rounded-xl border border-[#E9EDEF] bg-white p-3 shadow-sm" data-testid="chat-card-handoff">
      <div className="mb-1.5 flex items-center gap-2">
        <PhoneCall className="h-4 w-4 text-[#008069]" />
        <span className="text-sm font-semibold text-[#111B21]">NovaCare front desk</span>
      </div>
      <p className="text-xs text-[#667781]">{card.payload.phone as string}</p>
      <p className="text-xs text-[#667781]">{card.payload.hours as string}</p>
      <p className="mt-2 flex items-center gap-1 rounded-lg bg-slate-50 px-2 py-1.5 text-[11px] text-slate-500">
        <ShieldCheck className="h-3.5 w-3.5" />{" "}
        {card.payload.queued ? "Added to the front-desk queue (demo - no real message sent)" : "Front desk details"}
      </p>
    </div>
  );
}

function AppointmentsCard({ card, onAction }: CardProps) {
  const appts = (card.payload.appointments as Appointment[]) ?? [];
  return (
    <div className="w-72 space-y-1.5" data-testid="chat-card-appointments">
      {appts.map((a) => (
        <div key={a.id} className="rounded-xl border border-[#E9EDEF] bg-white px-3 py-2 shadow-sm">
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs font-bold text-[#008069]">{a.booking_ref}</span>
            <StatusPill status={a.status} />
          </div>
          <p className="mt-0.5 text-sm font-medium text-[#111B21]">{a.doctor_name}</p>
          <p className="text-xs text-[#667781]">
            {fmtDate(a.date)} &middot; {fmtTime(a.time)}
          </p>
          {a.status === "confirmed" && (
            <div className="mt-1.5 flex gap-1.5">
              <button
                onClick={() => onAction(`reschedule ${a.booking_ref}`)}
                data-testid={`chat-appt-reschedule-${a.booking_ref}`}
                className="rounded-md border border-[#008069]/30 px-2 py-1 text-[11px] font-semibold text-[#008069] hover:bg-[#008069]/10"
              >
                Reschedule
              </button>
              <button
                onClick={() => onAction(`cancel my appointment ${a.booking_ref}`)}
                data-testid={`chat-appt-cancel-${a.booking_ref}`}
                className="rounded-md border border-rose-200 px-2 py-1 text-[11px] font-semibold text-rose-600 hover:bg-rose-50"
              >
                Cancel
              </button>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

export function ChatCardView(props: CardProps) {
  const { card } = props;
  const inner =
    card.type === "doctors" ? <DoctorsCard {...props} />
    : card.type === "slots" ? <SlotsCard {...props} />
    : card.type === "booking" ? <BookingCard {...props} />
    : card.type === "payment" ? <PaymentCard {...props} />
    : card.type === "handoff" ? <HandoffCard {...props} />
    : card.type === "appointments" ? <AppointmentsCard {...props} />
    : null;
  if (!inner) return null;
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: "easeOut" }}
      className="flex justify-start"
    >
      {inner}
    </motion.div>
  );
}
