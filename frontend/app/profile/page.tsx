"use client";

import { useState, type FormEvent } from "react";
import { Guard } from "@/components/Guard";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/Auth";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/lib/types";

const PW_OK = /^(?=.*[A-Z])(?=.*\d).{8,}$/;

function ProfileInner() {
  const { user, refresh } = useAuth();
  const toast = useToast();
  const [name, setName] = useState(user?.name ?? "");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (password && !PW_OK.test(password)) {
      toast("Password needs 8+ chars, one uppercase, one digit.", "bad");
      return;
    }
    setBusy(true);
    try {
      const body: Record<string, string> = {};
      if (name.trim() && name.trim() !== user?.name) body.name = name.trim();
      if (password) body.password = password;
      if (Object.keys(body).length === 0) {
        toast("Nothing to update.");
        setBusy(false);
        return;
      }
      await api.patch<User>("/auth/me", body);
      await refresh();
      setPassword("");
      toast("Profile updated", "good");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Update failed.", "bad");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page" style={{ maxWidth: 620 }}>
      <div className="phead">
        <div>
          <div className="eyebrow">Account</div>
          <h1>Profile</h1>
        </div>
      </div>

      <div className="card card-pad" style={{ marginBottom: 18 }}>
        <div className="row" style={{ gap: 16 }}>
          <span
            className="av"
            style={{
              width: 56,
              height: 56,
              borderRadius: "50%",
              background: "var(--accent-wash)",
              color: "var(--accent)",
              display: "grid",
              placeItems: "center",
              fontWeight: 600,
              fontSize: 19,
            }}
          >
            {user?.initials}
          </span>
          <div className="col">
            <span style={{ fontWeight: 600, fontSize: 16 }}>{user?.name}</span>
            <span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>
              {user?.email}
            </span>
            <span
              className="badge b-accent"
              style={{ marginTop: 6, width: "fit-content" }}
            >
              {user?.role}
            </span>
          </div>
        </div>
      </div>

      <form onSubmit={onSubmit} className="card card-pad">
        <div className="field">
          <label htmlFor="name">Display name</label>
          <input
            id="name"
            className="input"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="pw">New password</label>
          <input
            id="pw"
            className="input"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Leave blank to keep current"
          />
          <span className="hint">Min 8 characters, one uppercase, one digit.</span>
        </div>
        <button className="btn btn-primary" disabled={busy}>
          <Icon name="check" size={16} />
          {busy ? "Saving…" : "Save changes"}
        </button>
      </form>
    </div>
  );
}

export default function ProfilePage() {
  return (
    <Guard>
      <AppShell>
        <ProfileInner />
      </AppShell>
    </Guard>
  );
}
