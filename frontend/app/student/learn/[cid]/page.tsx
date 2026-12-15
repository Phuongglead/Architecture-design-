"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { speak, pause as ttsPause, resume as ttsResume, cancel as ttsCancel, warmVoices, configureTTS, setRate } from "@/lib/tts";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Lumen } from "@/components/Lumen";
import { Bar, Skeleton } from "@/components/UI";
import { AskPanel } from "@/components/AskPanel";
import type { ChapterContent } from "@/lib/types";

export default function LearnPage() {
  const { cid } = useParams<{ cid: string }>();
  const router = useRouter();
  const toast = useToast();

  const [data, setData] = useState<ChapterContent | null>(null);
  const [idx, setIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [caption, setCaption] = useState(0);
  const [ask, setAsk] = useState(false);
  const [quizPrompt, setQuizPrompt] = useState(false);
  const SPEEDS = [1.0, 1.25, 1.5, 1.75, 2.0];
  const [speed, setSpeed] = useState(() => {
    const saved = typeof window !== "undefined" ? parseFloat(localStorage.getItem("tts_speed") ?? "") : NaN;
    const initial = SPEEDS.includes(saved) ? saved : 1.0;
    setRate(initial);
    return initial;
  });
  const cycleSpeed = useCallback(() => {
    setSpeed((prev) => {
      const next = SPEEDS[(SPEEDS.indexOf(prev) + 1) % SPEEDS.length];
      setRate(next);
      localStorage.setItem("tts_speed", String(next));
      return next;
    });
  }, []);

  const idxRef = useRef(0);
  const dataRef = useRef<ChapterContent | null>(null);
  const visited = useRef<Set<number>>(new Set());
  const maxIdx = useRef(0);
  const started = useRef(false); // an utterance is in progress (speaking or paused)
  const seconds = useRef(0);

  // Pre-group script words into fixed-width lines so the 2-line display never shifts mid-line.
  const captionLines = useMemo<string[][]>(() => {
    const script = data?.slides[idx]?.script ?? "";
    if (!script) return [];
    const words = script.split(" ");
    const CHARS = 50;
    const lines: string[][] = [];
    let cur: string[] = [];
    let len = 0;
    for (const w of words) {
      const add = (cur.length ? 1 : 0) + w.length;
      if (len + add > CHARS && cur.length > 0) {
        lines.push(cur);
        cur = [w];
        len = w.length;
      } else {
        cur.push(w);
        len += add;
      }
    }
    if (cur.length) lines.push(cur);
    return lines;
  }, [data, idx]);

  const sync = useCallback((replayed?: number) => {
    const d = dataRef.current;
    if (!d || d.slides.length === 0) return;
    const completion = Math.round(((maxIdx.current + 1) / d.slides.length) * 100);
    api
      .post("/learn/progress", {
        chapter_id: d.id,
        last_slide_index: idxRef.current,
        slides_visited: [...visited.current],
        time_spent_seconds: seconds.current,
        completion_percentage: completion,
        replayed_slide: replayed ?? null,
      })
      .catch(() => {});
  }, []);

  // load chapter
  useEffect(() => {
    warmVoices();
    api
      .get<{ tts_provider: string }>("/config")
      .then((c) => configureTTS(c.tts_provider === "groq" ? "groq" : "browser"))
      .catch(() => {});
    api
      .get<ChapterContent>(`/learn/chapters/${cid}`)
      .then((d) => {
        setData(d);
        dataRef.current = d;
        const start = Math.min(d.last_slide_index, Math.max(0, d.slides.length - 1));
        setIdx(start);
        idxRef.current = start;
        visited.current.add(start);
        maxIdx.current = Math.max(0, d.last_slide_index);
        setCaption(d.slides[start]?.script.length ?? 0);
      })
      .catch(() => {
        toast("Could not open this chapter.", "bad");
        router.push("/student/courses");
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cid]);

  // time ticker + periodic sync + unmount flush
  useEffect(() => {
    const tick = setInterval(() => (seconds.current += 1), 1000);
    const flush = setInterval(() => sync(), 10000);
    return () => {
      clearInterval(tick);
      clearInterval(flush);
      ttsCancel();
      sync();
    };
  }, [sync]);

  const speakSlide = useCallback(
    (i: number) => {
      const d = dataRef.current;
      if (!d || !d.slides[i]) return;
      ttsCancel();
      setCaption(0);
      started.current = true;
      setPlaying(true);
      speak(d.slides[i].script, {
        voice: d.avatar.voice_persona,
        onBoundary: (c) => setCaption(c),
        onEnd: () => {
          started.current = false;
          if (i + 1 < d.slides.length) {
            go(i + 1, { autoplay: true });
          } else {
            setPlaying(false);
            setCaption(d.slides[i].script.length);
            // lecture finished narrating — nudge toward the quiz milestone if one exists
            if (d.has_quiz) setQuizPrompt(true);
          }
        },
      });
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  );

  const go = useCallback(
    (i: number, opts: { autoplay?: boolean } = {}) => {
      const d = dataRef.current;
      if (!d || i < 0 || i >= d.slides.length) return;
      const replayed = visited.current.has(i) && i < idxRef.current ? i : undefined;
      ttsCancel();
      started.current = false;
      setIdx(i);
      idxRef.current = i;
      visited.current.add(i);
      maxIdx.current = Math.max(maxIdx.current, i);
      sync(replayed);
      if (opts.autoplay) speakSlide(i);
      else {
        setPlaying(false);
        setCaption(d.slides[i].script.length);
      }
    },
    [sync, speakSlide]
  );

  function toggle() {
    if (playing) {
      ttsPause();
      setPlaying(false);
    } else if (started.current) {
      ttsResume();
      setPlaying(true);
    } else {
      speakSlide(idx);
    }
  }

  function openAsk() {
    if (playing) {
      ttsPause();
      setPlaying(false);
    }
    setAsk(true);
  }

  if (!data) {
    return (
      <div className="stage">
        <div className="stage-main"><Skeleton h={320} style={{ background: "var(--stage-2)" }} /></div>
      </div>
    );
  }

  const slide = data.slides[idx];
  const total = data.slides.length;
  const completion = Math.round(((maxIdx.current + 1) / Math.max(1, total)) * 100);

  return (
    <div className={`stage ${ask ? "with-ask" : ""}`}>
      <div className="stage-col">
        <header className="stage-top">
          <button className="ghosted" onClick={() => router.push("/student/courses")}>
            <Icon name="back" size={16} /> {data.course_name}
          </button>
          <div className="row" style={{ gap: 14 }}>
            <span className="mono" style={{ fontSize: 12, color: "var(--accent-3)" }}>
              {String(idx + 1).padStart(2, "0")} / {String(total).padStart(2, "0")}
            </span>
            {data.has_quiz && (
              <button className="btn btn-soft btn-sm" onClick={() => router.push(`/student/quiz/${data.id}`)}>
                <Icon name="award" size={15} /> Take quiz
              </button>
            )}
          </div>
        </header>

        {!slide ? (
          <div className="stage-main"><p className="dim">This chapter has no slides yet.</p></div>
        ) : (
          <div className="stage-main">
            <div className="slide-frame">
              {slide.html ? (
                <div className="slide-html" dangerouslySetInnerHTML={{ __html: slide.html }} />
              ) : (
                <div className="slide-card">
                  <div className="kicker">{slide.kicker || `Slide ${idx + 1}`}</div>
                  <h1 className="display slide-title">{slide.title}</h1>
                  {slide.bullets.length > 0 && (
                    <ul className="slide-bullets">
                      {slide.bullets.map((b, i) => <li key={i}>{b}</li>)}
                    </ul>
                  )}
                </div>
              )}
            </div>
            <div className="slide-caption-bar">
              <Lumen size={52} state={playing ? "speaking" : "idle"} />
              <div className="caption serif">{(() => {
                if (!captionLines.length) return null;
                // find active word index from char offset
                const allWords = captionLines.flat();
                let activeWord = allWords.length - 1;
                let acc = 0;
                for (let i = 0; i < allWords.length; i++) {
                  acc += allWords[i].length + 1;
                  if (acc > caption) { activeWord = i; break; }
                }
                // which line contains activeWord
                let lineIdx = 0;
                let wordCount = 0;
                for (let l = 0; l < captionLines.length; l++) {
                  wordCount += captionLines[l].length;
                  if (activeWord < wordCount) { lineIdx = l; break; }
                }
                const prevLine = lineIdx > 0 ? captionLines[lineIdx - 1] : null;
                const curLine = captionLines[lineIdx];
                let lineStart = 0;
                for (let l = 0; l < lineIdx; l++) lineStart += captionLines[l].length;
                const activeInLine = activeWord - lineStart;
                return (
                  <>
                    <p className="caption-line caption-line--prev">{prevLine ? prevLine.join(" ") : " "}</p>
                    <p className="caption-line">
                      {curLine.map((w, i) => (
                        <span key={i} className={i === activeInLine ? "caption-word caption-word--active" : "caption-word"}>
                          {w}{i < curLine.length - 1 ? " " : ""}
                        </span>
                      ))}
                    </p>
                  </>
                );
              })()}</div>
            </div>
          </div>
        )}

        <footer className="stage-controls">
          <Bar value={completion} className="stage-bar" good={completion >= 100} />
          <div className="row between" style={{ width: "100%" }}>
            <button className="ctrl" onClick={() => go(idx - 1, { autoplay: playing })} disabled={idx === 0} aria-label="Previous">
              <Icon name="prev" size={20} />
            </button>
            <button className="ctrl ctrl-play" onClick={toggle} aria-label={playing ? "Pause" : "Play"}>
              <Icon name={playing ? "pause" : "play"} size={24} />
            </button>
            <button className="ctrl" onClick={() => go(idx + 1, { autoplay: playing })} disabled={idx >= total - 1} aria-label="Next">
              <Icon name="next" size={20} />
            </button>
            <button className="ctrl ctrl-ask" onClick={openAsk} aria-label="Ask a question">
              <Icon name="chat" size={20} />
            </button>
            <button className="ctrl" onClick={cycleSpeed} aria-label={`Speed ${speed}x`} style={{ fontSize: "0.75rem", fontWeight: 600, minWidth: 36 }}>
              {speed}×
            </button>
          </div>
        </footer>
      </div>

      {ask && <AskPanel chapterId={data.id} slideIndex={idx} onClose={() => setAsk(false)} />}

      {quizPrompt && data.has_quiz && (
        <div className="quiz-prompt-scrim" role="dialog" aria-label="Quiz ready">
          <div className="quiz-prompt-card">
            <Lumen size={64} state="idle" />
            <div className="kicker" style={{ color: "var(--accent-3)" }}>Lecture complete</div>
            <h2 className="display">Ready to test what you learned?</h2>
            <p>You've reached the end of this chapter. Take the quiz now to check your understanding, or revisit any slide first.</p>
            <div className="row" style={{ gap: 10, marginTop: 6 }}>
              <button className="btn btn-primary" onClick={() => router.push(`/student/quiz/${data.id}`)}>
                <Icon name="award" size={16} /> Take quiz
              </button>
              <button className="btn btn-ghost" onClick={() => setQuizPrompt(false)}>
                Keep reviewing
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
