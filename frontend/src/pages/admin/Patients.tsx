import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "@/lib/api";
import { fmtDate } from "@/lib/format";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/admin/AdminShell";
import type { PatientRow } from "@/lib/types";

export default function AdminPatients() {
  const [q, setQ] = useState("");
  const { data: patients } = useQuery<PatientRow[]>({
    queryKey: ["admin", "patients", q],
    queryFn: () => apiGet<PatientRow[]>(`/admin/patients${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`),
    refetchInterval: 8000,
  });

  return (
    <div>
      <PageHeader title="Patients" subtitle="Everyone who has booked with NovaCare (fictional demo data)" />
      <div className="mb-4">
        <Input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search by name or phone..."
          className="w-64"
          data-testid="patient-search-input"
        />
      </div>
      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Patient</TableHead>
                <TableHead>Phone</TableHead>
                <TableHead>Total visits</TableHead>
                <TableHead>Upcoming</TableHead>
                <TableHead>Last visit</TableHead>
                <TableHead>Next visit</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody data-testid="patients-table-body">
              {(patients ?? []).map((p) => (
                <TableRow key={p.id} data-testid={`patient-row-${p.phone}`}>
                  <TableCell className="text-sm font-medium text-slate-900">{p.name}</TableCell>
                  <TableCell className="font-mono text-xs text-slate-600">{p.phone}</TableCell>
                  <TableCell className="font-mono text-sm">{p.total_visits}</TableCell>
                  <TableCell>
                    <span
                      className={
                        p.upcoming_visits > 0
                          ? "rounded-full border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-semibold text-sky-700"
                          : "text-xs text-slate-400"
                      }
                    >
                      {p.upcoming_visits}
                    </span>
                  </TableCell>
                  <TableCell className="text-sm text-slate-600">{p.last_visit ? fmtDate(p.last_visit) : "-"}</TableCell>
                  <TableCell className="text-sm text-slate-600">{p.next_visit ? fmtDate(p.next_visit) : "-"}</TableCell>
                </TableRow>
              ))}
              {(patients ?? []).length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="py-10 text-center text-sm text-slate-400" data-testid="patients-empty">
                    No patients found.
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
