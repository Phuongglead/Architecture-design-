"use client";

// UC16 Chấm bài tự luận — the teacher grades essay and file answers that the
// quiz could not grade by itself, then completes the review (BR10, BR11).

import { Suspense, useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Badge, Empty, Skeleton } from "@/components/UI";
import type { AnswerReview, AttemptReview, PendingAttempt } from "@/lib/types";

const MARKS = [
  { value: 1, label: "Correct" },
  { value: 0.5, label: "Partly" },
  { value: 0, label: "Incorrect" },
] as const;

type Draft = Record<number, { awarded: number | null; feedback: string }>;

function fmtDate(iso: string) {
  return new Date(iso).toLocaleString(undefined, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

function AnswerCard({
  a,
  attemptId,
  draft,
  onChange,
}: {
  a: AnswerReview;
  attemptId: number;
  draft?: { awarded: number | null; feedback: string };
  onChange: (awarded: number | null, feedback: string) => void;
}) {
  const toast = useToast();
  const manual = !a.auto_graded;

  async function download() {
    try {
      const blob = await api.blob(`/attempts/${attemptId}/files/${a.question_id}`);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = a.file_name ?? "answer";
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      toast("Could not download the file.", "bad");
    }
  }

  return (
    <div className="card card-pad col" style={{ gap: 12 }}>
      <div className="row between">
        <span className="kicker">{a.type === "mc" ? "Multiple choice" : a.type === "text" ? "Written answer" : "File answer"}</span>
        {a.auto_graded ? (
          <Badge tone={a.awarded === 1 ? "approved" : "bad"} pip>{a.awarded === 1 ? "auto · correct" : "auto · wrong"}</Badge>
        ) : (
          <Badge tone={draft?.awarded == null ? "pending" : "info"} pip>{draft?.awarded == null ? "to grade" : "graded"}</Badge>
        )}
      </div>
      <p style={{ fontWeight: 600 }}>{a.text}</p>

      {a.type === "mc" && (
        <ol className="col" style={{ gap: 4, paddingLeft: 18, fontSize: 13.5 }}>
          {a.options.map((o, i) => (
            <li key={i} style={{ fontWeight: i === Number(a.response) ? 600 : 400, color: i === a.correct_index ? "var(--good)" : undefined }}>
              {o}
              {i === Number(a.response) && " ← chosen"}
              {i === a.correct_index && " ✓"}
            </li>
          ))}
        </ol>
      )}
      {a.type === "text" && (
        <blockquote className="answer-quote">{a.response ? String(a.response) : <em className="dim">No answer</em>}</blockquote>
      )}
      {a.type === "file" &&
        (a.file_name ? (
          <button className="btn btn-ghost" style={{ alignSelf: "flex-start" }} onClick={download}>
            <Icon name="download" size={16} /> {a.file_name}
          </button>
        ) : (
          <em className="dim">No file submitted</em>
        ))}

      {manual && (
        <div className="col" style={{ gap: 8 }}>
          <div className="seg" role="radiogroup" aria-label="Mark">
            {MARKS.map((m) => (
              <button
                key={m.value}
                role="radio"
                aria-checked={draft?.awarded === m.value}
                className={`seg-btn ${draft?.awarded === m.value ? "on" : ""}`}
                onClick={() => onChange(m.value, draft?.feedback ?? "")}
              >
                {m.label} <span className="mono dim">({m.value})</span>
              </button>
            ))}
          </div>
          <textarea
            className="textarea"
            rows={2}
            placeholder="Feedback for the student (optional)"
            value={draft?.feedback ?? ""}
            onChange={(e) => onChange(draft?.awarded ?? null, e.target.value)}
          />
        </div>
      )}
    </div>
  );
}

function Grading() {
  const params = useSearchParams();
  const router = useRouter();
  const toast = useToast();
  const selected = Number(params.get("attempt")) || null;

  const [queue, setQueue] = useState<PendingAttempt[] | null>(null);
  const [review, setReview] = useState<AttemptReview | null>(null);
  const [draft, setDraft] = useState<Draft>({});
  const [busy, setBusy] = useState(false);

  const loadQueue = useCallback(() => {
    api.get<PendingAttempt[]>("/grading/pending").then(setQueue).catch(() => setQueue([]));
  }, []);

  useEffect(loadQueue, [loadQueue]);

  useEffect(() => {
    if (!selected) return;
    api
      .get<AttemptReview>(`/attempts/${selected}`)
      .then((r) => {
        setReview(r);
        const d: Draft = {};
        r.answers.filter((a) => !a.auto_graded).forEach((a) => (d[a.question_id] = { awarded: a.awarded, feedback: a.feedback }));
        setDraft(d);
      })
      .catch(() => toast("Could not load this submission.", "bad"));
  }, [selected, toast]);

  const ungraded = Object.values(draft).filter((d) => d.awarded == null).length;

  async function submit() {
    if (!review) return;
    setBusy(true);
    try {
      const grades = Object.entries(draft).map(([qid, d]) => ({
        question_id: Number(qid),
        awarded: d.awarded,
        feedback: d.feedback,
      }));
      const r = await api.post<AttemptReview>(`/attempts/${review.attempt_id}/grade`, { grades });
      toast(`Graded — ${r.student_name} scored ${r.score}%.`, "good");
      router.push("/teacher/grading");
      loadQueue();
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not save the grades.", "bad");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page page-wide">
      <div className="phead">
        <div>
          <div className="eyebrow">Teaching</div>
          <h1>Grading</h1>
          <p className="sub">Written and file answers wait here until you grade them. Multiple choice is graded automatically.</p>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "minmax(260px, 1fr) 2fr", alignItems: "start" }}>
        <div className="card" style={{ overflow: "hidden" }}>
          {queue === null ? (
            <div className="card-pad col" style={{ gap: 10 }}>
              <Skeleton h={48} />
              <Skeleton h={48} />
            </div>
          ) : queue.length === 0 ? (
            <Empty title="Nothing to grade" hint="New submissions with written or file answers will appear here." />
          ) : (
            <div className="col">
              {queue.map((p) => (
                <button
                  key={p.attempt_id}
                  className={`grade-item ${selected === p.attempt_id ? "on" : ""}`}
                  onClick={() => router.push(`/teacher/grading?attempt=${p.attempt_id}`)}
                >
                  <span style={{ fontWeight: 600 }}>{p.student_name}</span>
                  <span className="dim" style={{ fontSize: 12 }}>
                    {p.quiz_title} · {p.chapter_title}
                  </span>
                  <span className="row between" style={{ fontSize: 12 }}>
                    <span className="mono dim">{fmtDate(p.submitted_at)}</span>
                    <Badge tone="pending" pip>{p.pending} to grade</Badge>
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="col" style={{ gap: 14 }}>
          {!selected ? (
            <div className="card">
              <Empty title="Pick a submission" hint="Select a student on the left to start grading." />
            </div>
          ) : !review || review.attempt_id !== selected ? (
            <Skeleton h={220} />
          ) : (
            <>
              <div className="row between">
                <div>
                  <div className="kicker">{review.quiz_title}</div>
                  <h2 className="display" style={{ fontSize: 22, fontWeight: 500 }}>{review.student_name}</h2>
                </div>
                {review.status === "graded" && <Badge tone="approved" pip>graded · {review.score}%</Badge>}
              </div>
              {review.answers.map((a) => (
                <AnswerCard
                  key={a.question_id}
                  a={a}
                  attemptId={review.attempt_id}
                  draft={draft[a.question_id]}
                  onChange={(awarded, feedback) => setDraft((d) => ({ ...d, [a.question_id]: { awarded, feedback } }))}
                />
              ))}
              {review.status === "pending_review" && (
                <div className="row" style={{ justifyContent: "flex-end", gap: 12 }}>
                  {ungraded > 0 && <span className="dim" style={{ fontSize: 13 }}>{ungraded} answer(s) still to grade</span>}
                  <button className="btn btn-primary" disabled={busy || ungraded > 0} onClick={submit}>
                    <Icon name="check" size={16} /> {busy ? "Saving…" : "Complete grading"}
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default function GradingPage() {
  return (
    <Suspense fallback={<div className="page"><Skeleton w="40%" h={32} /></div>}>
      <Grading />
    </Suspense>
  );
}
