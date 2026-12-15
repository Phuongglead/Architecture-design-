"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Badge, Stat, Skeleton } from "@/components/UI";
import { Modal, ConfirmModal } from "@/components/Modal";
import { AvatarConfigCard } from "@/components/AvatarConfigCard";
import type { CourseDetail, Chapter } from "@/lib/types";

const SCRIPT_TONE: Record<Chapter["script_status"], "pending" | "info" | "approved"> = {
  pending: "pending",
  processing: "info",
  approved: "approved",
};

export default function CourseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const toast = useToast();
  const [course, setCourse] = useState<CourseDetail | null>(null);
  const [renaming, setRenaming] = useState<Chapter | null>(null);
  const [renameVal, setRenameVal] = useState("");
  const [publishOpen, setPublishOpen] = useState(false);
  const [problems, setProblems] = useState<string[]>([]);
  const [delChapter, setDelChapter] = useState<Chapter | null>(null);
  const [delCourseOpen, setDelCourseOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  async function removeCourse() {
    setBusy(true);
    try {
      await api.del(`/courses/${id}`);
      toast("Course deleted", "good");
      router.push("/teacher");
    } catch {
      toast("Could not delete course.", "bad");
      setBusy(false);
    }
  }

  async function removeChapter() {
    if (!delChapter) return;
    setBusy(true);
    try {
      await api.del(`/courses/${id}/chapters/${delChapter.id}`);
      await load();
      toast("Chapter deleted", "good");
    } catch {
      toast("Could not delete chapter.", "bad");
    } finally {
      setDelChapter(null);
      setBusy(false);
    }
  }

  const load = useCallback(async () => {
    try {
      setCourse(await api.get<CourseDetail>(`/courses/${id}`));
    } catch {
      toast("Could not load course.", "bad");
      router.push("/teacher");
    }
  }, [id, router, toast]);

  useEffect(() => {
    load();
  }, [load]);

  async function addChapter() {
    setBusy(true);
    try {
      const wasPublished = course?.status === "published";
      const updated = await api.post<CourseDetail>(`/courses/${id}/chapters`);
      setCourse(updated);
      // BR05: a new, unapproved chapter takes a published course back to draft
      toast(
        wasPublished && updated.status === "draft"
          ? "Chapter added — the course is back in draft until you publish again."
          : "Chapter added",
        "good"
      );
    } catch {
      toast("Could not add chapter.", "bad");
    } finally {
      setBusy(false);
    }
  }

  // UC07: swap a chapter with its neighbour (-1 = up, +1 = down)
  async function moveChapter(chapterId: number, direction: -1 | 1) {
    setBusy(true);
    try {
      setCourse(await api.post<CourseDetail>(`/courses/${id}/chapters/${chapterId}/move`, { direction }));
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not move the chapter.", "bad");
    } finally {
      setBusy(false);
    }
  }

  async function saveRename() {
    if (!renaming) return;
    setBusy(true);
    try {
      setCourse(
        await api.patch<CourseDetail>(`/courses/${id}/chapters/${renaming.id}`, {
          title: renameVal.trim(),
        })
      );
      setRenaming(null);
      toast("Chapter renamed", "good");
    } catch {
      toast("Could not rename.", "bad");
    } finally {
      setBusy(false);
    }
  }

  async function publish() {
    setBusy(true);
    setProblems([]);
    try {
      const updated = await api.post<CourseDetail>(`/courses/${id}/publish`);
      setCourse(updated);
      setPublishOpen(false);
      toast("Course published", "good");
    } catch (err) {
      if (err instanceof ApiError && err.problems?.length) {
        setProblems(err.problems);
      } else {
        toast(err instanceof ApiError ? err.message : "Could not publish.", "bad");
      }
    } finally {
      setBusy(false);
    }
  }

  if (!course) {
    return (
      <div className="page">
        <Skeleton w="40%" h={34} />
        <div style={{ height: 24 }} />
        <div className="grid g2">
          <Skeleton h={120} />
          <Skeleton h={120} />
        </div>
      </div>
    );
  }

  const published = course.status === "published";
  const approved = course.chapters.filter((c) => c.script_status === "approved").length;

  return (
    <div className="page">
      <div className="crumbs">
        <button onClick={() => router.push("/teacher")}>Courses</button>
        <span className="sep">/</span>
        <span>{course.name}</span>
      </div>

      <div className="phead">
        <div>
          <div className="eyebrow">
            {published ? "Published course" : "Draft course"}
          </div>
          <h1>{course.name}</h1>
          <div className="row" style={{ gap: 10, marginTop: 12 }}>
            <Badge tone={published ? "pub" : "draft"} pip={published}>
              {course.status}
            </Badge>
            <span className="chip">
              <Icon name="lock" size={13} /> Join code
              <span className="mono" style={{ fontWeight: 600, color: "var(--ink)", letterSpacing: "0.1em" }}>
                {course.join_code}
              </span>
            </span>
          </div>
        </div>
        <div className="row" style={{ gap: 10 }}>
          {published ? (
            <button className="btn btn-ghost" onClick={() => router.push(`/teacher/analytics?course=${course.id}`)}>
              <Icon name="chart" size={16} /> Analytics
            </button>
          ) : (
            <button
              className="btn btn-primary"
              onClick={() => {
                setProblems([]);
                setPublishOpen(true);
              }}
            >
              <Icon name="upload" size={16} /> Publish
            </button>
          )}
          <button className="btn btn-icon btn-ghost" aria-label="Delete course" title="Delete course" onClick={() => setDelCourseOpen(true)}>
            <Icon name="trash" size={16} />
          </button>
        </div>
      </div>

      <div className="grid g4" style={{ marginBottom: 26 }}>
        <div className="card kpi">
          <div className="ico"><Icon name="layers" size={18} /></div>
          <Stat value={course.chapter_count} label="Chapters" />
        </div>
        <div className="card kpi">
          <div className="ico"><Icon name="check" size={18} /></div>
          <Stat value={`${approved}/${course.chapter_count}`} label="Scripts ready" />
        </div>
        <div className="card kpi">
          <div className="ico"><Icon name="user" size={18} /></div>
          <Stat value={course.enrolled} label="Enrolled" />
        </div>
        <div className="card kpi">
          <div className="ico"><Icon name="chat" size={18} /></div>
          <Stat value={course.ai_questions} label="AI questions" />
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "1.6fr 1fr", alignItems: "start" }}>
        <div>
          <div className="row between" style={{ marginBottom: 14 }}>
            <h2 className="display" style={{ fontSize: 22, fontWeight: 500 }}>
              Chapters
            </h2>
            <button className="btn btn-ghost btn-sm" onClick={addChapter} disabled={busy}>
              <Icon name="plus" size={15} /> Add chapter
            </button>
          </div>
          <div className="col" style={{ gap: 12 }}>
            {course.chapters.map((ch, idx) => (
              <div key={ch.id} className="card card-pad row between">
                <div className="row" style={{ gap: 14 }}>
                  <span
                    className="mono"
                    style={{
                      width: 30,
                      height: 30,
                      display: "grid",
                      placeItems: "center",
                      borderRadius: 8,
                      background: "var(--paper-2)",
                      color: "var(--ink-3)",
                      fontSize: 12,
                      flex: "none",
                    }}
                  >
                    {ch.order_index}
                  </span>
                  <div className="col" style={{ gap: 5 }}>
                    <span style={{ fontWeight: 600, fontSize: 15 }}>
                      {ch.title || <span className="dim">Untitled chapter</span>}
                    </span>
                    <div className="row" style={{ gap: 8 }}>
                      <Badge tone={SCRIPT_TONE[ch.script_status]} pip={ch.script_status !== "processing"}>
                        {ch.script_status}
                      </Badge>
                      <span className="dim" style={{ fontSize: 12 }}>
                        {ch.slide_count} slides · {ch.material_count} materials
                        {ch.has_quiz ? " · quiz" : ""}
                      </span>
                    </div>
                  </div>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <button
                    className="btn btn-icon btn-ghost"
                    aria-label="Move chapter up"
                    title="Move up"
                    disabled={busy || idx === 0}
                    onClick={() => moveChapter(ch.id, -1)}
                  >
                    <span style={{ display: "inline-flex", transform: "rotate(-90deg)" }}>
                      <Icon name="chevron" size={16} />
                    </span>
                  </button>
                  <button
                    className="btn btn-icon btn-ghost"
                    aria-label="Move chapter down"
                    title="Move down"
                    disabled={busy || idx === course.chapters.length - 1}
                    onClick={() => moveChapter(ch.id, 1)}
                  >
                    <span style={{ display: "inline-flex", transform: "rotate(90deg)" }}>
                      <Icon name="chevron" size={16} />
                    </span>
                  </button>
                  <button
                    className="btn btn-icon btn-ghost"
                    aria-label="Rename"
                    onClick={() => {
                      setRenaming(ch);
                      setRenameVal(ch.title);
                    }}
                  >
                    <Icon name="edit" size={16} />
                  </button>
                  <button
                    className="btn btn-icon btn-ghost"
                    aria-label="Delete chapter"
                    onClick={() => setDelChapter(ch)}
                  >
                    <Icon name="trash" size={16} />
                  </button>
                  <button
                    className="btn btn-soft btn-sm"
                    onClick={() => router.push(`/teacher/course/${course.id}/chapter/${ch.id}`)}
                  >
                    Open <Icon name="arrow" size={15} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        <AvatarConfigCard
          courseId={course.id}
          avatar={course.avatar}
          onSaved={(c) => setCourse(c)}
        />
      </div>

      {/* rename modal */}
      <Modal
        open={!!renaming}
        onClose={() => !busy && setRenaming(null)}
        title="Rename chapter"
        footer={
          <>
            <button className="btn btn-ghost" onClick={() => setRenaming(null)} disabled={busy}>
              Cancel
            </button>
            <button className="btn btn-primary" onClick={saveRename} disabled={busy}>
              Save
            </button>
          </>
        }
      >
        <div className="field">
          <label htmlFor="cht">Chapter title</label>
          <input
            id="cht"
            className="input"
            autoFocus
            value={renameVal}
            onChange={(e) => setRenameVal(e.target.value)}
            placeholder="Foundations of Software Engineering"
            onKeyDown={(e) => e.key === "Enter" && saveRename()}
          />
        </div>
      </Modal>

      {/* publish modal */}
      <Modal
        open={publishOpen}
        onClose={() => !busy && setPublishOpen(false)}
        title="Publish course?"
        footer={
          <>
            <button className="btn btn-ghost" onClick={() => setPublishOpen(false)} disabled={busy}>
              Cancel
            </button>
            <button className="btn btn-primary" onClick={publish} disabled={busy}>
              {busy ? "Publishing…" : "Publish"}
            </button>
          </>
        }
      >
        <p>
          Once published, students can enroll with{" "}
          <span className="mono" style={{ fontWeight: 600 }}>{course.join_code}</span> and
          begin the lectures. Every chapter needs an approved script first.
        </p>
        {problems.length > 0 && (
          <div className="auth-err" style={{ textAlign: "left" }}>
            <strong>Not ready to publish:</strong>
            <ul style={{ margin: "8px 0 0 18px" }}>
              {problems.map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          </div>
        )}
      </Modal>

      <ConfirmModal
        open={delCourseOpen}
        onClose={() => !busy && setDelCourseOpen(false)}
        onConfirm={removeCourse}
        title="Delete course?"
        body={`"${course.name}" and all its chapters, slides, materials, and quizzes will be permanently deleted. This cannot be undone.`}
        confirmLabel="Delete course"
        danger
        busy={busy}
      />

      <ConfirmModal
        open={!!delChapter}
        onClose={() => !busy && setDelChapter(null)}
        onConfirm={removeChapter}
        title="Delete chapter?"
        body={`"${delChapter?.title || `Chapter ${delChapter?.order_index ?? ""}`}" and its slides, materials, and quiz will be permanently deleted.`}
        confirmLabel="Delete chapter"
        danger
        busy={busy}
      />
    </div>
  );
}
