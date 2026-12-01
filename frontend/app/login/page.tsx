"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/services/api";
import { Banner, Button, Card, Icon, inputCls } from "@/components/ui";

export default function LoginPage() {
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  return (
    <div className="min-h-screen grid place-items-center p-6 enter">
      <form className="w-full max-w-sm flex flex-col gap-6" onSubmit={async (e) => {
        e.preventDefault(); setBusy(true); setErr("");
        try { await login(pw); router.push("/dashboard"); } catch { setErr("Wrong password"); }
        setBusy(false);
      }}>
        <div className="flex flex-col items-center gap-3 text-center">
          <span className="grid place-items-center w-12 h-12 rounded-card bg-primary text-on-primary"><Icon name="explore" className="!text-[26px]" /></span>
          <div><h1 className="t-h1">JobPilot AI</h1><p className="text-on-surface-variant">Your personal job search copilot</p></div>
        </div>
        <Card className="flex flex-col gap-4">
          <label className="flex flex-col gap-1.5 t-label">Password
            <input type="password" autoFocus className={inputCls} value={pw} onChange={(e) => setPw(e.target.value)} />
          </label>
          {err && <Banner tone="error">{err}</Banner>}
          <Button disabled={busy || !pw} icon="login">{busy ? "Signing in…" : "Sign in"}</Button>
        </Card>
      </form>
    </div>
  );
}
