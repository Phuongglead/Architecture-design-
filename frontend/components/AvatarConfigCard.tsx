"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Lumen } from "@/components/Lumen";
import { previewVoice, stopPreview } from "@/lib/tts";
import type { AvatarConfig, CourseDetail } from "@/lib/types";

// Fallback roster if /config can't be reached — mirrors settings.tts_voices.
const FALLBACK_PERSONAS = ["autumn", "diana", "hannah", "austin", "daniel", "troy"];

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export function AvatarConfigCard({
  courseId,
  avatar,
  onSaved,
}: {
  courseId: number;
  avatar: AvatarConfig;
  onSaved: (course: CourseDetail) => void;
}) {
  const toast = useToast();
  const [name, setName] = useState(avatar.avatar_name);
  const [persona, setPersona] = useState(avatar.voice_persona);
  const [personas, setPersonas] = useState<string[]>(FALLBACK_PERSONAS);
  const [playing, setPlaying] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .get<{ tts_voices?: string[] }>("/config")
      .then((c) => {
        if (c.tts_voices?.length) setPersonas(c.tts_voices);
      })
      .catch(() => {});
    return () => stopPreview();
  }, []);

  function preview(p: string) {
    if (playing === p) {
      stopPreview();
      setPlaying(null);
      return;
    }
    setPlaying(p);
    previewVoice(p, () => setPlaying((cur) => (cur === p ? null : cur)));
  }

  async function save() {
    setBusy(true);
    try {
      const updated = await api.put<CourseDetail>(`/courses/${courseId}/avatar`, {
        avatar_name: name.trim() || "Lumen",
        voice_persona: persona,
      });
      onSaved(updated);
      toast("Avatar saved", "good");
    } catch {
      toast("Could not save avatar.", "bad");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card card-pad col" style={{ gap: 16 }}>
      <div className="row between">
        <h2 className="display" style={{ fontSize: 20, fontWeight: 500 }}>
          AI Lecturer
        </h2>
        <Icon name="settings" size={18} style={{ color: "var(--ink-3)" }} />
      </div>

      <div className="row" style={{ gap: 16, alignItems: "center" }}>
        <Lumen size={72} state="speaking" />
        <div className="col" style={{ gap: 3 }}>
          <span style={{ fontWeight: 600, fontSize: 15 }}>{name || "Lumen"}</span>
          <span className="mono" style={{ fontSize: 11, color: "var(--ink-3)" }}>
            {cap(persona)}
          </span>
        </div>
      </div>

      <div className="field" style={{ marginBottom: 0 }}>
        <label>Avatar name</label>
        <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
      </div>

      <div className="field" style={{ marginBottom: 0 }}>
        <label>Voice persona</label>
        <div className="row" style={{ gap: 8, alignItems: "center" }}>
          <select
            className="input"
            value={persona}
            onChange={(e) => setPersona(e.target.value)}
            style={{ flex: 1 }}
          >
            {personas.map((p) => (
              <option key={p} value={p}>{cap(p)}</option>
            ))}
          </select>
          <button
            type="button"
            className="btn btn-icon btn-ghost btn-sm"
            aria-label={`Preview ${cap(persona)}`}
            title={`Preview ${cap(persona)}`}
            onClick={() => preview(persona)}
            style={{ flex: "none" }}
          >
            <Icon name={playing === persona ? "pause" : "play"} size={14} />
          </button>
        </div>
      </div>

      <div className="row" style={{ gap: 10 }}>
        <button className="btn btn-primary btn-sm" onClick={save} disabled={busy}>
          {busy ? "Saving…" : "Save avatar"}
        </button>
      </div>
    </div>
  );
}
