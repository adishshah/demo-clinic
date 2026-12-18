import { useQuery } from "@tanstack/react-query";
import {
  Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { apiGet } from "@/lib/api";
import { fmtDate, fmtTime, inr, NOTIF_LABELS, NOTIF_STYLES, STATUS_STYLES } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/components/admin/AdminShell";
import type { Stats } from "@/lib/types";

function KpiCard({
  label, value, sub, tone, testid,
}: {
  label: string;
  value: string;
  sub?: string;
  tone: "cyan" | "emerald" | "amber" | "rose" | "navy";
  testid: string;
}) {
  const tones = {
    cyan: "bg-sky-50 text-sky-700",
    emerald: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700",
    rose: "bg-rose-50 text-rose-700",
    navy: "bg-slate-100 text-slate-800",
  };
  return (
    <Card size="sm">
      <CardContent className="p-4">
        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</p>
        <p className="mt-1 font-mono text-2xl font-bold tracking-tight text-slate-900" data-testid={testid}>
          {value}
        </p>
        {sub && (
          <span className={cn("mt-2 inline-block rounded-full px-2 py-0.5 text-[11px] font-semibold", tones[tone])}>
            {sub}
          </span>
        )}
      </CardContent>
    </Card>
  );
}

export default function AdminOverview() {
  const { data: stats } = useQuery<Stats>({
    queryKey: ["admin", "stats"],
    queryFn: () => apiGet<Stats>("/admin/stats"),
    refetchInterval: 5000,
  });

  if (!stats) {
    return (
      <div className="space-y-4">
        <PageHeader title="Overview" subtitle="Loading clinic summary..." />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="h-24 animate-pulse rounded-xl bg-slate-200/60" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="Overview"
        subtitle={`${fmtDate(stats.today_date)} - NovaCare Family Clinic (fictional demo data)`}
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Today's appointments" value={String(stats.today_appointments)} tone="cyan" sub={`${stats.active_doctors} doctors active`} testid="kpi-today" />
        <KpiCard label="Confirmed" value={String(stats.confirmed_appointments)} tone="emerald" sub={`${stats.total_appointments} total bookings`} testid="kpi-confirmed" />
        <KpiCard label="Cancelled" value={String(stats.cancelled_appointments)} tone="rose" sub={`${stats.completed_appointments} completed`} testid="kpi-cancelled" />
        <KpiCard label="Pending payments" value={String(stats.pending_payments)} tone="amber" sub={`${inr(stats.pending_amount)} to collect`} testid="kpi-pending-payments" />
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle className="text-sm font-semibold text-slate-900">Appointments - last 7 days</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-56" data-testid="overview-week-chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.week_series} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                  <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748B" }} />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748B" }} />
                  <Tooltip
                    cursor={{ fill: "rgba(2,132,199,0.06)" }}
                    contentStyle={{ borderRadius: 10, borderColor: "#E2E8F0", fontSize: 12 }}
                    formatter={(value: number) => [`${value} appointments`, "Booked"]}
                    labelFormatter={(label: string) => String(label)}
                  />
                  <Bar dataKey="count" fill="#0284C7" radius={[4, 4, 0, 0]} maxBarSize={36} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-[11px] text-slate-400">
              Collected so far: <span className="font-semibold text-emerald-700">{inr(stats.collected_amount)}</span> (simulated payments included)
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm font-semibold text-slate-900">Recent notifications</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5" data-testid="overview-recent-notifications">
            {stats.recent_notifications.length === 0 && (
              <p className="text-sm text-slate-400">No notifications logged yet.</p>
            )}
            {stats.recent_notifications.map((n) => (
              <div key={n.id} className="rounded-lg border border-[#E2E8F0] p-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className={cn("rounded-full border px-2 py-0.5 text-[10px] font-semibold", NOTIF_STYLES[n.type] ?? NOTIF_STYLES.handoff)}>
                    {NOTIF_LABELS[n.type] ?? n.type}
                  </span>
                  <span className="text-[10px] text-slate-400">{fmtTime(n.created_at.slice(11, 16))}</span>
                </div>
                <p className="mt-1 line-clamp-2 text-xs text-slate-600">{n.message}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card className="mt-5">
        <CardHeader>
          <CardTitle className="text-sm font-semibold text-slate-900">Today's schedule</CardTitle>
        </CardHeader>
        <CardContent>
          {stats.today_schedule.length === 0 ? (
            <p className="text-sm text-slate-400" data-testid="overview-empty-schedule">No appointments scheduled today.</p>
          ) : (
            <div className="divide-y divide-[#E2E8F0]" data-testid="overview-today-schedule">
              {stats.today_schedule.map((a) => (
                <div key={a.id} className="flex flex-wrap items-center gap-3 py-2.5">
                  <span className="w-20 font-mono text-xs font-bold text-slate-900">{fmtTime(a.time)}</span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-900">
                      {a.patient_name} <span className="text-slate-400">&middot; {a.doctor_name}</span>
                    </p>
                    <p className="text-xs text-slate-500">
                      {a.booking_ref} &middot; via {a.source}
                    </p>
                  </div>
                  <span className={cn("rounded-full border px-2 py-0.5 text-[11px] font-semibold", STATUS_STYLES[a.payment?.status ?? "pending"])}>
                    {a.payment ? `${a.payment.status} - ${inr(a.payment.amount)}` : inr(a.fee)}
                  </span>
                  <span className={cn("rounded-full border px-2 py-0.5 text-[11px] font-semibold", STATUS_STYLES[a.status])}>
                    {a.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
