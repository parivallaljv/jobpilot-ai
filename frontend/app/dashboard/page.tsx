"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/services/api";
import { AiProgress, Banner, Button, Card, Empty, Icon, ScoreBadge, SectionHead, cx } from "@/components/ui";
import type { AIStat, Job, Stats } from "@/types/job";
import type { Profile } from "@/types/profile";

interface Discovery { fetched: number; relevant: number; new: number; analyzed: number; priority: { id: string; title: string; score: number }[]; errors: string[] }

export default function Dashboard() {
  const [s, setS] = useState<Stats | null>(null);
  const [ai, setAi] = useState<AIStat[]>([]);
  const [top, setTop] = useState<Job[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [found, setFound] = useState<Discovery | null>(null);

  const load = () => {
    api<Stats>("/dashboard/stats").then(setS).catch((e) => setErr(e.message));
    api<AIStat[]>("/ai/stats").then(setAi).catch(() => {});
    api<Job[]>("/jobs?sort=score&limit=5&min_score=0").then(setTop).catch(() => {});
    api<Profile>("/profile").then(setProfile).catch(() => {});
  };
  useEffect(load, []);

  async function discover() {
    setBusy(true); setFound(null); setErr("");
    try { setFound(await api<Discovery>("/automation/run", { method: "POST" })); load(); }
    catch (e) { setErr((e as Error).message); }
    setBusy(false);
  }

  if (!s) return err ? <Banner tone="error" title="Couldn't load the dashboard">{err}</Banner> : <p className="text-on-surface-variant">Loading…</p>;

  const stat = (label: string, value: string, hint?: string) => (
    <Card className="!p-5"><p className="t-label-sm text-on-surface-variant uppercase tracking-wide">{label}</p>
      <p className="t-display tabular-nums mt-1">{value}</p>{hint && <p className="t-small text-on-surface-variant">{hint}</p>}</Card>
  );
  const rate = (v: number | null) => (v == null ? "–" : `${v}%`);

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="t-h1">Dashboard</h1><p className="text-on-surface-variant">Where your search stands today.</p></div>
        <Button icon="travel_explore" onClick={discover} disabled={busy}>Discover jobs now</Button>
      </header>

      {profile && !profile.has_resume && (
        <Banner tone="warning" title="Add your resume first">Analysis and drafts need a profile. <Link href="/profile" className="underline font-semibold">Upload your resume</Link>.</Banner>
      )}
      {err && <Banner tone="error">{err}</Banner>}
      {busy && <AiProgress label="Searching sources and analyzing new jobs…" />}
      {found && (
        <Banner tone={found.errors.length ? "warning" : "success"} title="Discovery finished">
          Fetched <b className="t-mono">{found.fetched}</b> · relevant <b className="t-mono">{found.relevant}</b> · new <b className="t-mono">{found.new}</b> · analyzed <b className="t-mono">{found.analyzed}</b>
          {found.priority.map((p) => <span key={p.id}> · <Link className="underline" href={`/jobs/${p.id}`}>{p.title} ({Math.round(p.score)})</Link></span>)}
          {found.errors[0] && <p className="mt-1 t-small">{found.errors[0]}</p>}
        </Banner>
      )}

      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stat("Jobs tracked", String(s.jobs_total), `${s.jobs_analyzed} analyzed`)}
        {stat("Applied", String(s.applied_total), `${s.offers} offer${s.offers === 1 ? "" : "s"}`)}
        {stat("Response rate", rate(s.response_rate_pct), `Interview rate ${rate(s.interview_rate_pct)}`)}
        {stat("Follow-ups due", String(s.due_followups), s.avg_match_score != null ? `Avg match ${Math.round(s.avg_match_score)}` : "No analyzed jobs yet")}
      </section>

      <section>
        <SectionHead title="Pipeline" />
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          {Object.entries(s.by_status).map(([k, v]) => (
            <Link key={k} href="/applications" className="rounded-card border border-outline-variant bg-surface-container-lowest p-4 hover:bg-surface-container-low transition-colors duration-100">
              <p className="t-small text-on-surface-variant capitalize">{k}</p><p className="t-h1 tabular-nums">{v}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="grid lg:grid-cols-2 gap-4">
        <Card>
          <SectionHead title="Top matches" right={<Link href="/jobs" className="t-label text-primary">All jobs</Link>} />
          {top.length ? <ul className="divide-y divide-outline-variant">{top.map((j) => (
            <li key={j.id} className="flex items-center justify-between gap-3 py-2.5">
              <Link href={`/jobs/${j.id}`} className="min-w-0"><p className="t-label truncate hover:underline">{j.title}</p><p className="t-small text-on-surface-variant truncate">{j.company}</p></Link>
              <ScoreBadge score={j.match_score} rec={j.recommendation} />
            </li>))}</ul> : <Empty icon="insights" title="No analyzed jobs yet">Add a job and run Analyze to see your best matches here.</Empty>}
        </Card>
        <Card>
          <SectionHead title="Upcoming interviews" />
          {s.upcoming_interviews.length ? <ul className="flex flex-col gap-3">{s.upcoming_interviews.map((i, n) => (
            <li key={n} className="flex gap-3"><Icon name="event" className="text-primary" /><div><p className="t-label">{i.job} · {i.company}</p>
              <p className="t-small text-on-surface-variant">{i.round} · <span className="t-mono">{new Date(i.at).toLocaleString()}</span></p></div></li>))}</ul>
            : <p className="text-on-surface-variant">None scheduled.</p>}
          <div className="mt-6"><SectionHead title="Skills to learn" sub="Most often missing across analyzed jobs" />
            {s.top_missing_skills.length ? <div className="flex flex-wrap gap-2">{s.top_missing_skills.map(([k, v]) => <span key={k} className="inline-flex items-center gap-1.5 rounded-full bg-error-container text-on-error-container px-2.5 py-1 t-label-sm">{k}<span className="t-mono opacity-70">{v}</span></span>)}</div>
              : <p className="text-on-surface-variant">Analyze jobs to see skill gaps.</p>}</div>
        </Card>
      </section>

      <Card>
        <SectionHead title="AI observability" sub="Calls, tokens and latency per task" />
        {ai.length ? (
          <div className="overflow-x-auto"><table className="w-full t-body">
            <thead><tr className="text-left text-on-surface-variant t-label-sm">{["Task", "Calls", "In tokens", "Out tokens", "Avg latency", "Errors", "Est. cost"].map((h) => <th key={h} className="py-2 pr-4 font-semibold">{h}</th>)}</tr></thead>
            <tbody>{ai.map((r) => (
              <tr key={r.task} className="border-t border-outline-variant t-mono"><td className="py-2 pr-4 font-body">{r.task}</td><td>{r.calls}</td><td>{r.input_tokens}</td><td>{r.output_tokens}</td>
                <td>{(r.avg_latency_ms / 1000).toFixed(1)} s</td><td className={cx(r.errors > 0 && "text-error")}>{r.errors}</td><td>{r.est_cost_usd ?? "–"}</td></tr>))}</tbody>
          </table></div>
        ) : <p className="text-on-surface-variant">No AI calls yet.</p>}
      </Card>
    </>
  );
}
