import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CircleAlert, IndianRupee } from "lucide-react";
import { apiGet, apiPost, ApiError } from "@/lib/api";
import { fmtDate, fmtTime, inr, STATUS_STYLES } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/admin/AdminShell";
import type { PaymentRow } from "@/lib/types";

export default function AdminPayments() {
  const [status, setStatus] = useState("all");
  const [q, setQ] = useState("");
  const qc = useQueryClient();
  const { data: rows } = useQuery<PaymentRow[]>({
    queryKey: ["admin", "payments", status, q],
    queryFn: () => {
      const params = new URLSearchParams();
      if (status !== "all") params.set("status", status);
      if (q.trim()) params.set("q", q.trim());
      const qs = params.toString();
      return apiGet<PaymentRow[]>(`/admin/payments${qs ? `?${qs}` : ""}`);
    },
    refetchInterval: 5000,
  });

  const pendingTotal = (rows ?? []).filter((r) => r.status === "pending" && r.appointment_status !== "cancelled").reduce((s, r) => s + r.amount, 0);

  return (
    <div>
      <PageHeader title="Payments" subtitle="Consultation fees - tracked, never charged (demo)" />
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Select value={status} onValueChange={(v: string) => setStatus(v)}>
          <SelectTrigger className="w-40" data-testid="payment-status-filter">
            <SelectValue>{(v: string) => `Status: ${v}`}</SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">all</SelectItem>
            <SelectItem value="pending">pending</SelectItem>
            <SelectItem value="paid">paid</SelectItem>
          </SelectContent>
        </Select>
        <Input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search patient, phone, reference..."
          className="w-60"
          data-testid="payment-search-input"
        />
        <span className="rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800" data-testid="payments-pending-total">
          {inr(pendingTotal)} pending collection
        </span>
      </div>

      <div className="mb-4 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3" data-testid="payments-demo-banner">
        <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
        <p className="text-xs text-amber-800">
          <b>DEMO - NO REAL PAYMENT.</b> This screen tracks consultation fees. "Mark paid" records a
          simulated payment (reference CF-DEMO-...); no gateway is connected and no money moves.
        </p>
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Reference</TableHead>
                <TableHead>Patient</TableHead>
                <TableHead>Appointment</TableHead>
                <TableHead>Amount</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody data-testid="payments-table-body">
              {(rows ?? []).map((p) => (
                <TableRow key={p.id} data-testid={`payment-row-${p.reference}`}>
                  <TableCell className="font-mono text-xs font-bold text-slate-900">{p.reference}</TableCell>
                  <TableCell>
                    <p className="text-sm font-medium text-slate-900">{p.patient_name}</p>
                    <p className="font-mono text-xs text-slate-500">{p.appointment_ref}</p>
                  </TableCell>
                  <TableCell className="text-sm text-slate-700">
                    {p.doctor_name}
                    <p className="text-xs text-slate-400">{fmtDate(p.date)} &middot; {fmtTime(p.time)}</p>
                  </TableCell>
                  <TableCell className="text-sm font-semibold text-slate-900">{inr(p.amount)}</TableCell>
                  <TableCell>
                    {p.appointment_status === "cancelled" && p.status === "pending" ? (
                      <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-500" data-testid={`payment-void-${p.reference}`}>
                        void - cancelled
                      </span>
                    ) : (
                      <span className={cn("rounded-full border px-2 py-0.5 text-[11px] font-semibold", STATUS_STYLES[p.status])}>
                        {p.status}
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="text-right">
                    {p.status === "pending" && p.appointment_status !== "cancelled" && (
                      <Button
                        size="sm"
                        variant="outline"
                        data-testid={`payment-mark-paid-${p.reference}`}
                        onClick={async () => {
                          try {
                            await apiPost(`/admin/payments/${p.id}/mark-paid`);
                            toast.success(`${p.reference} marked paid (demo - no real money)`);
                            qc.invalidateQueries({ queryKey: ["admin"] });
                          } catch (err) {
                            toast.error(err instanceof ApiError ? "Could not update payment" : "Backend unreachable");
                          }
                        }}
                      >
                        <IndianRupee className="h-3.5 w-3.5" /> Mark paid
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
              {(rows ?? []).length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="py-10 text-center text-sm text-slate-400" data-testid="payments-empty">
                    No payments match these filters.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
