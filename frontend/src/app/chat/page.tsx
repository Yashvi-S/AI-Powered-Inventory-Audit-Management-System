"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import AppShell from "@/components/AppShell";
import { api, WS_BASE } from "@/lib/api";
import { useAuthStore } from "@/lib/authStore";
import { genSessionId } from "@/lib/utils";
import toast from "react-hot-toast";
import {
  Send, Bot, User as UserIcon, Loader2, ThumbsUp, ThumbsDown,
  Code, Sparkles, Database, ChevronDown, ChevronUp, RefreshCcw,
} from "lucide-react";
import clsx from "clsx";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sql_used?: string;
  data?: any[];
  suggestions?: string[];
  in_context?: boolean;
  feedback?: "up" | "down" | null;
}

const SAMPLE_PROMPTS = [
  "Show all critical discrepancies in Mumbai warehouse",
  "Which SKUs have repeated audit failures?",
  "What is the current audit completion percentage?",
  "Generate today's audit summary",
  "Which warehouse has the highest stock variance?",
  "Show high-value missing inventory",
];

export default function ChatPage() {
  const { token, hydrated, user } = useAuthStore();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [progress, setProgress] = useState<string>("");
  const [sessionId] = useState(() => genSessionId());
  const wsRef = useRef<WebSocket | null>(null);
  const wsReadyRef = useRef(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  // Connect WS once on mount
  useEffect(() => {
    if (!hydrated || !token) return;
    const ws = new WebSocket(`${WS_BASE}/ws/${sessionId}?token=${token}`);
    wsRef.current = ws;

    ws.onopen = () => {
      wsReadyRef.current = true;
    };
    ws.onmessage = (e) => {
      try {
        const evt = JSON.parse(e.data);
        if (evt.type === "chat_progress") {
          const stage = evt.data?.stage || evt.stage;
          const stageMap: Record<string, string> = {
            understanding_query: "Understanding your question…",
            querying_database: "Querying the database…",
            generating_insights: "Generating AI insights…",
            complete: "",
          };
          setProgress(stageMap[stage] ?? evt.message ?? "Working…");
        }
      } catch {
        // ignore non-JSON
      }
    };
    ws.onerror = () => {
      wsReadyRef.current = false;
    };
    ws.onclose = () => {
      wsReadyRef.current = false;
    };

    return () => {
      try {
        ws.close();
      } catch {}
    };
  }, [hydrated, token, sessionId]);

  // Load history once
  useEffect(() => {
    if (!hydrated || !token) return;
    api
      .get(`/api/chat/history?session_id=${sessionId}`)
      .then((r) => {
        const hist = r.data?.history || r.data?.messages || [];
        if (hist.length === 0) return;
        setMessages(
          hist.map((m: any, i: number) => ({
            id: `hist-${i}`,
            role: m.role,
            content: m.content,
          })),
        );
      })
      .catch(() => {
        // silent
      });
  }, [hydrated, token, sessionId]);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, progress]);

  const sendMessage = useCallback(
    async (text: string) => {
      if (!text.trim() || sending) return;

      // Wait briefly for WS to be ready (pattern: WS opens before REST POST)
      let waits = 0;
      while (!wsReadyRef.current && waits < 10) {
        await new Promise((r) => setTimeout(r, 100));
        waits++;
      }

      const userMsg: Message = {
        id: `u-${Date.now()}`,
        role: "user",
        content: text,
      };
      setMessages((prev) => [...prev, userMsg]);
      setInput("");
      setSending(true);
      setProgress("Understanding your question…");

      try {
        // Build short history for the LLM (last 10 turns)
        const history = messages.slice(-10).map((m) => ({
          role: m.role,
          content: m.content,
        }));

        const r = await api.post("/api/chat", {
          message: text,
          session_id: sessionId,
          history,
        });

        const ai: Message = {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: r.data.response,
          sql_used: r.data.sql_used,
          data: r.data.data,
          suggestions: r.data.suggestions,
          in_context: r.data.in_context,
          feedback: null,
        };
        setMessages((prev) => [...prev, ai]);
      } catch (e: any) {
        toast.error(e?.response?.data?.detail || "Chat failed");
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            role: "assistant",
            content:
              "Sorry, I ran into an error answering that. Please try again or rephrase.",
          },
        ]);
      } finally {
        setSending(false);
        setProgress("");
      }
    },
    [sending, messages, sessionId],
  );

  const submitFeedback = async (msgId: string, rating: "up" | "down") => {
    setMessages((prev) =>
      prev.map((m) => (m.id === msgId ? { ...m, feedback: rating } : m)),
    );
    try {
      await api.post("/api/chat/feedback", {
        message_id: msgId,
        rating,
      });
      toast.success("Feedback recorded");
    } catch {
      // silent
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col h-[calc(100vh-3rem)]">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-6 h-6 text-brand-600" />
              AI Audit Assistant
            </h1>
            <p className="text-sm text-slate-500">
              Ask anything about your inventory, audits, or discrepancies in plain English.
            </p>
          </div>
          <button
            onClick={() => {
              setMessages([]);
              toast.success("Chat cleared");
            }}
            className="btn-secondary text-xs flex items-center gap-2"
          >
            <RefreshCcw className="w-3.5 h-3.5" /> Clear
          </button>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto card p-4 mb-4 space-y-4">
          {messages.length === 0 && (
            <div className="text-center py-8">
              <Bot className="w-12 h-12 mx-auto text-brand-300 mb-3" />
              <h3 className="font-semibold text-slate-700 mb-1">
                Hi {user?.full_name || user?.username || "there"}!
              </h3>
              <p className="text-sm text-slate-500 mb-6 max-w-md mx-auto">
                I can help you query inventory, analyze discrepancies, and generate
                audit insights. Try one of these prompts:
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-w-2xl mx-auto">
                {SAMPLE_PROMPTS.map((p, i) => (
                  <button
                    key={i}
                    onClick={() => sendMessage(p)}
                    className="text-left text-sm px-3 py-2 rounded-lg border border-slate-200 hover:border-brand-300 hover:bg-brand-50 transition"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <MessageBubble
              key={m.id}
              message={m}
              onFeedback={submitFeedback}
              onSuggestionClick={sendMessage}
            />
          ))}

          {progress && (
            <div className="flex gap-3 items-start animate-fade-in">
              <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center flex-shrink-0">
                <Bot className="w-4 h-4 text-brand-600" />
              </div>
              <div className="bg-slate-50 rounded-2xl px-4 py-2 flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin text-brand-600" />
                <span className="text-sm text-slate-600">{progress}</span>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div className="card flex gap-2 items-center p-2">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage(input);
              }
            }}
            placeholder="Ask about inventory, audits, discrepancies..."
            rows={1}
            className="input resize-none flex-1 max-h-32"
            disabled={sending}
          />
          <button
            onClick={() => sendMessage(input)}
            disabled={sending || !input.trim()}
            className="btn-primary flex gap-2 items-center"
          >
            {sending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            Send
          </button>
        </div>
      </div>
    </AppShell>
  );
}

/* ---------- message bubble ---------- */
function MessageBubble({
  message,
  onFeedback,
  onSuggestionClick,
}: {
  message: Message;
  onFeedback: (id: string, r: "up" | "down") => void;
  onSuggestionClick: (s: string) => void;
}) {
  const [showSql, setShowSql] = useState(false);
  const [showData, setShowData] = useState(true);
  const isUser = message.role === "user";

  if (isUser) {
    return (
      <div className="flex gap-3 items-start justify-end">
        <div className="bg-brand-600 text-white rounded-2xl rounded-tr-sm px-4 py-2 max-w-[75%]">
          <p className="text-sm whitespace-pre-wrap">{message.content}</p>
        </div>
        <div className="w-8 h-8 rounded-full bg-slate-200 flex items-center justify-center flex-shrink-0">
          <UserIcon className="w-4 h-4 text-slate-600" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex gap-3 items-start">
      <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center flex-shrink-0">
        <Bot className="w-4 h-4 text-brand-600" />
      </div>
      <div className="flex-1 max-w-[85%]">
        <div className="bg-slate-50 rounded-2xl rounded-tl-sm px-4 py-3">
          <p className="text-sm text-slate-800 whitespace-pre-wrap">{message.content}</p>

          {/* SQL collapsible */}
          {message.sql_used && (
            <div className="mt-3 border-t border-slate-200 pt-2">
              <button
                onClick={() => setShowSql((s) => !s)}
                className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-700"
              >
                <Code className="w-3 h-3" />
                <span>SQL used</span>
                {showSql ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              </button>
              {showSql && (
                <pre className="mt-2 bg-slate-900 text-emerald-300 text-xs rounded-lg p-3 overflow-x-auto">
                  {message.sql_used}
                </pre>
              )}
            </div>
          )}

          {/* Data table */}
          {message.data && message.data.length > 0 && (
            <div className="mt-3 border-t border-slate-200 pt-2">
              <button
                onClick={() => setShowData((s) => !s)}
                className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-700 mb-2"
              >
                <Database className="w-3 h-3" />
                <span>
                  {message.data.length} row{message.data.length === 1 ? "" : "s"} returned
                </span>
                {showData ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              </button>
              {showData && (
                <div className="overflow-x-auto rounded-lg border border-slate-200 max-h-96">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-100 sticky top-0">
                      <tr>
                        {Object.keys(message.data[0]).map((k) => (
                          <th
                            key={k}
                            className="text-left px-2 py-1.5 font-medium text-slate-600 whitespace-nowrap"
                          >
                            {k}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {message.data.slice(0, 50).map((row, i) => (
                        <tr key={i} className="border-t border-slate-100">
                          {Object.entries(row).map(([k, v]) => (
                            <td key={k} className="px-2 py-1.5 text-slate-700 whitespace-nowrap">
                              {v === null || v === undefined
                                ? "—"
                                : typeof v === "object"
                                ? JSON.stringify(v)
                                : String(v)}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {message.data.length > 50 && (
                    <div className="text-xs text-slate-500 px-2 py-1 bg-slate-50 border-t border-slate-200">
                      Showing first 50 of {message.data.length} rows
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Suggestions */}
        {message.suggestions && message.suggestions.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-2">
            <span className="text-xs text-slate-400 self-center">Suggested actions:</span>
            {message.suggestions.map((s, i) => (
              <button
                key={i}
                onClick={() => onSuggestionClick(s)}
                className="text-xs px-2.5 py-1 rounded-full border border-brand-200 text-brand-700 hover:bg-brand-50 transition"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        {/* Feedback */}
        <div className="mt-2 flex gap-1">
          <button
            onClick={() => onFeedback(message.id, "up")}
            className={clsx(
              "p-1 rounded transition",
              message.feedback === "up"
                ? "text-emerald-600 bg-emerald-50"
                : "text-slate-400 hover:text-slate-600",
            )}
            disabled={!!message.feedback}
            aria-label="Helpful"
          >
            <ThumbsUp className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => onFeedback(message.id, "down")}
            className={clsx(
              "p-1 rounded transition",
              message.feedback === "down"
                ? "text-rose-600 bg-rose-50"
                : "text-slate-400 hover:text-slate-600",
            )}
            disabled={!!message.feedback}
            aria-label="Not helpful"
          >
            <ThumbsDown className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
