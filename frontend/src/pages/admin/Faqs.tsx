import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { apiDelete, apiGet, apiPost, apiPut, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { PageHeader } from "@/components/admin/AdminShell";
import type { AdminFaq } from "@/lib/types";

export default function AdminFaqs() {
  const qc = useQueryClient();
  const { data: faqs, isLoading } = useQuery<AdminFaq[]>({
    queryKey: ["admin", "faqs"],
    queryFn: () => apiGet<AdminFaq[]>("/admin/faqs"),
  });
  const [editing, setEditing] = useState<AdminFaq | "new" | null>(null);
  const [deleting, setDeleting] = useState<AdminFaq | null>(null);

  async function remove(faq: AdminFaq) {
    try {
      await apiDelete(`/admin/faqs/${faq.id}`);
      toast.success("FAQ deleted - the assistant will no longer use it");
      qc.invalidateQueries({ queryKey: ["admin", "faqs"] });
      setDeleting(null);
    } catch (err) {
      toast.error(errorMessage(err, "Could not delete FAQ"));
    }
  }

  return (
    <div>
      <PageHeader
        title="FAQs"
        subtitle="Answers the patient assistant gives. Questions it cannot match go to the Enquiries queue."
        action={
          <Button onClick={() => setEditing("new")} data-testid="add-faq-button">
            <Plus className="h-4 w-4" /> Add FAQ
          </Button>
        }
      />
      <div className="space-y-3" data-testid="faq-list">
        {(faqs ?? []).map((f) => (
          <Card key={f.id} data-testid={`faq-item-${f.id}`}>
            <CardContent className="flex flex-wrap items-start justify-between gap-3 p-4">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-bold text-slate-900">{f.question}</p>
                  <span className="rounded-full bg-sky-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-sky-700">
                    {f.category}
                  </span>
                </div>
                <p className="mt-1 text-sm text-slate-600">{f.answer}</p>
                <p className="mt-1.5 text-[11px] text-slate-400">
                  Matches on: {f.keywords ? f.keywords.split(",").join(", ") : "question wording only"}
                </p>
              </div>
              <div className="flex gap-1.5">
                <Button size="sm" variant="outline" onClick={() => setEditing(f)} data-testid={`edit-faq-${f.id}`}>
                  <Pencil className="h-3.5 w-3.5" /> Edit
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setDeleting(f)} data-testid={`delete-faq-${f.id}`}>
                  <Trash2 className="h-3.5 w-3.5 text-rose-600" /> Delete
                </Button>
              </div>
            </CardContent>
          </Card>
        ))}
        {!isLoading && (faqs ?? []).length === 0 && (
          <p className="rounded-xl border border-dashed border-slate-300 py-12 text-center text-sm text-slate-400" data-testid="faqs-empty">
            No FAQs yet. Add one and the patient assistant will start answering it.
          </p>
        )}
      </div>

      {editing && <FaqDialog faq={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}

      <Dialog open={!!deleting} onOpenChange={(o) => !o && setDeleting(null)}>
        <DialogContent data-testid="faq-delete-dialog">
          <DialogHeader>
            <DialogTitle>Delete this FAQ?</DialogTitle>
            <DialogDescription>{deleting?.question}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleting(null)}>Keep it</Button>
            <Button onClick={() => deleting && remove(deleting)} data-testid="faq-delete-confirm">Delete FAQ</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function FaqDialog({ faq, onClose }: { faq: AdminFaq | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [question, setQuestion] = useState(faq?.question ?? "");
  const [answer, setAnswer] = useState(faq?.answer ?? "");
  const [keywords, setKeywords] = useState(faq?.keywords ?? "");
  const [category, setCategory] = useState(faq?.category ?? "general");
  const [busy, setBusy] = useState(false);
  const valid = question.trim().length >= 5 && answer.trim().length >= 3;

  async function save() {
    setBusy(true);
    const body = { question, answer, keywords, category: category.trim() || "general" };
    try {
      if (faq) await apiPut(`/admin/faqs/${faq.id}`, body);
      else await apiPost("/admin/faqs", body);
      toast.success(faq ? "FAQ updated" : "FAQ added - the assistant can answer it now");
      qc.invalidateQueries({ queryKey: ["admin", "faqs"] });
      onClose();
    } catch (err) {
      toast.error(errorMessage(err, "Could not save FAQ"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-lg" data-testid="faq-dialog">
        <DialogHeader>
          <DialogTitle>{faq ? "Edit FAQ" : "Add FAQ"}</DialogTitle>
          <DialogDescription>Patients get this answer when their message matches.</DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor="faq-q">Question</Label>
            <Input id="faq-q" value={question} onChange={(e) => setQuestion(e.target.value)} data-testid="faq-question-input" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="faq-a">Answer</Label>
            <Textarea id="faq-a" rows={4} value={answer} onChange={(e) => setAnswer(e.target.value)} data-testid="faq-answer-input" />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="faq-k">Match words (comma separated)</Label>
              <Input id="faq-k" value={keywords} placeholder="parking, valet, car" onChange={(e) => setKeywords(e.target.value)} data-testid="faq-keywords-input" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="faq-c">Category</Label>
              <Input id="faq-c" value={category} onChange={(e) => setCategory(e.target.value)} data-testid="faq-category-input" />
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button onClick={save} disabled={busy || !valid} data-testid="faq-save-button">
            {busy ? "Saving..." : "Save FAQ"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
