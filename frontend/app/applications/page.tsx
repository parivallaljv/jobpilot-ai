"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/services/api";
import { Banner, Button, Card, Chip, Empty, Icon, ScoreBadge, cx, fmtDate, inputCls } from "@/components/ui";
import type { Application } from "@/types/job";

const STATUSES = ["discovered", "shortlisted", "applied", "assessment", "interview", "offer", "rejected"];

export default function Applications() {
  const [apps, setApps] = useState<Application[]>([]);
  const [err, setErr] = useState("");
  const [over, setOver] = useState("");
  const [now, setNow] = useState(0);
  const [adding, setAdding] = useState<{ id: string; round: string; at: string } | null>(null);
  const load = useCallback(() => { api<Application[]>("/applications").then((a) => { setApps(a); setNow(Date.now()); }).catch((e) => setErr(e.message)); }, []);
  useEffect(load, [load]);

  const patch = (id: string, body: object) => api(`/applications/${id}`, { method: "PATCH", body: JSON.stringify(body) }).then(load).catch((e) => setErr(e.message));

  return (
    <>
      <header><h1 className="t-h1">Applications</h1><p className="text-on-surface-variant">Move jobs through your pipeline. Drag a card, or use its status menu. Nothing is ever submitted for you.</p></header>
      {err && <Banner tone="error">{err}</Banner>}
      {!apps.length ? <Card><Empty icon="view_kanban" title="No tracked jobs yet">Shortlist a job from its detail page and it will appear here.</Empty></Card> : (
        <div className="flex gap-4 overflow-x-auto pb-4 -mx-2 px-2">
          {STATUSES.map((st) => {
            const col = apps.filter((a) => a.status === st);
            return (
              <div key={st} onDragOver={(e) => { e.preventDefault(); setOver(st); }} onDragLeave={() => setOver("")}
                onDrop={(e) => { const id = e.dataTransfer.getData("id"); setOver(""); const a = apps.find((x) => x.id === id); if (a && a.status !== st) patch(id, { status: st }); }}
                className={cx("w-80 shrink-0 rounded-card p-3 flex flex-col gap-3 transition-colors duration-100", over === st ? "bg-info-container" : "bg-surface-container-low")}>
                <div className="flex items-center justify-between px-1"><h2 className="t-label capitalize">{st}</h2><span className="t-mono text-on-surface-variant">{col.length}</span></div>
                {col.map((a) => {
                  const overdue = a.follow_up_at && new Date(a.follow_up_at).getTime() < now && !["offer", "rejected"].includes(a.status);
                  return (
                    <article key={a.id} draggable onDragStart={(e) => e.dataTransfer.setData("id", a.id)}
                      className="rounded-card border border-outline-variant bg-surface-container-lowest p-3.5 flex flex-col gap-2.5 cursor-grab active:cursor-grabbing">
                      <Link href={`/jobs/${a.job_id}`} className="hover:underline"><p className="t-label">{a.title}</p><p className="t-small text-on-surface-variant">{a.company}</p></Link>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <ScoreBadge score={a.match_score} rec={a.match_score == null ? undefined : a.match_score >= 85 ? "priority" : a.match_score >= 70 ? "recommended" : a.match_score >= 50 ? "normal" : "low"} />
                        {a.has_drafts && <Chip icon="auto_awesome">Drafts</Chip>}
                        {a.applied_at && <span className="t-small text-on-surface-variant">Applied {fmtDate(a.applied_at)}</span>}
                      </div>
                      <label className="flex flex-col gap-1 t-small text-on-surface-variant"><span className="flex items-center gap-1">Follow up {overdue && <Icon name="error" fill className="text-error !text-[16px]" />}{overdue && <span className="text-error">overdue</span>}</span>
                        <input type="date" className={cx(inputCls, "!py-1 !px-2 t-small", overdue && "!border-error")} value={a.follow_up_at?.slice(0, 10) ?? ""} onChange={(e) => e.target.value && patch(a.id, { follow_up_at: `${e.target.value}T09:00:00` })} />
                      </label>
                      <input className={cx(inputCls, "!py-1.5 t-small")} placeholder="Notes (recruiter, salary…)" defaultValue={a.notes} onBlur={(e) => e.target.value !== a.notes && patch(a.id, { notes: e.target.value })} />
                      {a.interviews.map((i, n) => <div key={n} className="t-small flex items-start gap-1.5 text-on-surface-variant"><Icon name="event" className="!text-[16px] text-primary mt-0.5" /><div><p className="t-label-sm text-on-surface">{i.round}</p>{i.at && <p className="t-mono">{new Date(i.at).toLocaleString()}</p>}</div></div>)}
                      {adding?.id === a.id ? (
                        <div className="flex flex-col gap-2">
                          <input className={cx(inputCls, "!py-1.5 t-small")} placeholder="Round (e.g. Technical 1)" value={adding.round} onChange={(e) => setAdding({ ...adding, round: e.target.value })} />
                          <input type="datetime-local" className={cx(inputCls, "!py-1.5 t-small")} value={adding.at} onChange={(e) => setAdding({ ...adding, at: e.target.value })} />
                          <div className="flex gap-2"><Button className="!py-1.5" disabled={!adding.round} onClick={() => api(`/applications/${a.id}/interviews`, { method: "POST", body: JSON.stringify({ round: adding.round, at: adding.at || null }) }).then(() => { setAdding(null); load(); }).catch((e) => setErr(e.message))}>Add</Button><Button variant="tertiary" className="!py-1.5" onClick={() => setAdding(null)}>Cancel</Button></div>
                        </div>
                      ) : <div className="flex items-center justify-between">
                        <Button variant="tertiary" icon="add" className="!px-2 !py-1" onClick={() => setAdding({ id: a.id, round: "", at: "" })}>Interview</Button>
                        <select aria-label="Status" className="rounded-ctl border border-outline-variant bg-surface-container-lowest px-2 py-1 t-small capitalize" value={a.status} onChange={(e) => patch(a.id, { status: e.target.value })}>{STATUSES.map((s) => <option key={s}>{s}</option>)}</select>
                      </div>}
                    </article>
                  );
                })}
                {!col.length && <p className="t-small text-outline text-center py-4">Drop a card here</p>}
              </div>
            );
          })}
        </div>
      )}
    </>
  );
}
