"use client";

import { Suspense, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth, homeFor } from "@/components/Auth";
import { AuthAside } from "@/components/AuthAside";
import { ApiError } from "@/lib/api";

const NOTICES: Record<string, string> = {
  idle: "You were signed out after 30 minutes without activity.",
  expired: "Your session has expired. Please sign in again.",
  reset: "Your password has been reset. Sign in with the new password.",
};

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <Login />
    </Suspense>
  );
}

function Login() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // why the user landed here: idle sign-out, expired session, or a password reset
  const notice = NOTICES[useSearchParams().get("reason") ?? ""] ?? "";

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = await login(email.trim(), password);
      router.replace(homeFor(user.role));
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not sign in. Try again."
      );
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <AuthAside />
      <div className="auth-main">
        <div className="auth-card fin">
          <h1>Welcome back</h1>
          <p className="sub">Sign in to continue to your courses.</p>

          {notice && !error && <div className="auth-note">{notice}</div>}
          {error && <div className="auth-err">{error}</div>}

          <form onSubmit={onSubmit}>
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                className="input"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@hust.edu.vn"
                required
              />
            </div>
            <div className="field">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <label htmlFor="password">Password</label>
                <button
                  type="button"
                  className="link-btn"
                  onClick={() => router.push("/forgot-password")}
                >
                  Forgot password?
                </button>
              </div>
              <input
                id="password"
                className="input"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
              />
            </div>
            <button
              className="btn btn-primary btn-lg"
              style={{ width: "100%", justifyContent: "center" }}
              disabled={busy}
            >
              {busy ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div className="auth-switch">
            New here?{" "}
            <button onClick={() => router.push("/register")}>
              Create an account
            </button>
          </div>

          <div className="demo-hint">
            <strong>Demo accounts</strong>
            <br />
            Teacher · <span className="mono">linh.pham@hust.edu.vn</span> /{" "}
            <span className="mono">Teach123</span>
            <br />
            Student · <span className="mono">an.nguyen@sis.hust.edu.vn</span> /{" "}
            <span className="mono">Learn123</span>
          </div>
        </div>
      </div>
    </div>
  );
}
