"use client";

// UC04 Đặt lại mật khẩu — step 1: ask for the email and send the reset link.

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { AuthAside } from "@/components/AuthAside";
import { api, ApiError } from "@/lib/api";

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.post("/auth/forgot-password", { email: email.trim() });
      setSent(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send the link. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <AuthAside />
      <div className="auth-main">
        <div className="auth-card fin">
          <h1>Reset password</h1>
          <p className="sub">
            Enter the email you registered with. We&apos;ll send a link to choose a new password.
          </p>

          {error && <div className="auth-err">{error}</div>}

          {sent ? (
            <div className="auth-note">
              If <strong>{email}</strong> is registered, a reset link is on its way. The link works once
              and expires in 15 minutes.
            </div>
          ) : (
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
              <button
                className="btn btn-primary btn-lg"
                style={{ width: "100%", justifyContent: "center" }}
                disabled={busy}
              >
                {busy ? "Sending…" : "Send reset link"}
              </button>
            </form>
          )}

          <div className="auth-switch">
            Remembered it? <button onClick={() => router.push("/login")}>Back to sign in</button>
          </div>
        </div>
      </div>
    </div>
  );
}
