import { useQuery } from "@tanstack/react-query";
import { NavLink, Outlet } from "react-router-dom";
import {
  BadgeIndianRupee,
  Bell,
  CalendarDays,
  CircleHelp,
  LayoutDashboard,
  LifeBuoy,
  LogOut,
  RefreshCcw,
  Stethoscope,
  Users,
} from "lucide-react";
import { toast } from "sonner";
import { apiGet, apiPost, ApiError } from "@/lib/api";
import { useEndSession } from "@/lib/session";
import { fmtDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useQueryClient } from "@tanstack/react-query";
import type { Stats } from "@/lib/types";

const NAV = [
  { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true, testid: "admin-nav-overview" },
  { to: "/admin/appointments", label: "Appointments", icon: CalendarDays, testid: "admin-nav-appointments" },
  { to: "/admin/patients", label: "Patients", icon: Users, testid: "admin-nav-patients" },
  { to: "/admin/doctors", label: "Doctors", icon: Stethoscope, testid: "admin-nav-doctors" },
  { to: "/admin/payments", label: "Payments", icon: BadgeIndianRupee, testid: "admin-nav-payments" },
  { to: "/admin/notifications", label: "Notifications", icon: Bell, testid: "admin-nav-notifications" },
  { to: "/admin/enquiries", label: "Enquiries", icon: LifeBuoy, testid: "admin-nav-enquiries", badge: "open_handoffs" as const },
  { to: "/admin/faqs", label: "FAQs", icon: CircleHelp, testid: "admin-nav-faqs" },
];

export function AdminShell({ user }: { user: { name: string; email: string } }) {
  const endSession = useEndSession();
  const qc = useQueryClient();
  const { data: stats } = useQuery<Stats>({
    queryKey: ["admin", "stats"],
    queryFn: () => apiGet<Stats>("/admin/stats"),
    refetchInterval: 5000,
  });

  async function resetDemo() {
    if (!window.confirm("Reset all demo data (appointments, payments, notifications) back to the seeded state?")) return;
    try {
      await apiPost("/admin/reset");
      qc.invalidateQueries();
      toast.success("Demo data reset to the seeded state");
    } catch (err) {
      toast.error(err instanceof ApiError ? "Reset failed." : "Backend unreachable - try again shortly.");
    }
  }

  return (
    <div className="min-h-svh bg-[#F8FAFC] lg:flex" data-testid="admin-shell">
      {/* dark navy sidebar (desktop) */}
      <aside className="sticky top-0 hidden h-svh w-60 shrink-0 flex-col bg-[#0B192C] px-3 py-5 lg:flex">
        <div className="px-3 pb-6">
          <p className="text-lg font-bold tracking-tight text-white">
            Clinic<span className="text-[#38BDF8]">Flow</span>
          </p>
          <p className="text-[11px] text-slate-400">by CengenAI &middot; NovaCare Family Clinic</p>
        </div>
        <nav className="flex-1 space-y-1">
          {NAV.map(({ to, label, icon: Icon, end, testid, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              data-testid={testid}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-[#1E293B] text-[#38BDF8]"
                    : "text-slate-300 hover:bg-[#132338] hover:text-white"
                )
              }
            >
              <Icon className="h-4 w-4" />
              {label}
              {badge && stats && stats[badge] > 0 && (
                <span
                  className="ml-auto rounded-full bg-rose-500 px-1.5 py-0.5 text-[10px] font-bold leading-none text-white"
                  data-testid={`${testid}-badge`}
                >
                  {stats[badge]}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="space-y-1 border-t border-[#1E293B] pt-4">
          <div className="px-3 pb-2">
            <p className="text-sm font-medium text-white" data-testid="admin-user-name">{user.name}</p>
            <p className="text-[11px] text-slate-400">{user.email}</p>
          </div>
          <button
            onClick={resetDemo}
            data-testid="admin-reset-demo-button"
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-amber-300 transition-colors hover:bg-[#132338]"
          >
            <RefreshCcw className="h-3.5 w-3.5" /> Reset demo data
          </button>
          <button
            onClick={() => endSession()}
            data-testid="admin-logout-button"
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-slate-300 transition-colors hover:bg-[#132338] hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign out
          </button>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        {/* top bar */}
        <header className="sticky top-0 z-20 border-b border-[#E2E8F0] bg-white/90 px-4 py-3 backdrop-blur sm:px-6">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <p className="text-sm font-bold lg:hidden">
                Clinic<span className="text-[#0284C7]">Flow</span>
              </p>
              <span
                className="hidden items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 sm:inline-flex"
                data-testid="admin-live-sync-badge"
              >
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />
                Live sync with patient chat
              </span>
              <span className="hidden rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-700 md:inline-flex">
                DEMO DATA - fictional clinic
              </span>
            </div>
            <p className="text-xs text-slate-500" data-testid="admin-topbar-date">
              {stats ? fmtDate(stats.today_date) : "\u00A0"}
            </p>
          </div>
          {/* mobile nav */}
          <nav className="mt-3 flex gap-1 overflow-x-auto pb-1 lg:hidden">
            {NAV.map(({ to, label, end, testid, badge }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                data-testid={`${testid}-mobile`}
                className={({ isActive }) =>
                  cn(
                    "whitespace-nowrap rounded-full px-3 py-1.5 text-xs font-semibold",
                    isActive ? "bg-[#0B192C] text-[#38BDF8]" : "bg-slate-100 text-slate-600"
                  )
                }
              >
                {label}
                {badge && stats && stats[badge] > 0 ? ` (${stats[badge]})` : ""}
              </NavLink>
            ))}
          </nav>
        </header>
        <main className="px-4 py-6 sm:px-6" data-testid="admin-content">
          <Outlet />
        </main>
        <footer className="px-6 pb-6 text-[11px] text-slate-400">
          ClinicFlow demo prototype by CengenAI - WhatsApp and payments are simulated. Fictional data only.
        </footer>
      </div>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
