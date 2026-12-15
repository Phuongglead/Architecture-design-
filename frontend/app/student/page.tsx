"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuth } from "@/components/Auth";
import { Icon } from "@/components/Icon";
import { Lumen } from "@/components/Lumen";
import { Bar, Ring, Stat, Skeleton, Empty, Badge } from "@/components/UI";
import type { DashboardData } from "@/lib/types";

export default function StudentDashboard() {
  const router = useRouter();
  const { user } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [tips, setTips] = useState<string[] | null>(null);

  useEffect(() => {
    api.get<DashboardData>("/dashboard").then(setData).catch(() => setData(null));
    api
      .get<{ suggestions: string[] }>("/dashboard/suggestions")
      .then((r) => setTips(r.suggestions))
      .catch(() => setTips([]));
  }, []);

  const pct = data && data.chapters_total ? (data.chapters_completed / data.chapters_total) * 100 : 0;

  return (
    <div className="page">
      <div className="phead">
        <div>
          <div className="eyebrow">Learning</div>
          <h1>Welcome back, {user?.name?.split(" ")[0] ?? "there"}</h1>
          <p className="sub">Your progress, recommendations, and quiz history at a glance.</p>
        </div>
      </div>

      {!data ? (
        <div className="grid g3"><Skeleton h={120} /><Skeleton h={120} /><Skeleton h={120} /></div>
      ) : (
        <>
          <div className="grid g3" style={{ marginBottom: 26 }}>
            <div className="card card-pad row" style={{ gap: 18 }}>
              <Ring value={pct} size={66} label={`${data.chapters_completed}`} />
              <Stat value={`${data.chapters_completed}/${data.chapters_total}`} label="Chapters completed" />
            </div>
            <div className="card kpi">
              <div className="ico"><Icon name="flame" size={18} /></div>
              <Stat value={data.streak_days} label="Day streak" />
            </div>
            <div className="card kpi">
              <div className="ico"><Icon name="book" size={18} /></div>
              <Stat value={data.courses.length} label="Enrolled courses" />
            </div>
          </div>

          {/* Claude study suggestions */}
          <div className="card card-pad row" style={{ gap: 18, alignItems: "flex-start", marginBottom: 26 }}>
            <Lumen size={56} state="thinking" />
            <div className="col" style={{ gap: 10, flex: 1 }}>
              <span className="kicker">Lumen suggests</span>
              {tips === null ? (
                <Skeleton w="80%" />
              ) : tips.length === 0 ? (
                <p className="muted">Start a lecture to get personalised recommendations.</p>
              ) : (
                <ul className="suggest">
                  {tips.map((t, i) => (
                    <li key={i}><Icon name="sparkle" size={14} /> <span>{t}</span></li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", alignItems: "start" }}>
            <div className="col" style={{ gap: 14 }}>
              <h2 className="display" style={{ fontSize: 22, fontWeight: 500 }}>Continue learning</h2>
              {data.courses.length === 0 ? (
                <div className="card"><Empty title="No courses yet" hint="Join a course to begin." action={
                  <button className="btn btn-primary btn-sm" onClick={() => router.push("/student/courses")}>Browse courses</button>
                } /></div>
              ) : (
                data.courses.map((c) => (
                  <button key={c.course_id} className="card card-pad card-hover col" style={{ gap: 10, textAlign: "left", alignItems: "stretch" }}
                    onClick={() => router.push("/student/courses")}>
                    <div className="row between">
                      <span style={{ fontWeight: 600, fontSize: 15 }}>{c.name}</span>
                      <span className="tnum dim" style={{ fontSize: 12 }}>{Math.round(c.completion)}%</span>
                    </div>
                    <Bar value={c.completion} good={c.completion >= 100} />
                    <span className="dim" style={{ fontSize: 12 }}>{c.time_spent_label} spent</span>
                  </button>
                ))
              )}
            </div>

            <div className="col" style={{ gap: 14 }}>
              <h2 className="display" style={{ fontSize: 22, fontWeight: 500 }}>Quiz history</h2>
              {data.quiz_history.length === 0 ? (
                <div className="card"><Empty title="No quizzes yet" hint="Quiz results appear here after you take one." /></div>
              ) : (
                <div className="card" style={{ overflow: "hidden" }}>
                  <table className="tbl">
                    <thead>
                      <tr><th>Quiz</th><th>Chapter</th><th style={{ textAlign: "right" }}>Score</th></tr>
                    </thead>
                    <tbody>
                      {data.quiz_history.map((q, i) => (
                        <tr key={i}>
                          <td>{q.quiz}</td>
                          <td className="dim">{q.chapter}</td>
                          <td style={{ textAlign: "right" }}>
                            {q.state === "done" ? (
                              <span className="tnum" style={{ fontWeight: 600 }}>{q.score}%</span>
                            ) : q.state === "pending" ? (
                              <Badge tone="info">awaiting grading</Badge>
                            ) : (
                              <Badge tone="pending">missed</Badge>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
