import { Link } from "react-router-dom";
import { LayoutDashboard } from "lucide-react";
import ChatWindow from "@/components/whatsapp/ChatWindow";

// Full-screen WhatsApp-style patient experience, branded as a ClinicFlow demo.
export default function PatientChat() {
  return (
    <div className="flex h-svh flex-col bg-[#EFEAE2]" data-testid="patient-page">
      <div className="flex items-center gap-3 bg-[#008069] px-4 py-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white/20 text-sm font-bold text-white">
          NC
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-white">NovaCare Family Clinic</p>
          <p className="text-[11px] text-emerald-100">Flow assistant &middot; online</p>
        </div>
        <Link
          to="/admin"
          data-testid="patient-to-admin-link"
          className="hidden items-center gap-1.5 rounded-lg border border-white/30 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-white/10 sm:inline-flex"
        >
          <LayoutDashboard className="h-3.5 w-3.5" /> Clinic dashboard
        </Link>
      </div>
      <div className="bg-amber-100 px-4 py-1.5 text-center text-[11px] font-semibold text-amber-800" data-testid="patient-demo-banner">
        ClinicFlow demo - simulated WhatsApp chat, no real messages are sent
      </div>
      <div className="flex-1">
        <ChatWindow />
      </div>
    </div>
  );
}
