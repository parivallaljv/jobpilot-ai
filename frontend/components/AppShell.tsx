"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api } from "@/services/api";
import type { Profile } from "@/types/profile";
import { Icon, cx } from "./ui";

const NAV = [
  ["Dashboard", "/dashboard", "dashboard"], ["Jobs", "/jobs", "work"], ["Applications", "/applications", "view_kanban"],
  ["AI assistant", "/assistant", "forum"], ["Profile", "/profile", "person"],
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [me, setMe] = useState<Profile | null>(null);
  const bare = path === "/login";

  useEffect(() => { if (!bare) api<Profile>("/profile").then(setMe).catch(() => {}); }, [bare, path]);
  if (bare) return <>{children}</>;

  const nav = (
    <nav aria-label="Primary" className="flex flex-col gap-1">
      {NAV.map(([label, href, icon]) => {
        const active = path === href || path.startsWith(href + "/");
        return (
          <Link key={href} href={href} onClick={() => setOpen(false)} aria-current={active ? "page" : undefined}
            className={cx("flex items-center gap-2.5 rounded-ctl px-3 py-2.5 t-label transition-colors duration-100",
              active ? "bg-primary-container text-on-primary-container" : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface")}>
            <Icon name={icon} fill={active} />{label}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="lg:flex min-h-screen">
      <aside className="lg:w-60 shrink-0 lg:sticky lg:top-0 lg:h-screen bg-surface-container-low border-b lg:border-b-0 lg:border-r border-outline-variant p-4 flex flex-col justify-between">
        <div className="flex flex-col gap-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <span className="grid place-items-center w-8 h-8 rounded-ctl bg-primary text-on-primary"><Icon name="explore" /></span>
              <div className="leading-tight"><p className="t-title">JobPilot AI</p><p className="t-label-sm text-on-surface-variant">Personal copilot</p></div>
            </div>
            <button aria-label="Toggle navigation" onClick={() => setOpen(!open)} className="lg:hidden grid place-items-center w-9 h-9 rounded-ctl border border-outline-variant bg-surface-container-lowest"><Icon name={open ? "close" : "menu"} /></button>
          </div>
          <div className={cx(open ? "block" : "hidden", "lg:block")}>{nav}</div>
        </div>
        <div className={cx(open ? "flex" : "hidden", "lg:flex flex-col gap-3 mt-6 border-t border-outline-variant pt-4")}>
          <div className="flex items-center gap-2.5">
            <span className="grid place-items-center w-9 h-9 rounded-full bg-secondary-container text-on-secondary-container t-label">{(me?.data.name || "Me").slice(0, 1).toUpperCase()}</span>
            <div className="leading-tight min-w-0"><p className="t-label truncate">{me?.data.name || "Your profile"}</p>
              <p className="t-small text-on-surface-variant">{me ? `Profile v${me.version} · ${me.has_resume ? "Resume ingested" : "No resume yet"}` : "…"}</p></div>
          </div>
          <button onClick={() => { localStorage.removeItem("token"); router.push("/login"); }} className="flex items-center gap-2 t-label text-on-surface-variant hover:text-on-surface"><Icon name="logout" />Sign out</button>
        </div>
      </aside>
      <main className="flex-1 min-w-0"><div className="mx-auto max-w-[1280px] p-6 lg:p-8 flex flex-col gap-6 enter">{children}</div></main>
    </div>
  );
}
