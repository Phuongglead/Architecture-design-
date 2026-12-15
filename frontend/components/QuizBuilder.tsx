"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Modal } from "@/components/Modal";
import type { QuizFull } from "@/lib/types";

type QType = "mc" | "text" | "file";
interface QDraft {
  type: QType;
  text: string;
  options: string[];
  correct_index: number;
}

const blank = (): QDraft => ({ type: "mc", text: "", options: ["", ""], correct_index: 0 });

export function QuizBuilder({
  chapterId,
  open,
  onClose,
  onSaved,
}: {
  chapterId: number;
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const toast = useToast();
  const [title, setTitle] = useState("Chapter quiz");
  const [questions, setQuestions] = useState<QDraft[]>([blank()]);
  const [existingId, setExistingId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    api
      .get<QuizFull | null>(`/chapters/${chapterId}/quiz/full`)
      .then((q) => {
        if (q) {
          setExistingId(q.id);
          setTitle(q.title);
          setQuestions(
            q.questions.map((x) => ({
              type: x.type as QType,
              text: x.text,
              options: x.options.length ? x.options : ["", ""],
              correct_index: x.correct_index ?? 0,
            }))
          );
        } else {
          setExistingId(null);
          setTitle("Chapter quiz");
          setQuestions([blank()]);
        }
      })
      .catch(() => {});
  }, [open, chapterId]);

  function patch(i: number, fn: (q: QDraft) => QDraft) {
    setQuestions((qs) => qs.map((q, j) => (j === i ? fn(q) : q)));
  }

  async function save() {
    if (!title.trim()) return toast("Give the quiz a title.", "bad");
    for (const [i, q] of questions.entries()) {
      if (!q.text.trim()) return toast(`Question ${i + 1} needs text.`, "bad");
      if (q.type === "mc" && q.options.filter((o) => o.trim()).length < 2)
        return toast(`Question ${i + 1} needs at least 2 options.`, "bad");
    }
    setBusy(true);
    try {
      // save the new version first, so a rejected quiz never wipes the old one
      await api.post(`/chapters/${chapterId}/quizzes`, {
        title: title.trim(),
        questions: questions.map((q) => {
          if (q.type !== "mc") return { type: q.type, text: q.text.trim(), options: [], correct_index: null };
          const kept = q.options.map((o, i) => ({ o: o.trim(), i })).filter((x) => x.o);
          return {
            type: q.type,
            text: q.text.trim(),
            options: kept.map((x) => x.o),
            correct_index: kept.findIndex((x) => x.i === q.correct_index),
          };
        }),
      });
      if (existingId) await api.del(`/quizzes/${existingId}`);
      toast("Quiz saved", "good");
      onSaved();
      onClose();
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not save quiz.", "bad");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={() => !busy && onClose()}
      title={existingId ? "Edit quiz" : "Create quiz"}
      width={680}
      footer={
        <>
          <button className="btn btn-ghost" onClick={onClose} disabled={busy}>Cancel</button>
          <button className="btn btn-primary" onClick={save} disabled={busy}>
            {busy ? "Saving…" : existingId ? "Replace quiz" : "Create quiz"}
          </button>
        </>
      }
    >
      {existingId && (
        <p style={{ marginBottom: 14 }} className="dim">
          A quiz already exists. Saving replaces it — re-select the correct answer for each multiple-choice question.
        </p>
      )}
      <div className="field">
        <label htmlFor="qt">Quiz title</label>
        <input id="qt" className="input" value={title} onChange={(e) => setTitle(e.target.value)} />
      </div>

      <div className="col" style={{ gap: 14 }}>
        {questions.map((q, i) => (
          <div key={i} className="qb-q">
            <div className="row between">
              <span className="kicker">Question {i + 1}</span>
              <div className="row" style={{ gap: 6 }}>
                <select
                  className="select"
                  style={{ width: "auto", padding: "5px 9px" }}
                  value={q.type}
                  onChange={(e) => patch(i, (x) => ({ ...x, type: e.target.value as QType }))}
                >
                  <option value="mc">Multiple choice</option>
                  <option value="text">Text answer</option>
                  <option value="file">File upload</option>
                </select>
                {questions.length > 1 && (
                  <button className="btn btn-icon btn-ghost" style={{ width: 30, height: 30 }}
                    onClick={() => setQuestions((qs) => qs.filter((_, j) => j !== i))} aria-label="Remove question">
                    <Icon name="trash" size={15} />
                  </button>
                )}
              </div>
            </div>
            <input
              className="input"
              style={{ marginTop: 8 }}
              value={q.text}
              placeholder="Question text"
              onChange={(e) => patch(i, (x) => ({ ...x, text: e.target.value }))}
            />
            {q.type === "mc" && (
              <div className="col" style={{ gap: 7, marginTop: 8 }}>
                {q.options.map((opt, oi) => (
                  <label key={oi} className="row" style={{ gap: 9 }}>
                    <input
                      type="radio"
                      name={`correct-${i}`}
                      checked={q.correct_index === oi}
                      onChange={() => patch(i, (x) => ({ ...x, correct_index: oi }))}
                      title="Mark as correct"
                    />
                    <input
                      className="input"
                      value={opt}
                      placeholder={`Option ${oi + 1}`}
                      onChange={(e) =>
                        patch(i, (x) => ({ ...x, options: x.options.map((o, j) => (j === oi ? e.target.value : o)) }))
                      }
                    />
                    {q.options.length > 2 && (
                      <button className="btn btn-icon btn-ghost" style={{ width: 30, height: 30 }}
                        onClick={() => patch(i, (x) => ({
                          ...x,
                          options: x.options.filter((_, j) => j !== oi),
                          correct_index: Math.min(x.correct_index, x.options.length - 2),
                        }))} aria-label="Remove option">
                        <Icon name="x" size={14} />
                      </button>
                    )}
                  </label>
                ))}
                <button className="btn btn-ghost btn-sm" style={{ alignSelf: "flex-start" }}
                  onClick={() => patch(i, (x) => ({ ...x, options: [...x.options, ""] }))}>
                  <Icon name="plus" size={14} /> Add option
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      <button className="btn btn-soft btn-sm" style={{ marginTop: 14 }}
        onClick={() => setQuestions((qs) => [...qs, blank()])}>
        <Icon name="plus" size={15} /> Add question
      </button>
    </Modal>
  );
}
