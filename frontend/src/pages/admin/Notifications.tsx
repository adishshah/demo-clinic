import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { BellRing } from "lucide-react";
import { apiGet, apiPost, ApiError } from "@/lib/api";
import { fmtDateTime, NOTIF_LABELS, NOTIF_STYLES } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/admin/AdminShell";
import type { NotificationRow, ReminderDraft } from "@/lib/types";

export default function AdminNotifications() {
  const qc = useQueryClient();
  const { data: rows } = useQuery<NotificationRow[]>({
    queryKey: ["admin", "notifications"],
    queryFn: () => apiGet<NotificationRow[]>("/admin/notifications?limit=150"),
    refetchInterval: 6000,
  });

  async function previewReminders() {
    try {
      const drafts = await apiPost<ReminderDraft[]>("/admin/notifications/reminders/preview");
      toast.success(
        drafts.length
          ? `${drafts.length} reminder${drafts.length > 1 ? "s" : ""} drafted for tomorrow (preview only - nothing was sent)`
          : "No confirmed appointments tomorrow - nothing to remind"
      );
      qc.invalidateQueries({ queryKey: ["admin", "notifications"] });
    } catch (err) {
      toast.error(err instanceof ApiError ? "Could not draft reminders" : "Backend unreachable");
    }
  }

  return (
    <div>
      <PageHeader
        title="Notification log"
        subtitle="Every message the clinic WOULD send on WhatsApp - logged in-app, nothing delivered externally"
        action={
          <Button onClick={previewReminders} data-testid="preview-reminders-button">
            <BellRing className="h-4 w-4" /> Preview tomorrow's reminders
          </Button>
        }
      />
      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Type</TableHead>
                <TableHead>To</TableHead>
                <TableHead>Message</TableHead>
                <TableHead>Channel</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>When</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody data-testid="notifications-table-body">
              {(rows ?? []).map((n) => (
                <TableRow key={n.id} data-testid={`notification-row-${n.type}`}>
                  <TableCell>
                    <span className={cn("rounded-full border px-2 py-0.5 text-[11px] font-semibold", NOTIF_STYLES[n.type] ?? NOTIF_STYLES.handoff)}>
                      {NOTIF_LABELS[n.type] ?? n.type}
                    </span>
                  </TableCell>
                  <TableCell>
                    <p className="text-sm font-medium text-slate-900">{n.patient_name}</p>
                    <p className="font-mono text-xs text-slate-500">{n.phone}</p>
                  </TableCell>
                  <TableCell className="max-w-md">
                    <p className="text-xs leading-relaxed text-slate-600">{n.message}</p>
                  </TableCell>
                  <TableCell className="text-xs text-slate-500">{n.channel}</TableCell>
                  <TableCell className="text-xs font-medium text-slate-600">{n.status}</TableCell>
                  <TableCell className="text-xs text-slate-400">{fmtDateTime(n.created_at)}</TableCell>
                </TableRow>
              ))}
              {(rows ?? []).length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="py-10 text-center text-sm text-slate-400" data-testid="notifications-empty">
                    No notifications logged yet.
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
