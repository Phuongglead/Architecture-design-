"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Badge, Stat, Skeleton, Empty } from "@/components/UI";
import { Modal } from "@/components/Modal";
import type { Course, CourseDetail } from "@/lib/types";

export default function TeacherCoursesPage() {
  const router = useRouter();
  const toast = useToast();
  const [courses, setCourses] = useState<Course[] | null>(null);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [chapters, setChapters] = useState(3);
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setCourses(await api.get<Course[]>("/courses"));
    } catch {
      setCourses([]);
      toast("Could not load courses.", "bad");
    }
  }
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function create() {
    if (!name.trim()) {
      toast("Give the course a name.", "bad");
      return;
    }
    setBusy(true);
    try {
      const course = await api.post<CourseDetail>("/courses", {
        name: name.trim(),
        chapters,
      });
      setCreating(false);
      setName("");
      setChapters(3);
      toast("Course created", "good");
      router.push(`/teacher/course/${course.id}`);
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not create.", "bad");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <div className="phead">
        <div>
          <div className="eyebrow">Teaching</div>
          <h1>Courses</h1>
          <p className="sub">
            Author AI-narrated lectures, then publish for students to enroll.
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setCreating(true)}>
          <Icon name="plus" size={16} /> New course
        </button>
      </div>

      {courses === null ? (
        <div className="grid g3">
          {[0, 1, 2].map((i) => (
            <div key={i} className="card card-pad col" style={{ gap: 14 }}>
              <Skeleton w="70%" h={22} />
              <Skeleton w="40%" />
              <Skeleton h={40} />
            </div>
          ))}
        </div>
      ) : courses.length === 0 ? (
        <div className="card">
          <Empty
            title="No courses yet"
            hint="Create your first course to start authoring AI-narrated lectures."
            action={
              <button className="btn btn-primary btn-sm" onClick={() => setCreating(true)}>
                <Icon name="plus" size={15} /> New course
              </button>
            }
          />
        </div>
      ) : (
        <div className="grid g3 stagger">
          {courses.map((c) => (
            <button
              key={c.id}
              className="card card-pad card-hover col"
              style={{ gap: 16, textAlign: "left", alignItems: "stretch" }}
              onClick={() => router.push(`/teacher/course/${c.id}`)}
            >
              <div className="row between" style={{ alignItems: "flex-start" }}>
                <Badge tone={c.status === "published" ? "pub" : "draft"} pip={c.status === "published"}>
                  {c.status}
                </Badge>
                <span className="mono" style={{ fontSize: 11, color: "var(--ink-3)" }}>
                  {c.join_code}
                </span>
              </div>
              <div
                className="display"
                style={{ fontSize: 21, fontWeight: 500, letterSpacing: "-0.01em", lineHeight: 1.15 }}
              >
                {c.name}
              </div>
              <div className="row" style={{ gap: 22, marginTop: "auto" }}>
                <Stat value={c.chapter_count} label="Chapters" />
                <Stat value={c.enrolled} label="Enrolled" />
                <Stat value={c.status === "published" ? `${c.avg_score}%` : "—"} label="Avg score" />
              </div>
            </button>
          ))}
        </div>
      )}

      <Modal
        open={creating}
        onClose={() => !busy && setCreating(false)}
        title="New course"
        footer={
          <>
            <button className="btn btn-ghost" onClick={() => setCreating(false)} disabled={busy}>
              Cancel
            </button>
            <button className="btn btn-primary" onClick={create} disabled={busy}>
              {busy ? "Creating…" : "Create"}
            </button>
          </>
        }
      >
        <div className="field">
          <label htmlFor="cname">Course name</label>
          <input
            id="cname"
            className="input"
            value={name}
            autoFocus
            onChange={(e) => setName(e.target.value)}
            placeholder="Introduction to Software Engineering"
            onKeyDown={(e) => e.key === "Enter" && create()}
          />
        </div>
        <div className="field">
          <label htmlFor="cchap">Starting chapters</label>
          <input
            id="cchap"
            className="input"
            type="number"
            min={1}
            max={20}
            value={chapters}
            onChange={(e) => setChapters(Math.max(1, Math.min(20, Number(e.target.value) || 1)))}
          />
          <span className="hint">You can add or remove chapters later.</span>
        </div>
      </Modal>
    </div>
  );
}
