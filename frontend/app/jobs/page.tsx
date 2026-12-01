"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/services/api";
import { AiProgress, Banner, Button, Card, Chip, Empty, ScoreBadge, SectionHead, Tabs, fmtDate, inputCls } from "@/components/ui";
import type { Job, JobCreated } from "@/types/job";

type Mode = "text" | "url" | "manual";
const blank = { title: "", company: "", description: "", location: "", work_mode: "" };

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [f, setF] = useState({ q: "", location: "", work_mode: "", max_experience: "", min_score: "", sort: "newest" });
  const [mode, setMode] = useState<Mode>("text");
  const [input, setInput] = useState("");
  const [form, setForm] = useState(blank);
  const [note, setNote] = useState<{ tone: "success" | "warning" | "error"; text: string; id?: string } | null>(null);
  const [busy, setBusy] = useState("");

  const load = useCallback(() => {
    const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v));
    api<Job[]>(`/jobs?${p}`).then(setJobs).catch((e) => setNote({ tone: "error", text: e.message }));
  }, [f]);
  useEffect(() => { load(); }, [load]);

  async function add() {
    setBusy(mode === "url" ? "Importing the job page…" : "Extracting job details…"); setNote(null);
    try {
      const [path, body] = mode === "url" ? ["/jobs/import-url", { url: input }] : mode === "text" ? ["/jobs/from-text", { description: input }] : ["/jobs", form];
      const r = await api<JobCreated>(path, { method: "POST", body: JSON.stringify(body) });
      setNote({ tone: r.duplicate ? "warning" : "success", text: `${r.duplicate ? "Already tracked" : "Added"}: ${r.job.title} at ${r.job.company}`, id: r.job.id });
      setInput(""); setForm(blank); load();
    } catch (e) { setNote({ tone: "error", text: (e as Error).message }); }
    setBusy("");
  }
  async function discover() {
    setBusy("Searching sources and analyzing new jobs…"); setNote(null);
    try {
      const r = await api<{ fetched: number; relevant: number; new: number; analyzed: number; errors: string[] }>("/jobs/search", { method: "POST", body: JSON.stringify({ query: f.q || null }) });
      setNote({ tone: r.errors.length ? "warning" : "success", text: `Fetched ${r.fetched}, relevant ${r.relevant}, new ${r.new}, analyzed ${r.analyzed}${r.errors[0] ? ` · ${r.errors[0]}` : ""}` });
      load();
    } catch (e) { setNote({ tone: "error", text: (e as Error).message }); }
    setBusy("");
  }
  const canAdd = mode === "manual" ? form.title && form.company && form.description.length >= 20 : input.length >= (mode === "text" ? 50 : 8);
  const sel = `${inputCls} !w-auto`;

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="t-h1">Jobs</h1><p className="text-on-surface-variant">Collect jobs, then rank them by fit.</p></div>
        <Button variant="secondary" icon="travel_explore" onClick={discover} disabled={!!busy}>Discover{f.q ? ` “${f.q}”` : ""}</Button>
      </header>

      <Card>
        <SectionHead title="Add a job" />
        <Tabs<Mode> tabs={[{ id: "text", label: "Paste description" }, { id: "url", label: "Import URL" }, { id: "manual", label: "Manual" }]} value={mode} onChange={setMode} />
        <div className="mt-4 flex flex-col gap-3">
          {mode === "text" && <textarea className={inputCls} rows={5} placeholder="Paste the full job description (50+ characters)…" value={input} onChange={(e) => setInput(e.target.value)} />}
          {mode === "url" && <input className={inputCls} placeholder="https://company.com/careers/job" value={input} onChange={(e) => setInput(e.target.value)} />}
          {mode === "manual" && (
            <div className="grid sm:grid-cols-2 gap-3">
              <input className={inputCls} placeholder="Title *" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
              <input className={inputCls} placeholder="Company *" value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value })} />
              <input className={inputCls} placeholder="Location" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
              <select className={inputCls} value={form.work_mode} onChange={(e) => setForm({ ...form, work_mode: e.target.value })}><option value="">Work mode</option><option>onsite</option><option>hybrid</option><option>remote</option></select>
              <textarea className={`${inputCls} sm:col-span-2`} rows={4} placeholder="Description * (20+ characters)" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
          )}
          <div><Button icon="add" onClick={add} disabled={!!busy || !canAdd}>Add job</Button></div>
        </div>
      </Card>

      {busy && <AiProgress label={busy} />}
      {note && <Banner tone={note.tone}>{note.text}{note.id && <> · <Link href={`/jobs/${note.id}`} className="underline font-semibold">Open job</Link></>}</Banner>}

      <Card className="!p-4">
        <div className="flex flex-wrap gap-2 items-center">
          <input className={`${inputCls} !w-56`} placeholder="Search title, company, text" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} />
          <input className={`${inputCls} !w-40`} placeholder="Location" value={f.location} onChange={(e) => setF({ ...f, location: e.target.value })} />
          <select className={sel} value={f.work_mode} onChange={(e) => setF({ ...f, work_mode: e.target.value })}><option value="">Any mode</option><option>onsite</option><option>hybrid</option><option>remote</option></select>
          <input className={`${inputCls} !w-36`} type="number" placeholder="My exp. (yrs)" value={f.max_experience} onChange={(e) => setF({ ...f, max_experience: e.target.value })} />
          <input className={`${inputCls} !w-28`} type="number" placeholder="Min score" value={f.min_score} onChange={(e) => setF({ ...f, min_score: e.target.value })} />
          <select className={`${sel} ml-auto`} value={f.sort} onChange={(e) => setF({ ...f, sort: e.target.value })}><option value="newest">Newest</option><option value="score">Best match</option></select>
        </div>
      </Card>

      {jobs.length ? (
        <ul className="flex flex-col gap-3">
          {jobs.map((j) => (
            <li key={j.id}>
              <Link href={`/jobs/${j.id}`} className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-outline-variant bg-surface-container-lowest p-4 hover:bg-surface-container-low transition-colors duration-100">
                <div className="min-w-0">
                  <p className="t-title">{j.title}</p>
                  <p className="t-small text-on-surface-variant">{j.company} · {j.location || "–"} · {j.work_mode || "–"} · {fmtDate(j.discovered_at)}{j.source === "remotive" && " · via Remotive"}</p>
                  {(j.matched_skills.length > 0 || j.missing_skills.length > 0) && (
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {j.matched_skills.slice(0, 4).map((s) => <Chip key={s} tone="matched">{s}</Chip>)}
                      {j.missing_skills.slice(0, 3).map((s) => <Chip key={s} tone="missing">{s}</Chip>)}
                    </div>)}
                </div>
                <ScoreBadge score={j.match_score} rec={j.recommendation} />
              </Link>
            </li>
          ))}
        </ul>
      ) : <Card><Empty icon="work" title="No jobs match">Add a job above, or loosen your filters.</Empty></Card>}
    </>
  );
}
