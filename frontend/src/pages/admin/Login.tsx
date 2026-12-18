import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { KeyRound } from "lucide-react";
import { apiPost, ApiError } from "@/lib/api";
import { useAdmin, useBeginSession } from "@/lib/session";
import type { AdminUser } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const DEMO_EMAIL = "admin@novacare.in";
const DEMO_PASSWORD = "nova1234";

export default function AdminLogin() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const beginSession = useBeginSession();
  const navigate = useNavigate();
  const { data: user } = useAdmin();
  if (user) return <Navigate to="/admin" replace />;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const me = await apiPost<AdminUser>("/auth/login", {
        email,
        password,
      });
      await beginSession(me);
      toast.success(`Welcome back, ${me.name}`);
      navigate("/admin");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) toast.error("Invalid email or password.");
      else toast.error("Could not reach the server. Is the backend running?");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-svh items-center justify-center bg-[#F8FAFC] px-4" data-testid="admin-login-page">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="text-lg font-bold tracking-tight text-slate-900">
            Clinic<span className="text-[#0284C7]">Flow</span> - staff sign in
          </CardTitle>
          <CardDescription>NovaCare Family Clinic front desk (demo)</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-4" data-testid="admin-login-form">
            <div className="space-y-1.5">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@clinic.in"
                required
                data-testid="admin-login-email"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Password"
                required
                data-testid="admin-login-password"
              />
            </div>
            <Button type="submit" disabled={busy} className="w-full" data-testid="admin-login-submit">
              {busy ? "Signing in..." : "Sign in"}
            </Button>
          </form>
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3" data-testid="admin-login-demo-hint">
            <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-800">
              <KeyRound className="h-3.5 w-3.5" /> Demo credentials
            </p>
            <p className="mt-1 font-mono text-xs text-amber-900">
              {DEMO_EMAIL} / {DEMO_PASSWORD}
            </p>
            <button
              type="button"
              onClick={() => {
                setEmail(DEMO_EMAIL);
                setPassword(DEMO_PASSWORD);
              }}
              data-testid="admin-login-fill-demo"
              className="mt-2 text-xs font-semibold text-sky-700 underline underline-offset-2"
            >
              Fill demo credentials
            </button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
