import { Navigate, Outlet } from "react-router-dom";
import { useAdmin } from "@/lib/session";
import { AdminShell } from "./AdminShell";

// Gates every /admin/* route on a valid staff cookie session.
export function ProtectedAdmin() {
  const { data: user, isLoading } = useAdmin();
  if (isLoading) {
    return (
      <div className="flex min-h-svh items-center justify-center bg-[#F8FAFC] text-sm text-slate-500">
        Checking your session...
      </div>
    );
  }
  if (!user) return <Navigate to="/admin/login" replace />;
  return <AdminShell user={user} />;
}
