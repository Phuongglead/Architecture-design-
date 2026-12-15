"use client";

// UC04 Đặt lại mật khẩu — steps 4–6: the emailed link lands here with ?token=…

import { Suspense, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AuthAside } from "@/components/AuthAside";
import { api, ApiError } from "@/lib/api";

const PW_POLICY = /^(?=.*[A-Z])(?=.*\d).{8,}$/; // BR01, mirrored from the backend

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={null}>
      <ResetPassword />
    </Suspense>
  );
}

function ResetPassword() {
  const router = useRouter();
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (password !== confirm) return setError("The two passwords do not match.");
    if (!PW_POLICY.test(password))
      return setError("Password must be at least 8 characters and include one uppercase letter and one digit.");
    setBusy(true);
    try {
      await api.post("/auth/reset-password", { token, password });
      router.replace("/login?reason=reset");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reset the password. Try again.");
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <AuthAside />
      <div className="auth-main">
        <div className="auth-card fin">
          <h1>Choose a new password</h1>
          <p className="sub">At least 8 characters, with one uppercase letter and one digit.</p>

          {token === "" && (
            <div className="auth-err">This reset link is incomplete. Request a new one.</div>
          )}
          {error && <div className="auth-err">{error}</div>}

          <form onSubmit={onSubmit}>
            <div className="field">
              <label htmlFor="password">New password</label>
              <input
                id="password"
                className="input"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="confirm">Repeat new password</label>
              <input
                id="confirm"
                className="input"
                type="password"
                autoComplete="new-password"
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
                required
              />
            </div>
            <button
              className="btn btn-primary btn-lg"
              style={{ width: "100%", justifyContent: "center" }}
              disabled={busy || !token}
            >
              {busy ? "Saving…" : "Save new password"}
            </button>
          </form>

          <div className="auth-switch">
            Link expired? <button onClick={() => router.push("/forgot-password")}>Request a new one</button>
          </div>
        </div>
      </div>
    </div>
  );
}
