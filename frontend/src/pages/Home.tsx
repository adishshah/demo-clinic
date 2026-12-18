import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BadgeIndianRupee,
  Bell,
  CalendarCheck2,
  LayoutDashboard,
  MessageSquareText,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import { apiGet } from "@/lib/api";
import type { PublicSummary } from "@/lib/types";
import ChatWindow from "@/components/whatsapp/ChatWindow";

// Public, backend-backed summary strip. Degrades silently when the backend is
// unreachable (static preview) - the page shell must never gate on a fetch.
function LiveStrip() {
  const { data } = useQuery<PublicSummary>({
    queryKey: ["summary"],
    queryFn: () => apiGet<PublicSummary>("/clinic/summary"),
    refetchInterval: 5000,
    retry: false,
  });
  if (!data) return <div className="h-16" />;
  return (
    <div className="flex flex-wrap items-center gap-x-8 gap-y-2" data-testid="home-live-strip">
      <span className="text-sm text-slate-500">
        <span className="font-bold text-slate-900" data-testid="home-live-doctors">{data.doctors}</span> doctors on staff
      </span>
      <span className="text-sm text-slate-500">
        <span className="font-bold text-slate-900" data-testid="home-live-today">{data.today_appointments}</span> appointments today
      </span>
      <span className="text-sm text-slate-500">
        assistant engine: <span className="font-semibold text-sky-700" data-testid="home-live-engine">{data.ai_engine}</span>
      </span>
      <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700">
        DEMO DATA - fictional clinic
      </span>
    </div>
  );
}

const FEATURES = [
  {
    icon: MessageSquareText,
    title: "WhatsApp-style patient chat",
    text: "Patients book, cancel and reschedule in a chat they already know how to use - no app install, no login.",
  },
  {
    icon: CalendarCheck2,
    title: "Zero double-bookings",
    text: "Every slot is validated server-side and at the database level, across chat, dashboard and API.",
  },
  {
    icon: BadgeIndianRupee,
    title: "Payment tracking",
    text: "Consultation fees with pending/paid status and references. Simulated end to end - clearly labelled.",
  },
  {
    icon: Bell,
    title: "Notification audit log",
    text: "Confirmations, cancellations, reminders and handoffs logged the way they would go out on WhatsApp.",
  },
];

export default function Home() {
  return (
    <div className="min-h-svh bg-[#F8FAFC]">
      <header className="border-b border-[#E2E8F0] bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <div>
            <p className="text-lg font-bold tracking-tight text-slate-900">
              Clinic<span className="text-[#0284C7]">Flow</span>
            </p>
            <p className="text-[11px] text-slate-500">by CengenAI - AI-powered clinic automation</p>
          </div>
          <nav className="flex items-center gap-2 sm:gap-3">
            <Link
              to="/patient"
              data-testid="home-nav-patient"
              className="rounded-lg border border-[#E2E8F0] px-3 py-1.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
            >
              Patient demo
            </Link>
            <Link
              to="/admin"
              data-testid="home-nav-admin"
              className="rounded-lg bg-[#0F172A] px-3 py-1.5 text-sm font-semibold text-white transition-colors hover:bg-[#1E293B]"
            >
              Admin dashboard
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 sm:px-6">
        {/* hero: pitch left, live chat right */}
        <section className="grid items-start gap-10 py-10 lg:grid-cols-2 lg:py-14">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-700">
              <Sparkles className="h-3.5 w-3.5" /> ClinicFlow demo prototype
            </span>
            <h1 className="mt-4 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
              Run your clinic front desk on
              <span className="text-[#0284C7]"> autopilot</span>
            </h1>
            <p className="mt-4 max-w-lg text-base leading-relaxed text-slate-600">
              ClinicFlow answers patients on WhatsApp-style chat, books the slot, prevents
              double-bookings, tracks consultation fees and keeps your front desk in sync -
              the same moment it happens.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                to="/patient"
                data-testid="home-cta-patient"
                className="inline-flex items-center gap-2 rounded-lg bg-[#0F172A] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1E293B]"
              >
                Try the patient experience <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/admin"
                data-testid="home-cta-admin"
                className="inline-flex items-center gap-2 rounded-lg border border-[#E2E8F0] bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition-colors hover:bg-slate-50"
              >
                <LayoutDashboard className="h-4 w-4" /> Open the clinic dashboard
              </Link>
            </div>
            <div className="mt-8 border-t border-[#E2E8F0] pt-5">
              <LiveStrip />
            </div>
          </div>

          {/* phone frame with the real assistant */}
          <div className="mx-auto w-full max-w-sm" data-testid="home-chat-frame">
            <div className="overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-xl">
              <div className="flex items-center gap-3 bg-[#008069] px-4 py-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-full bg-white/20 text-sm font-bold text-white">
                  NC
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold text-white">NovaCare Family Clinic</p>
                  <p className="text-[11px] text-emerald-100">Flow assistant &middot; online</p>
                </div>
              </div>
              <div className="bg-amber-100 px-4 py-1.5 text-center text-[11px] font-semibold text-amber-800">
                DEMO - simulated WhatsApp chat, no real messages are sent
              </div>
              <div className="h-[460px]">
                <ChatWindow />
              </div>
            </div>
            <p className="mt-2 text-center text-[11px] text-slate-400">
              Live assistant - every booking lands in the admin dashboard instantly
            </p>
          </div>
        </section>

        {/* features */}
        <section className="border-t border-[#E2E8F0] py-12">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">What ClinicFlow automates</h2>
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <div key={title} className="rounded-xl border border-[#E2E8F0] bg-white p-5 shadow-sm">
                <Icon className="h-5 w-5 text-[#0284C7]" />
                <h3 className="mt-3 text-base font-semibold text-slate-900">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-600">{text}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-[#E2E8F0] bg-white py-6">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 text-xs text-slate-500 sm:px-6">
          <span>
            A demo prototype by <span className="font-semibold">CengenAI</span> (cengenai.in) - AI automation &amp; ERPNext
            implementation
          </span>
          <span className="inline-flex items-center gap-1">
            <Stethoscope className="h-3.5 w-3.5" /> Fictional clinic, fictional data, simulated payments
          </span>
        </div>
      </footer>
    </div>
  );
}
