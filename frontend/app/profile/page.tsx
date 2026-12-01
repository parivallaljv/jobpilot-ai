"use client";
import { useEffect, useState } from "react";
import { api } from "@/services/api";
import { AiProgress, Banner, Button, Card, Chip, Icon, SectionHead, cx, inputCls } from "@/components/ui";
import type { Education, Experience, Profile, Project } from "@/types/profile";

const MODES = ["onsite", "hybrid", "remote"];
const csv = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

function TagInput({ label, value, onChange, hint }: { label: string; value: string[]; onChange: (v: string[]) => void; hint?: string }) {
  const [t, setT] = useState("");
  const add = () => { const v = csv(t); if (v.length) onChange([...new Set([...value, ...v])]); setT(""); };
  return (
    <div className="flex flex-col gap-2"><span className="t-label">{label}</span>
      <div className="flex flex-wrap gap-1.5">{value.map((s) => (
        <span key={s} className="inline-flex items-center gap-1 rounded-full bg-secondary-container text-on-secondary-container pl-2.5 pr-1.5 py-1 t-label-sm">{s}
          <button aria-label={`Remove ${s}`} onClick={() => onChange(value.filter((x) => x !== s))}><Icon name="close" className="!text-[14px]" /></button></span>))}</div>
      <input className={inputCls} placeholder={hint ?? "Type and press Enter (comma-separated works too)"} value={t} onChange={(e) => setT(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(); } }} onBlur={add} />
    </div>
  );
}

const Field = ({ label, children }: { label: string; children: React.ReactNode }) => <label className="flex flex-col gap-1.5 t-label">{label}{children}</label>;

export default function ProfilePage() {
  const [p, setP] = useState<Profile | null>(null);
  const [dirty, setDirty] = useState(false);
  const [msg, setMsg] = useState<{ tone: "success" | "error" | "info"; text: string } | null>(null);
  const [busy, setBusy] = useState("");
  const [drag, setDrag] = useState(false);

  useEffect(() => { api<Profile>("/profile").then(setP).catch((e) => setMsg({ tone: "error", text: e.message })); }, []);
  if (!p) return msg ? <Banner tone="error">{msg.text}</Banner> : <p className="text-on-surface-variant">Loading…</p>;

  const upd = (fn: (d: Profile["data"], pr: Profile["preferences"]) => void) => { const n = structuredClone(p); fn(n.data, n.preferences); setP(n); setDirty(true); };
  const list = <T,>(arr: T[], i: number, patch: Partial<T>) => arr.map((x, n) => (n === i ? { ...x, ...patch } : x));

  async function upload(file: File) {
    if (!file.name.toLowerCase().endsWith(".pdf")) return setMsg({ tone: "error", text: "Please upload a PDF file." });
    setBusy("Extracting your profile…"); setMsg(null);
    const fd = new FormData(); fd.append("file", file);
    try {
      const r = await api<{ profile: Profile; reused: boolean }>("/profile/resume", { method: "POST", body: fd });
      setP(r.profile); setDirty(false);
      setMsg({ tone: "success", text: r.reused ? "This resume was already ingested — nothing changed." : "Profile extracted. Review it below and correct anything that's wrong." });
    } catch (e) { setMsg({ tone: "error", text: (e as Error).message }); }
    setBusy("");
  }
  async function save() {
    setBusy("Saving…"); setMsg(null);
    try {
      setP(await api<Profile>("/profile", { method: "PUT", body: JSON.stringify({ data: p!.data, preferences: p!.preferences }) }));
      setDirty(false); setMsg({ tone: "success", text: "Saved. Cached match scores will be recomputed on the next check." });
    } catch (e) { setMsg({ tone: "error", text: (e as Error).message }); }
    setBusy("");
  }
  const { data, preferences: pref } = p;

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="t-h1">Profile</h1><p className="text-on-surface-variant">The context behind every match score and draft. Accuracy here limits everything else.</p></div>
        <div className="flex items-center gap-3">{dirty && <Chip tone="warning">Unsaved changes</Chip>}<Button icon="save" onClick={save} disabled={!!busy || !dirty}>Save profile</Button></div>
      </header>
      {busy && <AiProgress label={busy} />}
      {msg && <Banner tone={msg.tone}>{msg.text}</Banner>}

      <Card>
        <SectionHead title="Resume" sub={`Profile v${p.version} · ${p.has_resume ? "Resume ingested" : "No resume yet"}`} />
        <label onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={(e) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files[0]; if (f) upload(f); }}
          className={cx("flex flex-col items-center gap-2 rounded-card border-2 border-dashed p-8 text-center cursor-pointer transition-colors duration-100", drag ? "border-primary bg-info-container" : "border-outline-variant hover:bg-surface-container-low")}>
          <Icon name="upload_file" className="!text-[32px] text-primary" /><p className="t-label">Drop your resume PDF here, or click to browse</p><p className="t-small text-on-surface-variant">Up to 5 MB · text-based PDFs only</p>
          <input type="file" accept="application/pdf" className="sr-only" disabled={!!busy} onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
        </label>
      </Card>

      <Card className="flex flex-col gap-4">
        <SectionHead title="About you" />
        <div className="grid sm:grid-cols-2 gap-4"><Field label="Name"><input className={inputCls} value={data.name} onChange={(e) => upd((d) => { d.name = e.target.value; })} /></Field>
          <Field label="Years of experience"><input type="number" step="0.5" className={inputCls} value={data.experience_years} onChange={(e) => upd((d) => { d.experience_years = Number(e.target.value); })} /></Field></div>
        <Field label="Summary"><textarea className={inputCls} rows={3} value={data.summary} onChange={(e) => upd((d) => { d.summary = e.target.value; })} /></Field>
        <TagInput label="Skills" value={data.skills} onChange={(v) => upd((d) => { d.skills = v; })} />
      </Card>

      <Card className="flex flex-col gap-4">
        <SectionHead title="Experience" right={<Button variant="tertiary" icon="add" onClick={() => upd((d) => { d.experience.push({ company: "", title: "", start: "", end: "", highlights: [] }); })}>Add</Button>} />
        {data.experience.map((e: Experience, i: number) => (
          <div key={i} className="rounded-card bg-surface-container-low p-4 flex flex-col gap-3">
            <div className="grid sm:grid-cols-4 gap-3">
              <input className={inputCls} placeholder="Title" value={e.title} onChange={(ev) => upd((d) => { d.experience = list(d.experience, i, { title: ev.target.value }); })} />
              <input className={inputCls} placeholder="Company" value={e.company} onChange={(ev) => upd((d) => { d.experience = list(d.experience, i, { company: ev.target.value }); })} />
              <input className={inputCls} placeholder="Start" value={e.start} onChange={(ev) => upd((d) => { d.experience = list(d.experience, i, { start: ev.target.value }); })} />
              <input className={inputCls} placeholder="End" value={e.end} onChange={(ev) => upd((d) => { d.experience = list(d.experience, i, { end: ev.target.value }); })} />
            </div>
            <textarea className={inputCls} rows={3} placeholder="Highlights — one per line" value={e.highlights.join("\n")} onChange={(ev) => upd((d) => { d.experience = list(d.experience, i, { highlights: ev.target.value.split("\n") }); })} />
            <div><Button variant="danger" icon="delete" className="!py-1" onClick={() => upd((d) => { d.experience = d.experience.filter((_, n) => n !== i); })}>Remove</Button></div>
          </div>))}
        {!data.experience.length && <p className="text-on-surface-variant">No experience entries yet.</p>}
      </Card>

      <Card className="flex flex-col gap-4">
        <SectionHead title="Projects" right={<Button variant="tertiary" icon="add" onClick={() => upd((d) => { d.projects.push({ name: "", description: "", skills: [] }); })}>Add</Button>} />
        {data.projects.map((pr: Project, i: number) => (
          <div key={i} className="rounded-card bg-surface-container-low p-4 flex flex-col gap-3">
            <input className={inputCls} placeholder="Project name" value={pr.name} onChange={(ev) => upd((d) => { d.projects = list(d.projects, i, { name: ev.target.value }); })} />
            <textarea className={inputCls} rows={3} placeholder="What it does and what you built" value={pr.description} onChange={(ev) => upd((d) => { d.projects = list(d.projects, i, { description: ev.target.value }); })} />
            <TagInput label="Skills used" value={pr.skills} onChange={(v) => upd((d) => { d.projects = list(d.projects, i, { skills: v }); })} />
            <div><Button variant="danger" icon="delete" className="!py-1" onClick={() => upd((d) => { d.projects = d.projects.filter((_, n) => n !== i); })}>Remove</Button></div>
          </div>))}
        {!data.projects.length && <p className="text-on-surface-variant">No projects yet.</p>}
      </Card>

      <Card className="flex flex-col gap-4">
        <SectionHead title="Education" right={<Button variant="tertiary" icon="add" onClick={() => upd((d) => { d.education.push({ institution: "", degree: "", year: "" }); })}>Add</Button>} />
        {data.education.map((ed: Education, i: number) => (
          <div key={i} className="grid sm:grid-cols-[1fr_1fr_8rem_auto] gap-3 items-center">
            <input className={inputCls} placeholder="Institution" value={ed.institution} onChange={(ev) => upd((d) => { d.education = list(d.education, i, { institution: ev.target.value }); })} />
            <input className={inputCls} placeholder="Degree" value={ed.degree} onChange={(ev) => upd((d) => { d.education = list(d.education, i, { degree: ev.target.value }); })} />
            <input className={inputCls} placeholder="Year" value={ed.year} onChange={(ev) => upd((d) => { d.education = list(d.education, i, { year: ev.target.value }); })} />
            <Button variant="danger" icon="delete" aria-label="Remove" onClick={() => upd((d) => { d.education = d.education.filter((_, n) => n !== i); })} />
          </div>))}
        {!data.education.length && <p className="text-on-surface-variant">No education entries yet.</p>}
      </Card>

      <Card className="flex flex-col gap-4">
        <SectionHead title="Job preferences" sub="Used for role and location scoring and for discovery filtering." />
        <TagInput label="Preferred roles" value={pref.preferred_roles} onChange={(v) => upd((_, pr) => { pr.preferred_roles = v; })} hint="e.g. AI Engineer" />
        <TagInput label="Preferred locations" value={pref.preferred_locations} onChange={(v) => upd((_, pr) => { pr.preferred_locations = v; })} hint="e.g. Bengaluru" />
        <div className="flex flex-col gap-2"><span className="t-label">Work modes</span>
          <div className="flex gap-2">{MODES.map((m) => { const on = pref.work_modes.includes(m); return (
            <button key={m} aria-pressed={on} onClick={() => upd((_, pr) => { pr.work_modes = on ? pr.work_modes.filter((x) => x !== m) : [...pr.work_modes, m]; })}
              className={cx("rounded-full px-4 py-1.5 t-label border transition-colors duration-100 capitalize", on ? "bg-primary text-on-primary border-primary" : "border-outline-variant hover:bg-surface-container-low")}>{m}</button>); })}</div></div>
        <Field label="Minimum salary (annual)"><input type="number" className={`${inputCls} sm:max-w-xs`} value={pref.min_salary ?? ""} onChange={(e) => upd((_, pr) => { pr.min_salary = e.target.value ? Number(e.target.value) : null; })} /></Field>
      </Card>
    </>
  );
}
