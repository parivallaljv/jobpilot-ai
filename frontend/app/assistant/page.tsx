"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "@/services/api";
import { Banner, Button, Chip, Icon, cx, inputCls } from "@/components/ui";

interface Source { ref: number; section: string; relevance: number; text: string }
interface Reply { thread_id: string; reply: string; pending_confirmation: { name: string; args: Record<string, unknown> }[] | null; sources: Source[] }
interface Msg { role: "user" | "ai"; text: string; sources?: Source[]; error?: boolean }

const PROMPTS = ["Find my best jobs today", "Which skill should I improve?", "Show my upcoming interviews", "Find jobs requiring FastAPI and RAG", "Save my top three matching jobs", "What experience do I have with RAG?"];

export default function Assistant() {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [thread, setThread] = useState<string | undefined>();
  const [pending, setPending] = useState<Reply["pending_confirmation"]>(null);
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, pending, busy]);

  async function call(path: string, body: object) {
    setBusy(true);
    try {
      const r = await api<Reply>(path, { method: "POST", body: JSON.stringify(body) });
      setThread(r.thread_id); setPending(r.pending_confirmation);
      if (r.reply) setMsgs((m) => [...m, { role: "ai", text: r.reply, sources: r.sources }]);
    } catch (e) { setMsgs((m) => [...m, { role: "ai", text: (e as Error).message, error: true }]); }
    setBusy(false);
  }
  const send = (text = input) => {
    const t = text.trim(); if (!t || busy || pending) return;
    setMsgs((m) => [...m, { role: "user", text: t }]); setInput(""); call("/ai/chat", { message: t, thread_id: thread });
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)] lg:h-[calc(100vh-4rem)] gap-4">
      <header className="flex items-start justify-between gap-3">
        <div><h1 className="t-h1">AI assistant</h1><p className="text-on-surface-variant">Ask about your jobs, applications and experience. Changes always need your approval.</p></div>
        {msgs.length > 0 && <Button variant="secondary" icon="add_comment" onClick={() => { setMsgs([]); setThread(undefined); setPending(null); }}>New chat</Button>}
      </header>

      <div className="flex-1 overflow-y-auto rounded-card border border-outline-variant bg-surface-container-lowest p-5 flex flex-col gap-4">
        {!msgs.length && (
          <div className="m-auto text-center flex flex-col items-center gap-4 max-w-xl">
            <span className="grid place-items-center w-12 h-12 rounded-card bg-primary-container text-on-primary-container"><Icon name="forum" className="!text-[26px]" /></span>
            <p className="t-h2">What would you like to know?</p>
            <div className="flex flex-wrap justify-center gap-2">{PROMPTS.map((p) => <button key={p} onClick={() => send(p)} className="rounded-full border border-outline-variant px-3.5 py-1.5 t-label hover:bg-surface-container-low transition-colors duration-100">{p}</button>)}</div>
          </div>)}
        {msgs.map((m, i) => (
          <div key={i} className={cx("flex flex-col gap-1.5 enter", m.role === "user" ? "items-end" : "items-start")}>
            {m.error ? <Banner tone="error" title="Assistant error">{m.text}</Banner> : (
              <p className={cx("max-w-[75ch] whitespace-pre-wrap rounded-card px-4 py-3", m.role === "user" ? "bg-primary text-on-primary" : "bg-surface-container-low")}>{m.text}</p>)}
            {m.sources && m.sources.length > 0 && (
              <details className="max-w-[75ch] t-small text-on-surface-variant"><summary className="cursor-pointer t-label-sm">{m.sources.length} sources from your profile</summary>
                <ul className="mt-1.5 flex flex-col gap-1.5">{m.sources.map((s) => <li key={s.ref}><Chip>[{s.ref}] {s.section}</Chip> <span className="t-mono">{s.relevance}</span> {s.text}…</li>)}</ul></details>)}
          </div>))}
        {busy && <p className="flex items-center gap-2 text-on-surface-variant"><Icon name="progress_activity" className="spin" />Thinking… this can take up to a couple of minutes.</p>}
        {pending && thread && (
          <Banner tone="warning" title="Confirm action">
            <ul className="mb-3">{pending.map((p, i) => <li key={i} className="t-mono">{p.name}({Object.entries(p.args).filter(([k]) => k !== "confirm").map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(", ")})</li>)}</ul>
            <div className="flex gap-2"><Button icon="check" disabled={busy} onClick={() => call("/ai/chat/confirm", { thread_id: thread, approve: true })}>Approve</Button><Button variant="secondary" icon="close" disabled={busy} onClick={() => call("/ai/chat/confirm", { thread_id: thread, approve: false })}>Decline</Button></div>
          </Banner>)}
        <div ref={end} />
      </div>

      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <input className={inputCls} placeholder={pending ? "Approve or decline the action above first" : "Ask anything about your job search…"} value={input} disabled={busy || !!pending} onChange={(e) => setInput(e.target.value)} />
        <Button icon="send" disabled={busy || !!pending || !input.trim()}>Send</Button>
      </form>
    </div>
  );
}
