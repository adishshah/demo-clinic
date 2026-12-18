import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, LifeBuoy, MessageCircleQuestion, UserRound } from "lucide-react";
import { apiGet, apiPost, errorMessage } from "@/lib/api";
import { fmtDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { PageHeader } from "@/components/admin/AdminShell";
import type { Handoff } from "@/lib/types";

const TABS = [
  { id: "open", label: "Open" },
  { id: "resolved", label: "Resolved" },
  { id: "all", label: "All" },
] as const;

export default function AdminEnquiries() {
  const [tab, setTab] = useState<string>("open");
  const [resolving, setResolving] = useState<Handoff | null>(null);
  const qc = useQueryClient();
  const { data: rows, isLoading } = useQuery<Handoff[]>({
    queryKey: ["admin", "handoffs", tab],
    queryFn: () => apiGet<Handoff[]>(`/admin/handoffs?status=${tab}`),
    refetchInterval: 5000,
  });

  return (
    <div>
      <PageHeader
        title="Enquiries"
        subtitle="Patients who asked for a person, and questions the assistant could not answer"
      />
      <div className="mb-4 flex gap-1.5" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            data-testid={`enquiries-tab-${t.id}`}
            className={cn(
              "rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors",
              tab === t.id ? "bg-[#0B192C] text-[#38BDF8]" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="space-y-3" data-testid="enquiries-list">
        {(rows ?? []).map((h) => (
          <Card key={h.id} data-testid={`enquiry-${h.id}`}>
            <CardContent className="flex flex-wrap items-start justify-between gap-3 p-4">
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  {h.kind === "requested" ? (
                    <span className="inline-flex items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-semibold text-sky-700">
                      <UserRound className="h-3 w-3" /> Asked for a person
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-700">
                      <MessageCircleQuestion className="h-3 w-3" /> Unanswered question
                    </span>
                  )}
                  <span
                    className={cn(
                      "rounded-full border px-2 py-0.5 text-[11px] font-semibold",
                      h.status === "open" ? "border-rose-200 bg-rose-50 text-rose-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"
                    )}
                    data-testid={`enquiry-status-${h.id}`}
                  >
                    {h.status}
                  </span>
                  <span className="text-[11px] text-slate-400">{fmtDateTime(h.created_at)}</span>
                </div>
                <p className="whitespace-pre-wrap text-sm text-slate-800">{h.message || "(no message)"}</p>
                <p className="text-xs text-slate-500">
                  {h.patient_name ?? "Unidentified chat visitor"}
                  {h.phone ? ` · ${h.phone}` : " · no phone shared yet"}
                </p>
                {h.status === "resolved" && (
                  <p className="rounded-lg bg-emerald-50 px-2.5 py-1.5 text-xs text-emerald-800">
                    Resolved by {h.resolved_by ?? "staff"}
                    {h.resolved_at ? ` on ${fmtDateTime(h.resolved_at)}` : ""}
                    {h.resolution_note ? ` — ${h.resolution_note}` : ""}
                  </p>
                )}
              </div>
              {h.status === "open" && (
                <Button size="sm" onClick={() => setResolving(h)} data-testid={`resolve-enquiry-${h.id}`}>
                  <CheckCircle2 className="h-4 w-4" /> Mark resolved
                </Button>
              )}
            </CardContent>
          </Card>
        ))}
        {!isLoading && (rows ?? []).length === 0 && (
          <div className="rounded-xl border border-dashed border-slate-300 py-14 text-center" data-testid="enquiries-empty">
            <LifeBuoy className="mx-auto h-6 w-6 text-slate-300" />
            <p className="mt-2 text-sm text-slate-400">
              {tab === "open" ? "No open enquiries - the front desk queue is clear." : "Nothing here yet."}
            </p>
          </div>
        )}
      </div>

      {resolving && (
        <ResolveDialog
          item={resolving}
          onClose={() => setResolving(null)}
          onDone={() => {
            setResolving(null);
            qc.invalidateQueries({ queryKey: ["admin"] });
          }}
        />
      )}
    </div>
  );
}

function ResolveDialog({ item, onClose, onDone }: { item: Handoff; onClose: () => void; onDone: () => void }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  async function resolve() {
    setBusy(true);
    try {
      await apiPost(`/admin/handoffs/${item.id}/resolve`, { note });
      toast.success("Enquiry marked as resolved");
      onDone();
    } catch (err) {
      toast.error(errorMessage(err, "Could not resolve enquiry"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent data-testid="resolve-dialog">
        <DialogHeader>
          <DialogTitle>Resolve enquiry</DialogTitle>
          <DialogDescription className="line-clamp-3 whitespace-pre-wrap">{item.message}</DialogDescription>
        </DialogHeader>
        <Textarea
          rows={3}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="What was done? (optional) e.g. Called the patient back"
          data-testid="resolve-note-input"
        />
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button onClick={resolve} disabled={busy} data-testid="resolve-confirm">
            {busy ? "Saving..." : "Mark resolved"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
