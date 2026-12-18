// Auth session for the ClinicFlow admin dashboard (cookie-based, httpOnly).
// lib/session owns the react-query cache at session boundaries: beginSession()
// refetches after login, endSession() clears cached data before handing the
// browser to the next user (prevents the previous admin's data leaking).

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiPost, ApiError } from "@/lib/api";
import type { AdminUser } from "@/lib/types";

async function fetchMe(): Promise<AdminUser | null> {
  try {
    return await apiGet<AdminUser>("/auth/me");
  } catch (err) {
    if (err instanceof ApiError && (err.status === 401 || err.status >= 500)) return null;
    return null; // network failure (e.g. static preview): treat as signed out
  }
}

export function useAdmin() {
  return useQuery<AdminUser | null>({
    queryKey: ["admin"],
    queryFn: fetchMe,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });
}

export function useBeginSession() {
  const qc = useQueryClient();
  return async (user: AdminUser) => {
    qc.setQueryData(["admin"], user);
    await qc.invalidateQueries();
  };
}

export function useEndSession() {
  const qc = useQueryClient();
  return async () => {
    try {
      await apiPost("/auth/logout");
    } catch {
      // cookie may already be gone; clear locally regardless
    }
    qc.clear();
  };
}
