"use client";
import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/services/api";
import { AiProgress, Banner, Button, Card, Chip, Icon, ScoreBadge, SectionHead, Tabs, cx, fmtDate, inputCls } from "@/components/ui";
import type { Application, Drafts, Job } from "@/types/job";

interface Feedback { score: number; strengths: string[]; improvements: string[]; ideal_points: string[] }
interface Q { index: number; total: number; category: string; question: string }
type DraftTab = "summary" | "bullets" | "cover" | "recruiter" | "questions";
const LABELS: Record<string, string> = { skills: "Skills", experience: "Experience", role: "Role", location_mode: "Location & work mode", responsibilities: "Responsibilities", preferred: "Preferred" };

export default function Page() {
  return <Suspense fallback={<p className="text-on-surface-variant">Loading…</p>}><JobDetail /></Suspense>;
}

function JobDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [app, setApp] = useState<Application | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");
  const [cached, setCached] = useState<boolean | null>(null);
  const [tab, setTab] = useState<DraftTab>("summary");
  const [showJd, setShowJd] = useState(false);
  const [copied, setCopied] = useState("");
  const [q, setQ] = useState<Q | null>(null);
  const [answer, setAnswer] = useState("");
  const [fb, setFb] = useState<Feedback | null>(null);

  const fetchAll = useCallback(() => Promise.all([api<Job>(`/jobs/${id}`), api<Application | null>(`/applications/by-job/${id}`)]), [id]);
  const load = useCallback(async () => { const [j, a] = await fetchAll(); setJob(j); setApp(a); }, [fetchAll]);
  useEffect(() => { fetchAll().then(([j, a]) => { setJob(j); setApp(a); }).catch((e) => setErr(e.message)); }, [fetchAll]);

  async function run(label: string, fn: () => Promise<unknown>) {
    setBusy(label); setErr("");
    try { await fn(); await load(); } catch (e) { setErr((e as Error).message); }
    setBusy("");
  }
  const post = <T,>(path: string) => api<T>(path, { method: "POST" });
  const analyze = (force: boolean) => run("Running AI analysis…", async () => { const r = await post<{ cached: boolean }>(`/jobs/${id}/analyze${force ? "?force=true" : ""}`); setCached(r.cached); });
  const copy = (key: string, text: string) => { navigator.clipboard.writeText(text); setCopied(key); setTimeout(() => setCopied(""), 1500); };

  if (!job) return err ? <Banner tone="error" title="Couldn't load this job">{err}</Banner> : <p className="text-on-surface-variant">Loading…</p>;
  const d: Drafts | null | undefined = app?.drafts;
  const analyzed = job.match_score != null;

  return (
    <>
      <nav className="flex items-center gap-2 t-label text-on-surface-variant"><Link href="/jobs" className="inline-flex items-center gap-1 hover:text-on-surface"><Icon name="arrow_back" className="!text-[18px]" />Back to jobs</Link></nav>

      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {app && <Chip tone="info" icon="bookmark">{app.status[0].toUpperCase() + app.status.slice(1)}</Chip>}
          {analyzed && <ScoreBadge score={job.match_score} rec={job.recommendation} />}
          {job.work_mode && <Chip>{job.work_mode}</Chip>}
          {job.source_url && <a href={job.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 t-label text-primary hover:underline">{job.source === "remotive" ? "via Remotive" : "Original posting"}<Icon name="open_in_new" className="!text-[16px]" /></a>}
        </div>
        <h1 className="t-h1 max-w-4xl">{job.title}</h1>
        <p className="text-on-surface-variant">{[job.company, job.location, job.salary_min && `$${job.salary_min.toLocaleString()}+ / yr`, job.experience_min && `${job.experience_min}+ years experience`, `Discovered ${fmtDate(job.discovered_at)}`].filter(Boolean).join(" · ")}</p>
        <div className="flex flex-wrap gap-2 pt-1">
          <Button icon="refresh" onClick={() => analyze(false)} disabled={!!busy}>{analyzed ? "Re-check match" : "Analyze match"}</Button>
          <Button variant="secondary" icon="auto_awesome" onClick={() => run("Generating drafts…", () => post(`/jobs/${id}/prepare`))} disabled={!!busy || !analyzed}>Prepare application</Button>
          {!app && <Button variant="secondary" icon="bookmark_add" onClick={() => run("Saving…", () => post(`/jobs/${id}/save`))} disabled={!!busy}>Shortlist</Button>}
          <Button variant="danger" icon="delete" className="ml-auto" disabled={!!busy} onClick={async () => { if (confirm("Delete this job and its tracking data?")) { await api(`/jobs/${id}`, { method: "DELETE" }).catch(() => {}); router.push("/jobs"); } }}>Delete</Button>
        </div>
        {!analyzed && <p className="t-small text-on-surface-variant">Analyze the job first to unlock the match score and tailored drafts.</p>}
      </header>

      {busy && <AiProgress label={busy} />}
      {err && <Banner tone="error" title="Something went wrong">{err}</Banner>}

      {analyzed && (
        <section className="grid lg:grid-cols-12 gap-6 items-start">
          <Card className="lg:col-span-7 flex flex-col gap-5">
            <SectionHead title="Match analysis" sub="Code-computed score · AI explanation" right={<>
              {cached && <Chip icon="history">Cached</Chip>}<Button variant="tertiary" onClick={() => analyze(true)} disabled={!!busy}>Force refresh</Button></>} />
            <div className="flex flex-col sm:flex-row sm:items-center gap-5 rounded-card bg-surface-container-low p-4">
              <div className="flex items-baseline gap-1.5 shrink-0"><span className="t-display text-primary tabular-nums">{Math.round(job.match_score!)}</span><span className="t-title text-on-surface-variant">/ 100</span></div>
              <p className="max-w-prose text-pretty">{job.match_explanation}</p>
            </div>
            <div className="grid sm:grid-cols-2 gap-5">
              <div><h3 className="t-label mb-2">Matched skills ({job.matched_skills.length})</h3><div className="flex flex-wrap gap-1.5">{job.matched_skills.length ? job.matched_skills.map((s) => <Chip key={s} tone="matched" icon="check_circle">{s}</Chip>) : <span className="text-on-surface-variant">None</span>}</div></div>
              <div><h3 className="t-label mb-2">Missing skills ({job.missing_skills.length})</h3><div className="flex flex-wrap gap-1.5">{job.missing_skills.length ? job.missing_skills.map((s) => <Chip key={s} tone="missing" icon="cancel">{s}</Chip>) : <span className="text-on-surface-variant">None</span>}</div></div>
            </div>
          </Card>

          <div className="lg:col-span-5 flex flex-col gap-6">
            <Card>
              <SectionHead title="Score breakdown" sub="Deterministic weights across six criteria" />
              <ul className="flex flex-col gap-3.5">{Object.entries(job.score_breakdown).map(([k, v]) => (
                <li key={k}><div className="flex justify-between t-label mb-1"><span>{LABELS[k] ?? k}</span><span className="t-mono">{v.points} / {v.max}</span></div>
                  <div className="h-2 rounded-sm bg-surface-container-high overflow-hidden"><div className="h-full rounded-sm bg-primary transition-[width] duration-[220ms]" style={{ width: `${v.ratio * 100}%` }} /></div></li>))}</ul>
            </Card>
            <Card flat>
              <button className="flex w-full items-center justify-between t-h2" onClick={() => setShowJd(!showJd)} aria-expanded={showJd}>Job description<span className="t-label text-primary">{showJd ? "Collapse" : "Expand"}</span></button>
              {showJd && <p className="mt-3 whitespace-pre-wrap max-w-prose enter">{job.description}</p>}
            </Card>
          </div>
        </section>
      )}

      {d && (
        <Card className="flex flex-col gap-4">
          <SectionHead title="Application drafts" sub={`Generated against profile v${d.profile_version ?? "–"}. Drafts are never submitted automatically — copy them out when ready.`}
            right={<><Chip tone="info" icon="auto_awesome">AI draft</Chip><Chip tone={d.approved ? "matched" : "warning"}>{d.approved ? "Approved" : "Needs your review"}</Chip></>} />
          {d.warnings.length > 0 && (
            <Banner tone="warning" title="Fact-check warnings (approval blocked)">
              <ul className="list-disc ml-5">{d.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
              <p className="mt-1">Regenerate the drafts or add verified experience to your profile before approving.</p>
            </Banner>)}
          <Tabs<DraftTab> tabs={[{ id: "summary", label: "Tailored summary" }, { id: "bullets", label: "Resume bullets" }, { id: "cover", label: "Cover letter" }, { id: "recruiter", label: "Recruiter message" }, { id: "questions", label: "Interview questions" }]} value={tab} onChange={setTab} />
          <div className="rounded-card bg-surface-container-low p-5 flex flex-col gap-3 enter" key={tab}>
            {tab !== "questions" && (
              <div className="flex items-center justify-between"><p className="t-label-sm text-on-surface-variant">AI-generated · Review before copying</p>
                <Button variant="tertiary" icon={copied === tab ? "check" : "content_copy"} onClick={() => copy(tab, tab === "bullets" ? d.pack.resume_bullets.map((b) => `• ${b}`).join("\n") : tab === "summary" ? d.pack.tailored_summary : tab === "cover" ? d.pack.cover_letter : d.pack.recruiter_message)}>{copied === tab ? "Copied" : "Copy"}</Button></div>)}
            {tab === "summary" && <p className="max-w-prose">{d.pack.tailored_summary}</p>}
            {tab === "bullets" && <ul className="list-disc ml-5 flex flex-col gap-1.5 max-w-prose">{d.pack.resume_bullets.map((b) => <li key={b}>{b}</li>)}</ul>}
            {tab === "cover" && <p className="whitespace-pre-wrap max-w-prose">{d.pack.cover_letter}</p>}
            {tab === "recruiter" && <p className="whitespace-pre-wrap max-w-prose">{d.pack.recruiter_message}</p>}
            {tab === "questions" && <div className="grid md:grid-cols-2 gap-5">{Object.entries(d.interview).map(([k, v]) => (
              <div key={k}><h3 className="t-label capitalize mb-1.5">{k.replace("_", " ")} ({v.length})</h3><ul className="list-disc ml-5 flex flex-col gap-1">{v.map((x) => <li key={x}>{x}</li>)}</ul></div>))}</div>}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button icon="verified" disabled={!!busy || d.approved || !d.validated} onClick={() => run("Approving…", () => post(`/jobs/${id}/prepare/approve`))}>Approve drafts</Button>
            <Button variant="secondary" icon="refresh" disabled={!!busy} onClick={() => confirm("Replace the current drafts?") && run("Regenerating drafts…", () => post(`/jobs/${id}/prepare?force=true`))}>Regenerate</Button>
          </div>
        </Card>
      )}

      {d && (
        <Card className="flex flex-col gap-4">
          <SectionHead title="Practice interview" sub="One question at a time, scored by AI." />
          {!q ? <div><Button icon="play_arrow" onClick={() => api<Q>(`/jobs/${id}/practice/question`, { method: "POST", body: JSON.stringify({ index: 0 }) }).then(setQ).catch((e) => setErr(e.message))}>Start practice</Button></div> : (
            <>
              <div className="rounded-card bg-surface-container-low p-4"><p className="t-label-sm text-on-surface-variant capitalize"><span className="t-mono">{q.index + 1}/{q.total}</span> · {q.category.replace("_", " ")}</p><p className="t-title mt-1">{q.question}</p></div>
              <textarea className={inputCls} rows={5} placeholder="Type your answer…" value={answer} onChange={(e) => setAnswer(e.target.value)} />
              <div className="flex gap-2">
                <Button icon="rate_review" disabled={!!busy || !answer} onClick={() => run("Evaluating your answer…", async () => setFb(await api<Feedback>(`/jobs/${id}/practice/answer`, { method: "POST", body: JSON.stringify({ question: q.question, answer }) })))}>Evaluate answer</Button>
                <Button variant="secondary" icon="skip_next" onClick={async () => { setQ(await api<Q>(`/jobs/${id}/practice/question`, { method: "POST", body: JSON.stringify({ index: q.index + 1 }) })); setAnswer(""); setFb(null); }}>Next question</Button>
              </div>
              {fb && (
                <div className="grid md:grid-cols-3 gap-4 enter">
                  <div className="rounded-card bg-surface-container-low p-4"><p className="t-label-sm text-on-surface-variant">Score</p><p className={cx("t-display tabular-nums", fb.score >= 7 ? "text-success" : fb.score >= 4 ? "text-warning" : "text-error")}>{fb.score}<span className="t-title text-on-surface-variant"> / 10</span></p></div>
                  <div><h3 className="t-label mb-1">Strengths</h3><ul className="list-disc ml-5">{fb.strengths.map((s) => <li key={s}>{s}</li>)}</ul></div>
                  <div><h3 className="t-label mb-1">To improve</h3><ul className="list-disc ml-5">{fb.improvements.map((s) => <li key={s}>{s}</li>)}</ul></div>
                  <div className="md:col-span-3"><h3 className="t-label mb-1">An ideal answer covers</h3><ul className="list-disc ml-5">{fb.ideal_points.map((s) => <li key={s}>{s}</li>)}</ul></div>
                </div>)}
            </>)}
        </Card>
      )}
    </>
  );
}
