"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/components/Toast";
import { Icon } from "@/components/Icon";
import { Badge, Skeleton, Spinner, Empty } from "@/components/UI";
import { ConfirmModal } from "@/components/Modal";
import { QuizBuilder } from "@/components/QuizBuilder";
import { Lumen } from "@/components/Lumen";
import type { CourseDetail, Chapter, Slide, Material, Job } from "@/lib/types";

const SCRIPT_TONE: Record<Chapter["script_status"], "pending" | "info" | "approved"> = {
  pending: "pending",
  processing: "info",
  approved: "approved",
};

export default function ChapterAuthorPage() {
  const { id, cid } = useParams<{ id: string; cid: string }>();
  const router = useRouter();
  const toast = useToast();

  const [course, setCourse] = useState<CourseDetail | null>(null);
  const [slides, setSlides] = useState<Slide[] | null>(null);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [job, setJob] = useState<Job | null>(null);
  const [active, setActive] = useState(0);
  const [scriptDraft, setScriptDraft] = useState("");
  const [titleDraft, setTitleDraft] = useState("");
  const [savingTitle, setSavingTitle] = useState(false);
  const [savingScript, setSavingScript] = useState(false);
  const [scriptSaved, setScriptSaved] = useState(false); // briefly true after a quiet autosave
  const [editHtml, setEditHtml] = useState(false);
  const [savingHtml, setSavingHtml] = useState(false);
  const [delSlide, setDelSlide] = useState<Slide | null>(null);
  const [uploading, setUploading] = useState(false);
  const [quizOpen, setQuizOpen] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  const slideFrameRef = useRef<HTMLDivElement>(null);

  const chapter = course?.chapters.find((c) => String(c.id) === cid) ?? null;

  const loadCourse = useCallback(async () => {
    try {
      setCourse(await api.get<CourseDetail>(`/courses/${id}`));
    } catch {
      toast("Could not load course.", "bad");
      router.push("/teacher");
    }
  }, [id, router, toast]);

  const loadChapter = useCallback(async () => {
    try {
      const [s, m, j] = await Promise.all([
        api.get<Slide[]>(`/chapters/${cid}/slides`),
        api.get<Material[]>(`/chapters/${cid}/materials`),
        api.get<Job | null>(`/chapters/${cid}/job`),
      ]);
      setSlides(s);
      setMaterials(m);
      setJob(j);
    } catch {
      toast("Could not load chapter.", "bad");
    }
  }, [cid, toast]);

  useEffect(() => {
    loadCourse();
    loadChapter();
  }, [loadCourse, loadChapter]);

  // Track unsaved local edits per field. We can't lean on the slide id to know
  // when to reload a draft: SQLite reuses a deleted row's id, so an AI
  // regeneration can replace a slide while keeping the same id (its script flips
  // from empty to full). So we re-seed drafts when the server *content* changes,
  // and use these flags to avoid clobbering in-flight typing — and, crucially,
  // to stop a stale empty draft from autosaving over a freshly generated script.
  const scriptDirty = useRef(false);
  const titleDirty = useRef(false);

  const activeSlideId = slides?.[active]?.id;
  const activeServerScript = slides?.[active]?.script;
  const activeServerTitle = slides?.[active]?.title;

  // (re)seed drafts from the server slide — on slide switch, or when the server
  // copy changes underneath us — unless the user has unsaved edits to that field
  useEffect(() => {
    const s = slides?.[active];
    if (!s) return;
    if (!scriptDirty.current) setScriptDraft(s.script);
    if (!titleDirty.current) setTitleDraft(s.title);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSlideId, activeServerScript, activeServerTitle]);

  // reset transient per-slide UI state only when the *selected* slide changes
  useEffect(() => {
    scriptDirty.current = false;
    titleDirty.current = false;
    setScriptSaved(false);
    setEditHtml(false);
  }, [activeSlideId]);

  // seed contenteditable with the slide's current HTML when edit mode opens
  useEffect(() => {
    if (editHtml && slideFrameRef.current && slides?.[active]) {
      slideFrameRef.current.innerHTML = slides[active].html;
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editHtml]);

  // poll an in-flight generation job until it settles
  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "processing")) return;
    const t = setInterval(async () => {
      try {
        const next = await api.get<Job | null>(`/chapters/${cid}/job`);
        setJob(next);
        if (next && (next.status === "done" || next.status === "failed")) {
          clearInterval(t);
          if (next.status === "done") {
            toast("Lecture script generated", "good");
            await Promise.all([loadCourse(), loadChapter()]);
          } else {
            toast(next.error || "Generation failed.", "bad");
          }
        }
      } catch {
        clearInterval(t);
      }
    }, 1200);
    return () => clearInterval(t);
  }, [job, cid, toast, loadCourse, loadChapter]);

  async function addSlide() {
    try {
      const slide = await api.post<Slide>(`/chapters/${cid}/slides`, {
        title: "New slide",
        kicker: chapter?.title || "Chapter",
        bullets: [],
        script: "",
        takeaways: [],
      });
      setSlides((s) => [...(s ?? []), slide]);
      setActive((slides?.length ?? 0));
      await loadCourse();
    } catch {
      toast("Could not add slide.", "bad");
    }
  }

  // persist the current script draft. quiet=true is the debounced autosave
  // (no toast, shows an inline "Saved" tick); quiet=false is the manual button.
  const persistScript = useCallback(
    async (text: string, slideId: number, quiet: boolean) => {
      setSavingScript(true);
      setScriptSaved(false);
      try {
        const updated = await api.put<Slide>(
          `/chapters/${cid}/slides/${slideId}/script`,
          { script: text }
        );
        scriptDirty.current = false; // saved — let the server copy re-seed again
        setSlides((s) => (s ? s.map((x) => (x.id === updated.id ? updated : x)) : s));
        // saving an approved script flips the chapter back to pending — refresh the badge
        await loadCourse();
        if (quiet) setScriptSaved(true);
        else toast("Script saved", "good");
      } catch {
        if (!quiet) toast("Could not save script.", "bad");
      } finally {
        setSavingScript(false);
      }
    },
    [cid, loadCourse, toast]
  );

  function saveScript() {
    if (!slides?.[active]) return;
    persistScript(scriptDraft, slides[active].id, false);
  }

  // debounced autosave: 800ms after the last keystroke, persist quietly. Gated
  // on scriptDirty so it only ever fires for edits the user actually typed —
  // never for a draft that merely differs from a slide the server just replaced.
  useEffect(() => {
    const slide = slides?.[active];
    if (!slide || !scriptDirty.current || scriptDraft === slide.script) return;
    const t = setTimeout(() => {
      persistScript(scriptDraft, slide.id, true);
    }, 800);
    return () => clearTimeout(t);
  }, [scriptDraft, slides, active, persistScript]);

  async function saveTitle() {
    if (!slides?.[active]) return;
    const trimmed = titleDraft.trim();
    if (trimmed === slides[active].title) return;
    setSavingTitle(true);
    try {
      const updated = await api.put<Slide>(
        `/chapters/${cid}/slides/${slides[active].id}/title`,
        { title: trimmed }
      );
      titleDirty.current = false; // saved — let the server copy re-seed again
      setSlides((s) => s!.map((x) => (x.id === updated.id ? updated : x)));
      await loadCourse(); // an edit sends an approved chapter back to pending (BR08)
    } catch {
      toast("Could not rename slide.", "bad");
    } finally {
      setSavingTitle(false);
    }
  }

  async function saveHtml() {
    if (!slides?.[active] || !slideFrameRef.current) return;
    setSavingHtml(true);
    try {
      const html = slideFrameRef.current.innerHTML;
      const updated = await api.put<Slide>(
        `/chapters/${cid}/slides/${slides[active].id}/html`,
        { html }
      );
      setSlides((s) => s!.map((x) => (x.id === updated.id ? updated : x)));
      setEditHtml(false);
      await loadCourse();
      toast("Slide saved", "good");
    } catch {
      toast("Could not save slide.", "bad");
    } finally {
      setSavingHtml(false);
    }
  }

  async function removeSlide() {
    if (!delSlide) return;
    try {
      await api.del(`/chapters/${cid}/slides/${delSlide.id}`);
      setSlides((s) => s!.filter((x) => x.id !== delSlide.id));
      setActive((a) => Math.max(0, a - 1));
      setDelSlide(null);
      await loadCourse();
      toast("Slide removed", "good");
    } catch {
      toast("Could not remove slide.", "bad");
    }
  }

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) e.target.value = "";
    if (!file) return;
    setUploading(true);
    try {
      const m = await api.upload<Material>(`/chapters/${cid}/materials`, file);
      setMaterials((arr) => [...arr, m]);
      await loadCourse();
      toast("Material uploaded & indexed", "good");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Upload failed.", "bad");
    } finally {
      setUploading(false);
    }
  }

  async function deleteMaterial(m: Material) {
    try {
      await api.del(`/chapters/${cid}/materials/${m.id}`);
      setMaterials((arr) => arr.filter((x) => x.id !== m.id));
      await loadCourse();
      toast("Material deleted", "good");
    } catch {
      toast("Could not delete material.", "bad");
    }
  }

  async function generate() {
    try {
      const j = await api.post<Job>(`/chapters/${cid}/generate`);
      setJob(j);
      toast("Generating lecture with AI…");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not start generation.", "bad");
    }
  }

  async function approve() {
    try {
      await api.post<Job>(`/chapters/${cid}/approve`);
      await loadCourse();
      toast("Script approved", "good");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not approve.", "bad");
    }
  }

  if (!course || slides === null) {
    return (
      <div className="page page-wide">
        <Skeleton w="40%" h={32} />
        <div style={{ height: 22 }} />
        <div className="grid" style={{ gridTemplateColumns: "280px 1fr" }}>
          <Skeleton h={320} />
          <Skeleton h={320} />
        </div>
      </div>
    );
  }

  const generating = job?.status === "queued" || job?.status === "processing";
  const slide = slides[active];

  return (
    <div className="page page-wide">
      <div className="crumbs">
        <button onClick={() => router.push("/teacher")}>Courses</button>
        <span className="sep">/</span>
        <button onClick={() => router.push(`/teacher/course/${id}`)}>{course.name}</button>
        <span className="sep">/</span>
        <span>{chapter?.title || `Chapter ${chapter?.order_index ?? ""}`}</span>
      </div>

      <div className="phead">
        <div>
          <div className="eyebrow">Chapter {chapter?.order_index}</div>
          <h1>{chapter?.title || "Untitled chapter"}</h1>
          <div className="row" style={{ gap: 10, marginTop: 12 }}>
            {chapter && (
              <Badge tone={SCRIPT_TONE[chapter.script_status]} pip={chapter.script_status !== "processing"}>
                {chapter.script_status}
              </Badge>
            )}
            <span className="dim" style={{ fontSize: 13 }}>
              {slides.length} slides · {materials.length} materials
            </span>
          </div>
        </div>
        <div className="row" style={{ gap: 10 }}>
          <button className="btn btn-ghost" onClick={() => setQuizOpen(true)}>
            <Icon name="award" size={16} /> {chapter?.has_quiz ? "Edit quiz" : "Add quiz"}
          </button>
          <button className="btn btn-ghost" onClick={generate} disabled={generating || slides.length === 0}>
            {generating ? <Spinner /> : <Icon name="sparkle" size={16} />}
            {generating ? "Generating…" : "Generate with AI"}
          </button>
          <button className="btn btn-primary" onClick={approve} disabled={chapter?.script_status === "approved"}>
            <Icon name="check" size={16} /> Approve
          </button>
        </div>
      </div>

      {generating && (
        <div className="card card-pad row" style={{ gap: 16, marginBottom: 20, alignItems: "center" }}>
          <Lumen size={48} state="thinking" />
          <div className="col" style={{ flex: 1, gap: 8 }}>
            <div className="row between">
              <span style={{ fontWeight: 600, fontSize: 14 }}>{job?.stage_label || "Working…"}</span>
              <span className="mono" style={{ fontSize: 12, color: "var(--ink-3)" }}>{job?.progress ?? 0}%</span>
            </div>
            <div className="bar"><i style={{ width: `${job?.progress ?? 0}%` }} /></div>
          </div>
        </div>
      )}

      <div
        className="grid"
        style={{ gridTemplateColumns: "280px 1fr", alignItems: "start", gap: 18 }}
      >
        {/* left column: slides list + materials stacked */}
        <div className="col" style={{ gap: 14 }}>
          <div className="card card-pad col" style={{ gap: 8 }}>
            <div className="row between" style={{ marginBottom: 4 }}>
              <span className="kicker">Slides</span>
              <button className="btn btn-icon btn-soft" style={{ width: 28, height: 28 }} onClick={addSlide} aria-label="Add slide">
                <Icon name="plus" size={15} />
              </button>
            </div>
            {slides.length === 0 ? (
              <p className="dim" style={{ fontSize: 13, padding: "8px 2px" }}>
                No slides yet. Add one to start.
              </p>
            ) : (
              slides.map((s, i) => (
                <button
                  key={s.id}
                  className="row"
                  onClick={() => setActive(i)}
                  style={{
                    gap: 10,
                    padding: "9px 10px",
                    borderRadius: "var(--r-sm)",
                    textAlign: "left",
                    width: "100%",
                    background: i === active ? "var(--accent-wash)" : "transparent",
                    border: "none",
                  }}
                >
                  <span
                    className="mono"
                    style={{
                      fontSize: 11,
                      color: i === active ? "var(--accent)" : "var(--ink-4)",
                      minWidth: 16,
                    }}
                  >
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <span
                    style={{
                      fontSize: 13,
                      fontWeight: i === active ? 600 : 500,
                      color: i === active ? "var(--accent)" : "var(--ink-2)",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {s.title || "Untitled"}
                  </span>
                  {s.script ? null : (
                    <span className="pip" style={{ background: "var(--warn)", marginLeft: "auto" }} />
                  )}
                </button>
              ))
            )}
          </div>

          <div className="card card-pad col" style={{ gap: 12 }}>
            <div className="row between">
              <span className="kicker">Materials</span>
              <button
                className="btn btn-icon btn-soft"
                style={{ width: 28, height: 28 }}
                onClick={() => fileRef.current?.click()}
                disabled={uploading}
                aria-label="Upload material"
              >
                {uploading ? <Spinner /> : <Icon name="upload" size={15} />}
              </button>
            </div>
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.doc,.docx,.ppt,.pptx"
              hidden
              onChange={onUpload}
            />
            <p className="dim" style={{ fontSize: 12, marginTop: -4 }}>
              PDF / DOC / PPT — text is extracted and indexed so Lumen can answer questions grounded in these files.
            </p>
            {materials.length === 0 ? (
              <p className="dim" style={{ fontSize: 13 }}>No materials uploaded.</p>
            ) : (
              <div className="col" style={{ gap: 8 }}>
                {materials.map((m) => (
                  <div key={m.id} className="row between" style={{ gap: 8 }}>
                    <div className="row" style={{ gap: 9, minWidth: 0 }}>
                      <Icon name="file" size={16} style={{ color: "var(--accent)", flex: "none" }} />
                      <div className="col" style={{ minWidth: 0 }}>
                        <span style={{ fontSize: 13, fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {m.file_name}
                        </span>
                        <span className="mono" style={{ fontSize: 10.5, color: "var(--ink-3)", textTransform: "uppercase" }}>
                          {m.file_type} · {(m.size_bytes / 1024).toFixed(0)} KB
                        </span>
                      </div>
                    </div>
                    <button
                      className="btn btn-icon btn-ghost"
                      style={{ width: 30, height: 30 }}
                      onClick={() => deleteMaterial(m)}
                      aria-label="Delete material"
                    >
                      <Icon name="x" size={15} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* right column: slide editor */}
        <div className="card card-pad col" style={{ gap: 16, minHeight: 360 }}>
          {!slide ? (
            <Empty title="No slide selected" hint="Add a slide to begin authoring." />
          ) : (
            <>
              {/* slide preview / edit frame */}
              <div style={{ position: "relative" }}>
                <div className="slide-frame" style={{ borderRadius: "var(--r-sm)" }}>
                  {slide.html ? (
                    editHtml ? (
                      <div
                        ref={slideFrameRef}
                        className="slide-html"
                        contentEditable
                        suppressContentEditableWarning
                        style={{ outline: "2px solid var(--accent)", cursor: "text" }}
                      />
                    ) : (
                      <div className="slide-html" dangerouslySetInnerHTML={{ __html: slide.html }} />
                    )
                  ) : (
                    <div className="slide-card">
                      <div className="kicker" style={{ color: "var(--ink-3)" }}>{slide.kicker || "Slide"}</div>
                      <h1 className="display slide-title">{slide.title || "Untitled slide"}</h1>
                      {slide.bullets.length > 0 && (
                        <ul className="slide-bullets">
                          {slide.bullets.map((b, i) => <li key={i}>{b}</li>)}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
                {slide.html && (
                  <div style={{ position: "absolute", top: 8, right: 8, display: "flex", gap: 6 }}>
                    {editHtml ? (
                      <>
                        <button className="btn btn-ghost btn-sm" onClick={() => setEditHtml(false)}>
                          Cancel
                        </button>
                        <button className="btn btn-primary btn-sm" onClick={saveHtml} disabled={savingHtml}>
                          {savingHtml ? "Saving…" : "Save slide"}
                        </button>
                      </>
                    ) : (
                      <button className="btn btn-soft btn-sm" onClick={() => setEditHtml(true)}>
                        <Icon name="edit" size={14} /> Edit slide
                      </button>
                    )}
                  </div>
                )}
              </div>

              <div className="row between">
                <div className="col" style={{ gap: 4, flex: 1, minWidth: 0 }}>
                  <span className="kicker">{slide.kicker || "Slide"}</span>
                  <input
                    className="input"
                    style={{ fontSize: 20, fontWeight: 600, padding: "4px 8px" }}
                    value={titleDraft}
                    disabled={savingTitle}
                    onChange={(e) => { titleDirty.current = true; setTitleDraft(e.target.value); }}
                    onBlur={saveTitle}
                    onKeyDown={(e) => { if (e.key === "Enter") { e.currentTarget.blur(); } }}
                    placeholder="Slide title"
                    aria-label="Slide title"
                  />
                </div>
                <button className="btn btn-icon btn-ghost" onClick={() => setDelSlide(slide)} aria-label="Delete slide">
                  <Icon name="trash" size={16} />
                </button>
              </div>

              {slide.bullets.length > 0 && (
                <ul style={{ margin: "0 0 0 18px", color: "var(--ink-2)", fontSize: 14, lineHeight: 1.8 }}>
                  {slide.bullets.map((b, i) => (
                    <li key={i}>{b}</li>
                  ))}
                </ul>
              )}

              <div className="field" style={{ marginBottom: 0 }}>
                <label>Narration script</label>
                <textarea
                  className="textarea serif"
                  style={{ minHeight: 200, fontSize: 15.5, lineHeight: 1.7 }}
                  value={scriptDraft}
                  onChange={(e) => { scriptDirty.current = true; setScriptDraft(e.target.value); if (scriptSaved) setScriptSaved(false); }}
                  placeholder="Write the conversational script Lumen will speak for this slide, or generate it with AI."
                />
                <span className="hint">
                  This is what the AI lecturer narrates aloud. Editing sends the chapter back to pending.
                </span>
              </div>

              {slide.takeaways.length > 0 && (
                <div className="col" style={{ gap: 6 }}>
                  <span className="kicker">Key takeaways</span>
                  <div className="row wrap" style={{ gap: 8 }}>
                    {slide.takeaways.map((t, i) => (
                      <span key={i} className="chip">{t}</span>
                    ))}
                  </div>
                </div>
              )}

              <div className="row" style={{ gap: 10, alignItems: "center" }}>
                <button
                  className="btn btn-primary btn-sm"
                  onClick={saveScript}
                  disabled={savingScript || scriptDraft === slide.script}
                >
                  {savingScript ? "Saving…" : "Save script"}
                </button>
                {savingScript ? (
                  <span className="dim" style={{ fontSize: 12 }}>Saving…</span>
                ) : scriptDraft !== slide.script ? (
                  <span className="dim" style={{ fontSize: 12 }}>Unsaved changes · autosaves</span>
                ) : scriptSaved ? (
                  <span className="row" style={{ gap: 5, fontSize: 12, color: "var(--good)" }}>
                    <Icon name="check" size={13} /> Saved
                  </span>
                ) : null}
              </div>
            </>
          )}
        </div>
      </div>

      <ConfirmModal
        open={!!delSlide}
        onClose={() => setDelSlide(null)}
        onConfirm={removeSlide}
        title="Delete slide?"
        body={`"${delSlide?.title || "Untitled"}" will be permanently removed from this chapter.`}
        confirmLabel="Delete"
        danger
      />

      <QuizBuilder
        chapterId={Number(cid)}
        open={quizOpen}
        onClose={() => setQuizOpen(false)}
        onSaved={loadCourse}
      />
    </div>
  );
}
