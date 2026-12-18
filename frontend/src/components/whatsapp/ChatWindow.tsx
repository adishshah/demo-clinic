// The ClinicFlow patient chat - a WhatsApp-inspired assistant ("Flow") driven
// entirely by the backend conversational engine (lib/chatbot.py).

import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { RotateCcw, Send } from "lucide-react";
import { apiPost } from "@/lib/api";
import type { ChatCard, ChatResponse } from "@/lib/types";
import { chatClock } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ChatCardView } from "./ChatCards";

interface ChatMsg {
  id: number;
  from: "user" | "bot";
  text?: string;
  cards?: ChatCard[];
  ts: string;
  engine?: string;
}

const INTRO_TEXT =
  "Namaste! I'm Flow, the NovaCare Family Clinic assistant.\n\nI can book, reschedule or cancel appointments, check doctor availability and fees, share payment details and answer clinic questions.\n\nHow can I help you today?";

const WELCOME_QUICK = ["Book appointment", "Doctor availability", "Consultation fees", "Clinic timings", "Talk to staff"];

const SESSION_KEY = "clinicflow_session_id";

// crypto.randomUUID only exists on https/localhost; a clinic tablet on http://192.168.x.x needs a fallback.
function newSessionId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") return crypto.randomUUID();
  return "s-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 12);
}

let nextId = 1;

export default function ChatWindow({ className }: { className?: string }) {
  const [sessionId, setSessionId] = useState<string>(() => {
    if (typeof window === "undefined") return "server";
    let sid: string | null = null;
    try {
      sid = window.localStorage.getItem(SESSION_KEY);
    } catch {
      /* storage blocked: fall through to an in-memory session */
    }
    if (!sid) {
      sid = newSessionId();
      try {
        window.localStorage.setItem(SESSION_KEY, sid);
      } catch {
        /* ignore */
      }
    }
    return sid;
  });
  const [msgs, setMsgs] = useState<ChatMsg[]>([
    { id: nextId++, from: "bot", text: INTRO_TEXT, ts: new Date().toISOString() },
  ]);
  const [quick, setQuick] = useState<string[]>(WELCOME_QUICK);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [typing, setTyping] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const qc = useQueryClient();

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [msgs, typing]);

  async function send(text: string) {
    const t = text.trim();
    if (!t || busy) return;
    setInput("");
    setMsgs((m) => [...m, { id: nextId++, from: "user", text: t, ts: new Date().toISOString() }]);
    setBusy(true);
    setTyping(true);
    const started = Date.now();
    try {
      const res = await apiPost<ChatResponse>("/chat", { session_id: sessionId, message: t });
      // let the typing indicator read naturally even on a fast response
      await new Promise((r) => setTimeout(r, Math.max(0, 550 - (Date.now() - started))));
      setMsgs((m) => [
        ...m,
        { id: nextId++, from: "bot", text: res.reply, cards: res.cards, ts: new Date().toISOString(), engine: res.engine },
      ]);
      setQuick(res.quick_replies);
      // Live sync: booking/cancel/payment replies change clinic data the dashboard shows.
      if (res.cards.some((c) => ["booking", "payment"].includes(c.type)) || /cancel/i.test(res.reply)) {
        qc.invalidateQueries({ queryKey: ["summary"] });
        qc.invalidateQueries({ queryKey: ["admin"] });
      }
    } catch {
      setMsgs((m) => [
        ...m,
        {
          id: nextId++,
          from: "bot",
          text: "I couldn't reach the clinic server just now. Please check that the demo backend is running and try again in a moment.",
          ts: new Date().toISOString(),
        },
      ]);
      setQuick(WELCOME_QUICK);
    } finally {
      setBusy(false);
      setTyping(false);
    }
  }

  // Fresh conversation: a new server-side session (old flow state is abandoned) and a clean timeline.
  function resetConversation() {
    const sid = newSessionId();
    try {
      window.localStorage.setItem(SESSION_KEY, sid);
    } catch {
      /* ignore */
    }
    setSessionId(sid);
    setMsgs([{ id: nextId++, from: "bot", text: INTRO_TEXT, ts: new Date().toISOString() }]);
    setQuick(WELCOME_QUICK);
    setInput("");
    setBusy(false);
    setTyping(false);
  }

  function onPaid(card: ChatCard) {
    setMsgs((m) =>
      m.map((msg) => ({
        ...msg,
        cards: msg.cards?.map((c) =>
          c === card ? { ...card, payload: { ...card.payload, status: "paid" } } : c
        ),
      }))
    );
  }

  return (
    <div className={cn("flex h-full flex-col overflow-hidden bg-white", className)}>
      {/* scrollable timeline */}
      <div ref={scrollRef} className="cf-scroll cf-chat-bg flex-1 space-y-2.5 overflow-y-auto px-3 py-4 sm:px-4">
        {msgs.map((m) => (
          <motion.div
            key={m.id}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            className={cn("flex", m.from === "user" ? "justify-end" : "justify-start")}
          >
            <div className="max-w-[85%] space-y-2">
              {m.text && (
                <div
                  className={cn(
                    "rounded-xl px-3 py-2 text-sm leading-relaxed shadow-sm",
                    m.from === "user"
                      ? "rounded-tr-sm bg-[#D9FDD3] text-[#111B21]"
                      : "rounded-tl-sm bg-white text-[#111B21]"
                  )}
                  data-testid={m.from === "user" ? "chat-bubble-user" : "chat-bubble-bot"}
                >
                  <span className="whitespace-pre-wrap">{m.text}</span>
                  <span className="ml-2 align-bottom text-[10px] text-[#667781]">{chatClock(m.ts)}</span>
                </div>
              )}
              {m.cards?.map((c, i) => (
                <ChatCardView key={`${m.id}-${i}`} card={c} onAction={send} onPaid={onPaid} />
              ))}
            </div>
          </motion.div>
        ))}
        {typing && (
          <div className="flex justify-start" data-testid="chat-typing-indicator">
            <div className="cf-typing rounded-xl rounded-tl-sm bg-white px-3 py-2.5 shadow-sm">
              <span /><span /><span />
            </div>
          </div>
        )}
      </div>

      {/* quick replies + reset */}
      <div className="flex items-start gap-1.5 border-t border-[#E9EDEF] bg-[#F0F2F5] px-3 py-2" data-testid="chat-quick-replies">
        <div className="flex flex-1 flex-wrap gap-1.5">
          {quick.map((q) => (
            <button
              key={q}
              onClick={() => send(q)}
              disabled={busy}
              data-testid={`chat-quick-${q.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "")}`}
              className="rounded-full border border-[#E9EDEF] bg-white px-3 py-1.5 text-xs font-medium text-[#008069] transition-colors hover:bg-[#008069]/10 disabled:opacity-50"
            >
              {q}
            </button>
          ))}
        </div>
        <button
          onClick={resetConversation}
          title="Start a new conversation"
          data-testid="chat-reset-button"
          className="inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1.5 text-[11px] font-semibold text-[#667781] transition-colors hover:bg-white hover:text-[#008069]"
        >
          <RotateCcw className="h-3 w-3" /> Reset
        </button>
      </div>

      {/* input row */}
      <form
        className="flex items-center gap-2 bg-[#F0F2F5] px-3 py-2.5"
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type a message"
          data-testid="chat-input"
          className="h-10 flex-1 rounded-full bg-white px-4 text-sm text-[#111B21] outline-none placeholder:text-[#667781] focus:ring-2 focus:ring-[#008069]/30"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          data-testid="chat-send-button"
          aria-label="Send message"
          className="flex h-10 w-10 items-center justify-center rounded-full bg-[#008069] text-white transition-colors hover:bg-[#00785C] disabled:opacity-40"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
