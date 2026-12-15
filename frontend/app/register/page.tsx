"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { useAuth, homeFor } from "@/components/Auth";
import { AuthAside } from "@/components/AuthAside";
import { Icon } from "@/components/Icon";
import { ApiError } from "@/lib/api";
import type { Role } from "@/lib/types";

const PW_OK = /^(?=.*[A-Z])(?=.*\d).{8,}$/;

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("student");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const pwWeak = password.length > 0 && !PW_OK.test(password);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (!PW_OK.test(password)) {
      setError(
        "Password must be at least 8 characters with one uppercase letter and one digit."
      );
      return;
    }
    setBusy(true);
    try {
      const user = await register(name.trim(), email.trim(), password, role);
      router.replace(homeFor(user.role));
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not create account."
      );
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <AuthAside />
      <div className="auth-main">
        <div className="auth-card fin">
          <h1>Create your account</h1>
          <p className="sub">Join Lumen as a teacher or a student.</p>

          {error && <div className="auth-err">{error}</div>}

          <form onSubmit={onSubmit}>
            <div className="role-pick">
              <button
                type="button"
                className={`role-opt ${role === "student" ? "on" : ""}`}
                onClick={() => setRole("student")}
              >
                <span className="rt">
                  <Icon name="user" size={16} /> Student
                </span>
                <span className="rd">Enroll and learn from AI lectures</span>
              </button>
              <button
                type="button"
                className={`role-opt ${role === "teacher" ? "on" : ""}`}
                onClick={() => setRole("teacher")}
              >
                <span className="rt">
                  <Icon name="book" size={16} /> Teacher
                </span>
                <span className="rd">Author courses and analytics</span>
              </button>
            </div>

            <div className="field">
              <label htmlFor="name">Full name</label>
              <input
                id="name"
                className="input"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Nguyen Van An"
                required
              />
            </div>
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
              <label htmlFor="password">Password</label>
              <input
                id="password"
                className="input"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                required
              />
              <span className="hint" style={pwWeak ? { color: "var(--bad)" } : undefined}>
                Min 8 characters, one uppercase letter, one digit.
              </span>
            </div>

            <button
              className="btn btn-primary btn-lg"
              style={{ width: "100%", justifyContent: "center" }}
              disabled={busy}
            >
              {busy ? "Creating…" : "Create account"}
            </button>
          </form>

          <div className="auth-switch">
            Already have an account?{" "}
            <button onClick={() => router.push("/login")}>Sign in</button>
          </div>
        </div>
      </div>
    </div>
  );
}
