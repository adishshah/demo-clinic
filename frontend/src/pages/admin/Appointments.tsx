import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Eye, MoreHorizontal, XCircle, CheckCircle2, CalendarClock } from "lucide-react";
import { apiGet, apiPost, apiPatch, ApiError } from "@/lib/api";
import { fmtDate, fmtTime, inr, STATUS_STYLES } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/admin/AdminShell";
import type { Appointment, AppointmentDetail, Doctor } from "@/lib/types";

const STATUS_FILTERS = ["all", "confirmed", "cancelled", "completed"] as const;

export default function AdminAppointments() {
  const [status, setStatus] = useState<string>("all");
  const [doctorId, setDoctorId] = useState<string>("all");
  const [date, setDate] = useState<string>("");
  const [q, setQ] = useState<string>("");
  const [detail, setDetail] = useState<AppointmentDetail | null>(null);
  const [reschedule, setReschedule] = useState<Appointment | null>(null);
  const qc = useQueryClient();

  const { data: doctors } = useQuery<Doctor[]>({
    queryKey: ["admin", "doctors"],
    queryFn: () => apiGet<Doctor[]>("/admin/doctors"),
  });
  const { data: appts, isLoading } = useQuery<Appointment[]>({
    queryKey: ["admin", "appointments", status, doctorId, date, q],
    queryFn: () => {
      const params = new URLSearchParams();
      if (status) params.set("status", status);
      if (doctorId !== "all") params.set("doctor_id", doctorId);
      if (date) params.set("date", date);
      if (q.trim()) params.set("q", q.trim());
      const qs = params.toString();
      return apiGet<Appointment[]>(`/admin/appointments${qs ? `?${qs}` : ""}`);
    },
    refetchInterval: 5000,
  });

  function refresh() {
    qc.invalidateQueries({ queryKey: ["admin"] });
  }

  async function act(fn: () => Promise<unknown>, ok: string) {
    try {
      await fn();
      toast.success(ok);
      refresh();
    } catch (err) {
      toast.error(err instanceof ApiError ? String(err.body?.detail ?? "Action failed") : "Backend unreachable");
    }
  }

  return (
    <div>
      <PageHeader
        title="Appointments"
        subtitle="Booked from the patient chat, web API or front desk - all in one queue"
      />

      {/* filters */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Select value={status} onValueChange={(v: string) => setStatus(v)}>
          <SelectTrigger className="w-40" data-testid="status-filter-select">
            <SelectValue>{(v: string) => `Status: ${v}`}</SelectValue>
          </SelectTrigger>
          <SelectContent>
            {STATUS_FILTERS.map((s) => (
              <SelectItem key={s} value={s} data-testid={`status-filter-${s}`}>{s}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={doctorId} onValueChange={(v: string) => setDoctorId(v)}>
          <SelectTrigger className="w-52" data-testid="doctor-filter-select">
            <SelectValue>{(v: string) => (v === "all" ? "All doctors" : v)}</SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All doctors</SelectItem>
            {(doctors ?? []).map((d) => (
              <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className="w-40"
          data-testid="date-filter-input"
        />
        <Input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search patient, phone, ID..."
          className="w-56"
          data-testid="appointment-search-input"
        />
        {date && (
          <Button variant="ghost" size="sm" onClick={() => setDate("")} data-testid="date-filter-clear">
            Clear date
          </Button>
        )}
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Booking ID</TableHead>
                <TableHead>Patient</TableHead>
                <TableHead>Doctor</TableHead>
                <TableHead>When</TableHead>
                <TableHead>Payment</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="w-10" />
              </TableRow>
            </TableHeader>
            <TableBody data-testid="appointments-table-body">
              {(appts ?? []).map((a) => (
                <TableRow key={a.id} data-testid={`appointment-row-${a.booking_ref}`}>
                  <TableCell className="font-mono text-xs font-bold text-slate-900">{a.booking_ref}</TableCell>
                  <TableCell>
                    <p className="text-sm font-medium text-slate-900">{a.patient_name}</p>
                    <p className="text-xs text-slate-500">{a.phone}</p>
                  </TableCell>
                  <TableCell className="text-sm text-slate-700">
                    {a.doctor_name}
                    <p className="text-xs text-slate-400">{a.specialty}</p>
                  </TableCell>
                  <TableCell className="text-sm text-slate-700">
                    {fmtDate(a.date)}
                    <p className="text-xs text-slate-400">{fmtTime(a.time)}</p>
                  </TableCell>
                  <TableCell>
                    <span className={cn("rounded-full border px-2 py-0.5 text-[11px] font-semibold", STATUS_STYLES[a.payment?.status ?? "pending"])}>
                      {a.payment ? `${a.payment.status} - ${inr(a.payment.amount)}` : "-"}
                    </span>
                  </TableCell>
                  <TableCell>
                    <span className={cn("rounded-full border px-2 py-0.5 text-[11px] font-semibold", STATUS_STYLES[a.status])} data-testid={`appointment-status-${a.booking_ref}`}>
                      {a.status}
                    </span>
                  </TableCell>
                  <TableCell>
                    <DropdownMenu>
                      <DropdownMenuTrigger
                        data-testid={`appointment-actions-${a.booking_ref}`}
                        aria-label="Appointment actions"
                        className="inline-flex h-8 w-8 items-center justify-center rounded-lg hover:bg-slate-100"
                      >
                        <MoreHorizontal className="h-4 w-4 text-slate-500" />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        <DropdownMenuItem
                          data-testid={`appointment-view-${a.booking_ref}`}
                          onClick={async () => {
                            try {
                              setDetail(await apiGet<AppointmentDetail>(`/appointments/${a.booking_ref}`));
                            } catch {
                              toast.error("Could not load details");
                            }
                          }}
                        >
                          <Eye className="h-4 w-4" /> View history
                        </DropdownMenuItem>
                        {a.status === "confirmed" && (
                          <>
                            <DropdownMenuItem
                              data-testid={`appointment-reschedule-${a.booking_ref}`}
                              onClick={() => setReschedule(a)}
                            >
                              <CalendarClock className="h-4 w-4" /> Reschedule
                            </DropdownMenuItem>
                            <DropdownMenuItem
                              data-testid={`appointment-complete-${a.booking_ref}`}
                              onClick={() => act(
                                () => apiPatch(`/admin/appointments/${a.id}/status`, { status: "completed" }),
                                `${a.booking_ref} marked completed`
                              )}
                            >
                              <CheckCircle2 className="h-4 w-4" /> Mark completed
                            </DropdownMenuItem>
                            <DropdownMenuItem
                              variant="destructive"
                              data-testid={`appointment-cancel-${a.booking_ref}`}
                              onClick={() => act(
                                () => apiPost(`/appointments/${a.booking_ref}/cancel`),
                                `${a.booking_ref} cancelled`
                              )}
                            >
                              <XCircle className="h-4 w-4" /> Cancel
                            </DropdownMenuItem>
                          </>
                        )}
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              ))}
              {!isLoading && (appts ?? []).length === 0 && (
                <TableRow>
                  <TableCell colSpan={7} className="py-10 text-center text-sm text-slate-400" data-testid="appointments-empty">
                    No appointments match these filters.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* history dialog */}
      <Dialog open={!!detail} onOpenChange={(o) => !o && setDetail(null)}>
        <DialogContent data-testid="appointment-detail-dialog">
          <DialogHeader>
            <DialogTitle className="font-mono text-base">{detail?.booking_ref}</DialogTitle>
            <DialogDescription>
              {detail?.patient_name} &middot; {detail?.doctor_name} &middot;{" "}
              {detail && `${fmtDate(detail.date)} ${fmtTime(detail.time)}`}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            {detail?.events.map((e) => (
              <div key={e.id} className="rounded-lg border border-[#E2E8F0] p-2.5" data-testid="appointment-event-item">
                <p className="text-xs font-semibold uppercase tracking-wider text-sky-700">{e.event}</p>
                <p className="text-sm text-slate-700">{e.detail}</p>
                <p className="text-[10px] text-slate-400">{new Date(e.created_at).toLocaleString("en-IN")}</p>
              </div>
            ))}
            {detail?.payment && (
              <p className="rounded-lg bg-amber-50 p-2.5 text-xs text-amber-800" data-testid="appointment-detail-payment">
                Payment {detail.payment.reference}: <b>{detail.payment.status}</b> - {inr(detail.payment.amount)} ({detail.payment.method})
              </p>
            )}
          </div>
        </DialogContent>
      </Dialog>

      {reschedule && (
        <RescheduleDialog
          appt={reschedule}
          onClose={() => setReschedule(null)}
          onDone={() => {
            setReschedule(null);
            refresh();
          }}
        />
      )}
    </div>
  );
}

function RescheduleDialog({
  appt, onClose, onDone,
}: {
  appt: Appointment;
  onClose: () => void;
  onDone: () => void;
}) {
  const [date, setDate] = useState(appt.date);
  const { data: avail } = useQuery({
    queryKey: ["admin", "availability", appt.doctor_id, date],
    queryFn: () => apiGet<import("@/lib/types").Availability>(`/doctors/${appt.doctor_id}/availability?date=${date}`),
    enabled: !!date,
  });

  async function pick(time: string) {
    try {
      await apiPost(`/appointments/${appt.booking_ref}/reschedule`, { date, time });
      toast.success(`${appt.booking_ref} moved to ${fmtDate(date)} ${fmtTime(time)}`);
      onDone();
    } catch (err) {
      toast.error(err instanceof ApiError ? String(err.body?.detail ?? "Slot unavailable") : "Backend unreachable");
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent data-testid="reschedule-dialog">
        <DialogHeader>
          <DialogTitle>Reschedule {appt.booking_ref}</DialogTitle>
          <DialogDescription>
            {appt.patient_name} with {appt.doctor_name} - currently {fmtDate(appt.date)} {fmtTime(appt.time)}
          </DialogDescription>
        </DialogHeader>
        <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} data-testid="reschedule-date-input" />
        <div className="flex flex-wrap gap-1.5" data-testid="reschedule-slots">
          {(avail?.slots ?? []).map((s) => (
            <button
              key={s.time}
              disabled={!s.available}
              onClick={() => pick(s.time)}
              data-testid={`reschedule-slot-${s.time}`}
              className={cn(
                "rounded-full border px-2.5 py-1 text-xs font-medium",
                s.available
                  ? "border-sky-600/30 text-sky-700 hover:bg-sky-50"
                  : "cursor-not-allowed border-slate-200 text-slate-300 line-through"
              )}
            >
              {fmtTime(s.time)}
            </button>
          ))}
          {avail && avail.slots.every((s) => !s.available) && (
            <p className="text-xs text-slate-400">No free slots on this date - try another day.</p>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
