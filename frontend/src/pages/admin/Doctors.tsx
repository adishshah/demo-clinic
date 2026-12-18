import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus, Stethoscope, X } from "lucide-react";
import { apiGet, apiPatch, apiPost, errorMessage } from "@/lib/api";
import { WEEKDAY_LABELS_FALLBACK } from "@/lib/doctorLabels";
import { inr } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { PageHeader } from "@/components/admin/AdminShell";
import type { Doctor, ScheduleIn } from "@/lib/types";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
// A day is "open" when it has at least one shift; clinics commonly split a day (morning + evening).
type Shift = { start: string; end: string };
type Draft = Shift[];

const DEFAULT_SHIFT: Shift = { start: "09:00", end: "13:00" };

function emptyDrafts(): Draft[] {
  return WEEKDAYS.map(() => []);
}

function draftsOf(doc: Doctor): Draft[] {
  const drafts = emptyDrafts();
  for (const s of [...doc.schedules].sort((a, b) => a.start_time.localeCompare(b.start_time))) {
    drafts[s.weekday].push({ start: s.start_time, end: s.end_time });
  }
  return drafts;
}

/** First problem with the editor state, or null. Mirrors the server rules (the server re-checks). */
function scheduleProblem(drafts: Draft[]): string | null {
  for (let i = 0; i < drafts.length; i++) {
    const shifts = [...drafts[i]].sort((a, b) => a.start.localeCompare(b.start));
    for (let j = 0; j < shifts.length; j++) {
      if (!shifts[j].start || !shifts[j].end) return `${WEEKDAYS[i]}: enter both start and end times`;
      if (shifts[j].end <= shifts[j].start) return `${WEEKDAYS[i]}: a shift must end after it starts`;
      if (j > 0 && shifts[j].start < shifts[j - 1].end) return `${WEEKDAYS[i]}: shifts overlap`;
    }
  }
  return null;
}

export default function AdminDoctors() {
  const qc = useQueryClient();
  const { data: doctors } = useQuery<Doctor[]>({
    queryKey: ["admin", "doctors"],
    queryFn: () => apiGet<Doctor[]>("/admin/doctors"),
  });
  const [editing, setEditing] = useState<Doctor | "new" | null>(null);

  return (
    <div>
      <PageHeader
        title="Doctors"
        subtitle="Roster, consultation fees and weekly OPD schedules"
        action={
          <Button onClick={() => setEditing("new")} data-testid="add-doctor-button">
            <Plus className="h-4 w-4" /> Add doctor
          </Button>
        }
      />
      <div className="grid gap-4 md:grid-cols-2">
        {(doctors ?? []).map((d) => (
          <Card key={d.id} className={cn(!d.is_active && "opacity-60")} data-testid={`doctor-card-${d.name.toLowerCase().replace(/[^a-z]+/g, "-")}`}>
            <CardContent className="flex gap-4 p-4">
              {d.avatar_url ? (
                <img
                  src={d.avatar_url}
                  alt={d.name}
                  className="h-16 w-16 rounded-xl object-cover"
                  onError={(e) => {
                    (e.target as HTMLImageElement).style.display = "none";
                  }}
                />
              ) : (
                <div className="flex h-16 w-16 items-center justify-center rounded-xl bg-slate-100">
                  <Stethoscope className="h-6 w-6 text-slate-400" />
                </div>
              )}
              <div className="min-w-0 flex-1">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold text-slate-900">{d.name}</p>
                    <p className="text-xs text-slate-500">{d.specialty}</p>
                    <p className="text-[11px] text-slate-400">{d.qualification}</p>
                  </div>
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-[11px] font-semibold",
                      d.is_active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"
                    )}
                    data-testid={`doctor-active-state-${d.name.toLowerCase().replace(/[^a-z]+/g, "-")}`}
                  >
                    {d.is_active ? "accepting" : "paused"}
                  </span>
                </div>
                <p className="mt-1.5 text-sm font-bold text-sky-700">{inr(d.consultation_fee)} <span className="text-xs font-normal text-slate-400">consultation</span></p>
                <div className="mt-2 flex flex-wrap gap-1">
                  {d.schedules.length === 0 && <span className="text-xs text-slate-400">No weekly schedule set</span>}
                  {d.schedules.map((s) => (
                    <span key={s.id} className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
                      {WEEKDAY_LABELS_FALLBACK[s.weekday] ?? s.weekday} {s.start_time}-{s.end_time}
                    </span>
                  ))}
                </div>
                <div className="mt-3 flex gap-2">
                  <Button size="sm" variant="outline" onClick={() => setEditing(d)} data-testid={`edit-doctor-${d.name.toLowerCase().replace(/[^a-z]+/g, "-")}`}>
                    Edit schedule &amp; fee
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    data-testid={`toggle-doctor-${d.name.toLowerCase().replace(/[^a-z]+/g, "-")}`}
                    onClick={async () => {
                      try {
                        await apiPatch(`/admin/doctors/${d.id}`, { is_active: !d.is_active });
                        toast.success(d.is_active ? `${d.name} paused` : `${d.name} is accepting appointments again`);
                        qc.invalidateQueries({ queryKey: ["admin", "doctors"] });
                      } catch {
                        toast.error("Could not update doctor");
                      }
                    }}
                  >
                    {d.is_active ? "Pause" : "Activate"}
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {editing && (
        <DoctorDialog
          doctor={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  );
}

function DoctorDialog({ doctor, onClose }: { doctor: Doctor | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState(doctor?.name ?? "");
  const [specialty, setSpecialty] = useState(doctor?.specialty ?? "");
  const [qualification, setQualification] = useState(doctor?.qualification ?? "");
  const [fee, setFee] = useState(String(doctor?.consultation_fee ?? 600));
  const [drafts, setDrafts] = useState<Draft[]>(doctor ? draftsOf(doctor) : emptyDrafts());
  const [busy, setBusy] = useState(false);
  const problem = scheduleProblem(drafts);
  const setDay = (i: number, fn: (d: Draft) => Draft) =>
    setDrafts((ds) => ds.map((d, j) => (j === i ? fn(d) : d)));

  async function save() {
    setBusy(true);
    const schedules: ScheduleIn[] = drafts.flatMap((shifts, weekday) =>
      shifts.map((s) => ({ weekday, start_time: s.start, end_time: s.end }))
    );
    try {
      if (doctor) {
        await apiPatch(`/admin/doctors/${doctor.id}`, {
          name, specialty, qualification, consultation_fee: Number(fee) || 600, schedules,
        });
        toast.success(`${name} updated`);
      } else {
        await apiPost("/admin/doctors", {
          name, specialty, qualification, consultation_fee: Number(fee) || 600, schedules,
        });
        toast.success(`${name} added to the roster`);
      }
      qc.invalidateQueries({ queryKey: ["admin", "doctors"] });
      onClose();
    } catch (err) {
      toast.error(errorMessage(err, "Save failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-lg" data-testid="doctor-dialog">
        <DialogHeader>
          <DialogTitle>{doctor ? `Edit ${doctor.name}` : "Add doctor"}</DialogTitle>
          <DialogDescription>Weekly OPD schedule and consultation fee (fictional demo data)</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="doc-name">Name</Label>
            <Input id="doc-name" value={name} onChange={(e) => setName(e.target.value)} data-testid="doctor-name-input" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="doc-spec">Specialty</Label>
            <Input id="doc-spec" value={specialty} onChange={(e) => setSpecialty(e.target.value)} data-testid="doctor-specialty-input" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="doc-qual">Qualification</Label>
            <Input id="doc-qual" value={qualification} onChange={(e) => setQualification(e.target.value)} data-testid="doctor-qualification-input" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="doc-fee">Consultation fee (INR)</Label>
            <Input id="doc-fee" type="number" min={0} value={fee} onChange={(e) => setFee(e.target.value)} data-testid="doctor-fee-input" />
          </div>
        </div>
        <div className="space-y-1.5">
          <Label>Weekly OPD schedule (30-minute slots)</Label>
          <div className="space-y-1.5" data-testid="doctor-schedule-editor">
            {drafts.map((shifts, i) => (
              <div key={i} className="rounded-lg border border-[#E2E8F0] px-2.5 py-1.5">
                <div className="flex items-center gap-2">
                  <Checkbox
                    checked={shifts.length > 0}
                    onCheckedChange={(v) => setDay(i, () => (v === true ? [{ ...DEFAULT_SHIFT }] : []))}
                    data-testid={`schedule-day-${WEEKDAYS[i].toLowerCase()}`}
                  />
                  <span className="w-9 text-xs font-semibold text-slate-700">{WEEKDAYS[i]}</span>
                  {shifts.length === 0 && <span className="text-xs text-slate-400">Closed</span>}
                  {shifts.length > 0 && (
                    <button
                      type="button"
                      className="ml-auto text-[11px] font-semibold text-sky-700 hover:underline"
                      onClick={() => setDay(i, (d) => [...d, { start: "16:00", end: "19:00" }])}
                      data-testid={`schedule-add-shift-${WEEKDAYS[i].toLowerCase()}`}
                    >
                      + Add shift
                    </button>
                  )}
                </div>
                {shifts.map((sh, k) => {
                  const suffix = k === 0 ? "" : `-${k + 1}`;
                  return (
                    <div key={k} className="mt-1.5 flex items-center gap-2 pl-6">
                      <Input
                        type="time"
                        value={sh.start}
                        onChange={(e) => setDay(i, (d) => d.map((x, j) => (j === k ? { ...x, start: e.target.value } : x)))}
                        className="h-8 w-28"
                        data-testid={`schedule-start-${WEEKDAYS[i].toLowerCase()}${suffix}`}
                      />
                      <span className="text-xs text-slate-400">to</span>
                      <Input
                        type="time"
                        value={sh.end}
                        onChange={(e) => setDay(i, (d) => d.map((x, j) => (j === k ? { ...x, end: e.target.value } : x)))}
                        className="h-8 w-28"
                        data-testid={`schedule-end-${WEEKDAYS[i].toLowerCase()}${suffix}`}
                      />
                      <button
                        type="button"
                        aria-label={`Remove ${WEEKDAYS[i]} shift ${k + 1}`}
                        onClick={() => setDay(i, (d) => d.filter((_, j) => j !== k))}
                        className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-rose-600"
                        data-testid={`schedule-remove-shift-${WEEKDAYS[i].toLowerCase()}${suffix}`}
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            ))}
          </div>
          {problem && (
            <p className="text-xs font-medium text-rose-600" data-testid="schedule-problem">{problem}</p>
          )}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose} data-testid="doctor-dialog-cancel">Cancel</Button>
          <Button onClick={save} disabled={busy || !name.trim() || !specialty.trim() || !!problem} data-testid="doctor-dialog-save">
            {busy ? "Saving..." : "Save doctor"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
