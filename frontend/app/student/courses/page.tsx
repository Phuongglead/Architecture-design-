"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Bar, Skeleton, Empty } from "@/components/UI";
import { Modal } from "@/components/Modal";
import type { EnrolledCourse } from "@/lib/types";

export default function StudentCoursesPage() {
  const router = useRouter();
  const toast = useToast();
  const [courses, setCourses] = useState<EnrolledCourse[] | null>(null);
  const [joining, setJoining] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      setCourses(await api.get<EnrolledCourse[]>("/enroll"));
    } catch {
      setCourses([]);
      toast("Could not load your courses.", "bad");
    }
  }
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function join() {
    if (!code.trim()) {
      toast("Enter a join code.", "bad");
      return;
    }
    setBusy(true);
    try {
      await api.post("/enroll", { join_code: code.trim() });
      setJoining(false);
      setCode("");
      toast("Enrolled — welcome aboard!", "good");
      load();
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not join.", "bad");
    } finally {
      setBusy(false);
    }
  }

  async function cont(c: EnrolledCourse) {
    if (c.last_chapter_id) {
      router.push(`/student/learn/${c.last_chapter_id}`);
      return;
    }
    try {
      const ov = await api.get<{ chapters: { id: number }[] }>(`/learn/courses/${c.course_id}`);
      if (ov.chapters[0]) router.push(`/student/learn/${ov.chapters[0].id}`);
      else toast("This course has no chapters yet.", "bad");
    } catch {
      toast("Could not open the course.", "bad");
    }
  }

  return (
    <div className="page">
      <div className="phead">
        <div>
          <div className="eyebrow">Learning</div>
          <h1>My Courses</h1>
          <p className="sub">Pick up where you left off, or join a new course with a code.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setJoining(true)}>
          <Icon name="plus" size={16} /> Join course
        </button>
      </div>

      {courses === null ? (
        <div className="grid g3">
          {[0, 1, 2].map((i) => (
            <div key={i} className="card card-pad col" style={{ gap: 14 }}>
              <Skeleton w="70%" h={22} />
              <Skeleton w="40%" />
              <Skeleton h={36} />
            </div>
          ))}
        </div>
      ) : courses.length === 0 ? (
        <div className="card">
          <Empty
            title="No courses yet"
            hint="Ask your lecturer for a join code, then enter it here to start learning."
            action={
              <button className="btn btn-primary btn-sm" onClick={() => setJoining(true)}>
                <Icon name="plus" size={15} /> Join course
              </button>
            }
          />
        </div>
      ) : (
        <div className="grid g3 stagger">
          {courses.map((c) => (
            <div key={c.course_id} className="card card-pad col" style={{ gap: 16, alignItems: "stretch" }}>
              <div className="row between" style={{ alignItems: "flex-start" }}>
                <span className="kicker">{c.chapter_count} chapters</span>
                <span className="mono" style={{ fontSize: 11, color: "var(--ink-3)" }}>{c.join_code}</span>
              </div>
              <div className="display" style={{ fontSize: 21, fontWeight: 500, letterSpacing: "-0.01em", lineHeight: 1.15 }}>
                {c.name}
              </div>
              <div className="col" style={{ gap: 7, marginTop: "auto" }}>
                <div className="row between" style={{ fontSize: 12 }}>
                  <span className="dim">{c.time_spent_label} spent</span>
                  <span className="tnum" style={{ fontWeight: 600 }}>{Math.round(c.completion)}%</span>
                </div>
                <Bar value={c.completion} good={c.completion >= 100} />
              </div>
              <button className="btn btn-primary btn-sm" onClick={() => cont(c)}>
                <Icon name={c.current ? "play" : "book"} size={15} /> {c.current ? "Continue" : "Start learning"}
              </button>
            </div>
          ))}
        </div>
      )}

      <Modal
        open={joining}
        onClose={() => !busy && setJoining(false)}
        title="Join a course"
        footer={
          <>
            <button className="btn btn-ghost" onClick={() => setJoining(false)} disabled={busy}>Cancel</button>
            <button className="btn btn-primary" onClick={join} disabled={busy}>{busy ? "Joining…" : "Join"}</button>
          </>
        }
      >
        <div className="field">
          <label htmlFor="jc">Course join code</label>
          <input
            id="jc"
            className="input code-input"
            value={code}
            autoFocus
            maxLength={12}
            onChange={(e) => setCode(e.target.value.toUpperCase())}
            placeholder="SE204X"
            onKeyDown={(e) => e.key === "Enter" && join()}
          />
          <span className="hint">Codes are case-insensitive. Ask your lecturer if you don’t have one.</span>
        </div>
      </Modal>
    </div>
  );
}
