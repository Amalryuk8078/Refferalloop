"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { Alert, Button, Card, errText, Field, Icon, Input, Skeleton } from "@/components/ui";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  return (
    <Suspense fallback={<Skeleton />}>
      <Login />
    </Suspense>
  );
}

function Login() {
  const { login, register } = useAuth();
  const router = useRouter();
  const sp = useSearchParams();
  const next = sp.get("next");
  const [mode, setMode] = useState<"login" | "register">(sp.get("mode") === "register" ? "register" : "login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [alias, setAlias] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, password, alias);
      const safeNext = next && next.startsWith("/") && !next.startsWith("//") ? next : null;
      router.push(safeNext ?? (mode === "register" ? "/verify" : "/"));
    } catch (err) {
      setError(errText(err));
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 pt-4">
      <div className="text-center flex flex-col items-center gap-2">
        <span className="w-12 h-12 rounded-xl bg-primary text-on-primary flex items-center justify-center">
          <Icon name="all_inclusive" className="text-[28px]" />
        </span>
        <h1 className="font-headline text-[24px] font-bold tracking-tight">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
        <p className="text-body text-on-surface-variant max-w-xs">
          Use a personal email for your account. You'll verify your work email separately, per company.
        </p>
      </div>
      <Card>
        <div role="tablist" className="grid grid-cols-2 p-1 rounded-lg bg-surface-low">
          {(["login", "register"] as const).map((m) => (
            <button
              key={m}
              role="tab"
              type="button"
              aria-selected={mode === m}
              onClick={() => { setMode(m); setError(null); }}
              className={`h-9 rounded-md text-[14px] font-semibold ${mode === m ? "bg-surface-lowest shadow-sm" : "text-on-surface-variant"}`}
            >
              {m === "login" ? "Sign in" : "Register"}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <Field label="Account email">
            <Input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Field label="Password" hint={mode === "register" ? "At least 8 characters" : undefined}>
            <Input type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          {mode === "register" && (
            <Field label="Public alias (optional)" hint="Shown on your posts instead of your name. Leave blank to auto-generate.">
              <Input minLength={3} maxLength={40} value={alias} onChange={(e) => setAlias(e.target.value)} placeholder="quiet-otter-418" />
            </Field>
          )}
          {error && <Alert>{error}</Alert>}
          <Button type="submit" disabled={busy} className="h-11">
            {busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}
          </Button>
        </form>
      </Card>
      {process.env.NODE_ENV !== "production" && (
        <p className="text-body-sm text-on-surface-variant text-center">
          Dev accounts: <span className="font-mono">moderator@referloop.dev</span> / <span className="font-mono">demo@referloop.dev</span> · password{" "}
          <span className="font-mono">Referloop@123</span>
        </p>
      )}
    </div>
  );
}
