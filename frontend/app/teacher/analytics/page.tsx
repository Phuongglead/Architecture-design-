"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Bar, Stat, Skeleton, Empty, Badge } from "@/components/UI";
import type { Course, CourseAnalytics, Heatmap } from "@/lib/types";

const STATE_TONE = { active: "info", finished: "approved", missed: "pending" } as const;

function HeatRow({ label, values, slides, tone }: { label: string; values: number[]; slides: string[]; tone: string }) {
  const max = Math.max(1, ...values);
  return (
    <div className="col" style={{ gap: 8 }}>
      <span className="kicker">{label}</span>
      <div className="heatmap">
        {values.map((v, i) => (
          <div key={i} className="heat-col" title={`${slides[i] ?? `Slide ${i + 1}`}: ${v}`}>
            <div className="heat-bar" style={{ height: `${(v / max) * 100}%`, background: tone }} />
            <span className="heat-n tnum">{v}</span>
            <span className="heat-i mono">{i + 1}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function Analytics() {
  const params = useSearchParams();
  const router = useRouter();
  const toast = useToast();
  const courseId = params.get("course");

  const [courses, setCourses] = useState<Course[] | null>(null);
  const [data, setData] = useState<CourseAnalytics | null>(null);
  const [chapterId, setChapterId] = useState<number | null>(null);
  const [heat, setHeat] = useState<Heatmap | null>(null);

  useEffect(() => {
    if (courseId) return;
    api.get<Course[]>("/courses").then(setCourses).catch(() => setCourses([]));
  }, [courseId]);

  useEffect(() => {
    if (!courseId) return;
    setData(null);
    api
      .get<CourseAnalytics>(`/analytics/courses/${courseId}`)
      .then((d) => {
        setData(d);
        setChapterId(d.chapters[0]?.id ?? null);
      })
      .catch(() => toast("Could not load analytics.", "bad"));
  }, [courseId, toast]);

  useEffect(() => {
    if (!chapterId) return;
    setHeat(null);
    api.get<Heatmap>(`/analytics/chapters/${chapterId}/heatmap`).then(setHeat).catch(() => setHeat(null));
  }, [chapterId]);

  async function exportCsv() {
    if (!courseId || !data) return;
    try {
      const blob = await api.blob(`/analytics/courses/${courseId}/export.csv`);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${data.name.replace(/\s+/g, "_")}_analytics.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      toast("Export failed.", "bad");
    }
  }

  // course picker
  if (!courseId) {
    return (
      <div className="page">
        <div className="phead"><div><div className="eyebrow">Teaching</div><h1>Analytics</h1>
          <p className="sub">Pick a course to see engagement, scores, and slide heatmaps.</p></div></div>
        {courses === null ? (
          <div className="grid g3"><Skeleton h={90} /><Skeleton h={90} /><Skeleton h={90} /></div>
        ) : courses.length === 0 ? (
          <div className="card"><Empty title="No courses yet" hint="Create and publish a course first." /></div>
        ) : (
          <div className="grid g3 stagger">
            {courses.map((c) => (
              <button key={c.id} className="card card-pad card-hover col" style={{ gap: 10, textAlign: "left", alignItems: "stretch" }}
                onClick={() => router.push(`/teacher/analytics?course=${c.id}`)}>
                <span style={{ fontWeight: 600, fontSize: 15 }}>{c.name}</span>
                <span className="dim" style={{ fontSize: 12 }}>{c.enrolled} enrolled · {c.chapter_count} chapters</span>
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (!data) return <div className="page"><Skeleton w="40%" h={32} /><div style={{ height: 24 }} /><div className="grid g4"><Skeleton h={90} /><Skeleton h={90} /><Skeleton h={90} /><Skeleton h={90} /></div></div>;

  return (
    <div className="page page-wide">
      <div className="crumbs">
        <button onClick={() => router.push("/teacher/analytics")}>Analytics</button>
        <span className="sep">/</span><span>{data.name}</span>
      </div>
      <div className="phead">
        <div><div className="eyebrow">Course analytics</div><h1>{data.name}</h1></div>
        <button className="btn btn-ghost" onClick={exportCsv}><Icon name="download" size={16} /> Export CSV</button>
      </div>

      <div className="grid g4" style={{ marginBottom: 26 }}>
        <div className="card kpi"><div className="ico"><Icon name="user" size={18} /></div><Stat value={data.enrolled} label="Enrolled" /></div>
        <div className="card kpi"><div className="ico"><Icon name="award" size={18} /></div><Stat value={`${data.avg_score}%`} label="Avg quiz score" /></div>
        <div className="card kpi"><div className="ico"><Icon name="chat" size={18} /></div><Stat value={data.ai_questions} label="AI questions" /></div>
        <div className="card kpi"><div className="ico"><Icon name="check" size={18} /></div><Stat value={data.engagement.finished} label="Finished" /></div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: "1.4fr 1fr", alignItems: "start" }}>
        <div className="col" style={{ gap: 14 }}>
          <h2 className="display" style={{ fontSize: 22, fontWeight: 500 }}>Students</h2>
          {data.students.length === 0 ? (
            <div className="card"><Empty title="No students enrolled" hint="Share the join code to get started." /></div>
          ) : (
            <div className="card" style={{ overflow: "hidden" }}>
              <table className="tbl">
                <thead><tr><th>Student</th><th>Status</th><th style={{ textAlign: "right" }}>Score</th><th style={{ textAlign: "right" }}>Q&amp;A</th><th style={{ width: 120 }}>Completion</th></tr></thead>
                <tbody>
                  {data.students.map((s, i) => (
                    <tr key={i}>
                      <td style={{ fontWeight: 600 }}>{s.name}</td>
                      <td><Badge tone={STATE_TONE[s.state]} pip>{s.state}</Badge></td>
                      <td style={{ textAlign: "right" }} className="tnum">{s.score}%</td>
                      <td style={{ textAlign: "right" }} className="tnum">{s.questions}</td>
                      <td><Bar value={s.completion} good={s.completion >= 100} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="card card-pad col" style={{ gap: 16 }}>
          <div className="row between">
            <span className="kicker">Slide heatmap</span>
            <select className="select" style={{ width: "auto", padding: "5px 9px" }} value={chapterId ?? ""}
              onChange={(e) => setChapterId(Number(e.target.value))}>
              {data.chapters.map((c) => <option key={c.id} value={c.id}>Ch.{c.order_index} {c.title}</option>)}
            </select>
          </div>
          {!heat ? <Skeleton h={140} /> : heat.slides.length === 0 ? (
            <p className="dim" style={{ fontSize: 13 }}>No slides in this chapter.</p>
          ) : (
            <>
              <HeatRow label="Replays per slide" values={heat.replay} slides={heat.slides} tone="var(--accent)" />
              <HeatRow label="Questions per slide" values={heat.question} slides={heat.slides} tone="var(--blue)" />
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default function AnalyticsPage() {
  return (
    <Suspense fallback={<div className="page"><Skeleton w="40%" h={32} /></div>}>
      <Analytics />
    </Suspense>
  );
}
