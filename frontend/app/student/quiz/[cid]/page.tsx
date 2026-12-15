"use client";

// UC15 Làm bài kiểm tra. Multiple choice is graded on submit; written and file
// answers wait for the lecturer (UC16), so the score appears only once every
// answer is graded (BR11). The latest attempt is shown when the page reopens.

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Ring, Stat, Skeleton, Empty, Badge, Spinner } from "@/components/UI";
import type { Quiz, QuizResult, UploadedAnswer } from "@/lib/types";

type AnswerValue = number | string;

function markLabel(awarded: number | null | undefined) {
  if (awarded === 1) return { tone: "approved" as const, text: "correct" };
  if (awarded === 0.5) return { tone: "info" as const, text: "partly correct" };
  return { tone: "bad" as const, text: "incorrect" };
}

export default function StudentQuizPage() {
  const { cid } = useParams<{ cid: string }>();
  const router = useRouter();
  const toast = useToast();

  const [quiz, setQuiz] = useState<Quiz | null | undefined>(undefined);
  const [answers, setAnswers] = useState<Record<string, AnswerValue>>({});
  const [files, setFiles] = useState<Record<string, string>>({}); // question id -> file name
  const [uploading, setUploading] = useState<number | null>(null);
  const [result, setResult] = useState<QuizResult | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<Quiz | null>(`/chapters/${cid}/quiz`).then(setQuiz).catch(() => setQuiz(null));
    api.get<QuizResult | null>(`/chapters/${cid}/quiz/my-latest`).then(setResult).catch(() => setResult(null));
  }, [cid]);

  async function uploadFile(questionId: number, file: File | undefined) {
    if (!quiz || !file) return;
    setUploading(questionId);
    try {
      const up = await api.upload<UploadedAnswer>(`/quizzes/${quiz.id}/files`, file, { question_id: String(questionId) });
      setAnswers((a) => ({ ...a, [questionId]: up.key }));
      setFiles((f) => ({ ...f, [questionId]: up.file_name }));
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Upload failed.", "bad");
    } finally {
      setUploading(null);
    }
  }

  async function submit() {
    if (!quiz) return;
    setBusy(true);
    try {
      setResult(await api.post<QuizResult>(`/quizzes/${quiz.id}/submit`, { answers }));
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not submit quiz.", "bad");
    } finally {
      setBusy(false);
    }
  }

  function retake() {
    setResult(null);
    setAnswers({});
    setFiles({});
  }

  if (quiz === undefined) {
    return <div className="page"><Skeleton w="40%" h={32} /><div style={{ height: 24 }} /><Skeleton h={160} /></div>;
  }
  if (quiz === null) {
    return (
      <div className="page">
        <div className="card"><Empty title="No quiz here" hint="This chapter doesn’t have a quiz yet." action={
          <button className="btn btn-ghost btn-sm" onClick={() => router.back()}><Icon name="back" size={15} /> Back</button>
        } /></div>
      </div>
    );
  }

  const pending = result?.status === "pending_review";

  return (
    <div className="page" style={{ maxWidth: 760 }}>
      <button className="ghosted" style={{ marginBottom: 12 }} onClick={() => router.back()}>
        <Icon name="back" size={16} /> Back to lecture
      </button>
      <div className="phead">
        <div>
          <div className="eyebrow">Quiz</div>
          <h1>{quiz.title}</h1>
          <p className="sub">
            {quiz.questions.length} questions · multiple choice is graded instantly, written and file answers by your lecturer.
          </p>
        </div>
      </div>

      {result ? (
        <div className="col" style={{ gap: 18 }}>
          <div className="card card-pad row" style={{ gap: 22, alignItems: "center", flexWrap: "wrap" }}>
            <Ring value={result.score ?? 0} size={92} label={result.score == null ? "—" : `${Math.round(result.score)}%`} />
            <div className="row" style={{ gap: 28 }}>
              {result.total > 0 && <Stat value={`${result.correct}/${result.total}`} label="Multiple choice" />}
              {pending && <Stat value={result.pending_review} label="Awaiting your lecturer" />}
            </div>
            <button className="btn btn-primary" style={{ marginLeft: "auto" }} onClick={retake}>
              <Icon name="refresh" size={16} /> Retake
            </button>
          </div>
          {pending && (
            <div className="auth-note" style={{ marginBottom: 0 }}>
              Your score will appear once your lecturer has graded the written and file answers. You&apos;ll get a notification.
            </div>
          )}

          {quiz.questions.map((q, i) => {
            const pq = result.per_question.find((p) => p.id === q.id);
            const mark = markLabel(pq?.type === "mc" ? (pq.correct ? 1 : 0) : pq?.awarded);
            return (
              <div key={q.id} className="card card-pad col" style={{ gap: 10 }}>
                <div className="row between">
                  <span className="kicker">Question {i + 1}</span>
                  {pq?.pending ? <Badge tone="pending">awaiting review</Badge> : <Badge tone={mark.tone} pip>{mark.text}</Badge>}
                </div>
                <p style={{ fontWeight: 600 }}>{q.text}</p>
                {q.type === "mc" ? (
                  <div className="col" style={{ gap: 6 }}>
                    {q.options.map((opt, oi) => {
                      const isCorrect = pq?.correct_index === oi;
                      const isChosen = Number(pq?.chosen) === oi;
                      return (
                        <div key={oi} className={`opt-result ${isCorrect ? "ok" : isChosen ? "no" : ""}`}>
                          {isCorrect ? <Icon name="check" size={15} /> : isChosen ? <Icon name="x" size={15} /> : <span style={{ width: 15 }} />}
                          <span>{opt}</span>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <blockquote className="answer-quote">
                    {pq?.answer ? String(pq.answer) : <em className="dim">No answer</em>}
                  </blockquote>
                )}
                {pq?.feedback && (
                  <p style={{ fontSize: 13.5 }}>
                    <span className="kicker">Lecturer feedback · </span>
                    {pq.feedback}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="col" style={{ gap: 18 }}>
          {quiz.questions.map((q, i) => (
            <div key={q.id} className="card card-pad col" style={{ gap: 12 }}>
              <span className="kicker">Question {i + 1}</span>
              <p style={{ fontWeight: 600, fontSize: 15 }}>{q.text}</p>
              {q.type === "mc" ? (
                <div className="col" style={{ gap: 8 }}>
                  {q.options.map((opt, oi) => (
                    <label key={oi} className={`opt ${answers[q.id] === oi ? "on" : ""}`}>
                      <input type="radio" name={`q-${q.id}`} checked={answers[q.id] === oi}
                        onChange={() => setAnswers((a) => ({ ...a, [q.id]: oi }))} />
                      <span>{opt}</span>
                    </label>
                  ))}
                </div>
              ) : q.type === "text" ? (
                <textarea className="textarea" placeholder="Type your answer…"
                  value={(answers[q.id] as string) ?? ""}
                  onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.value }))} />
              ) : (
                <div className="row" style={{ gap: 10 }}>
                  <input type="file" className="input" disabled={uploading === q.id}
                    onChange={(e) => uploadFile(q.id, e.target.files?.[0])} />
                  {uploading === q.id && <Spinner />}
                  {files[q.id] && uploading !== q.id && <Badge tone="approved" pip>uploaded · {files[q.id]}</Badge>}
                </div>
              )}
            </div>
          ))}
          <button className="btn btn-primary btn-lg" style={{ alignSelf: "flex-start" }} onClick={submit}
            disabled={busy || uploading !== null}>
            {busy ? "Submitting…" : "Submit quiz"}
          </button>
        </div>
      )}
    </div>
  );
}
