"use client";

import { useState } from "react";
import { Lumen, type LumenState } from "@/components/Lumen";
import { Icon } from "@/components/Icon";
import { Badge, Bar, Ring, Stat, Skeleton, Spinner, Empty } from "@/components/UI";
import { Modal } from "@/components/Modal";
import { useToast } from "@/components/Toast";

const COLORS: Array<{ group: string; swatches: Array<[string, string]> }> = [
  {
    group: "Paper & Surface",
    swatches: [
      ["--paper", "#faf7f1"],
      ["--paper-2", "#f3eee4"],
      ["--paper-3", "#e9e2d4"],
      ["--surface", "#ffffff"],
    ],
  },
  {
    group: "Ink",
    swatches: [
      ["--ink", "#1c1916"],
      ["--ink-2", "#57514a"],
      ["--ink-3", "#8a8278"],
      ["--ink-4", "#b8ae9f"],
    ],
  },
  {
    group: "Accent — Burnt Sienna",
    swatches: [
      ["--accent", "#c0532a"],
      ["--accent-2", "#d9712f"],
      ["--accent-3", "#eca46a"],
      ["--accent-wash", "#f7ece0"],
    ],
  },
  {
    group: "Functional & Status",
    swatches: [
      ["--blue", "#2f5d8a"],
      ["--good", "#2f7d52"],
      ["--warn", "#b4843a"],
      ["--bad", "#b4453a"],
    ],
  },
  {
    group: "Lecture Stage (warm charcoal)",
    swatches: [
      ["--stage", "#211c16"],
      ["--stage-2", "#2a241c"],
      ["--stage-3", "#342d22"],
    ],
  },
];

function Section({
  kicker,
  title,
  children,
}: {
  kicker: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section style={{ marginBottom: 56 }}>
      <div className="kicker" style={{ marginBottom: 8 }}>
        {kicker}
      </div>
      <h2
        className="display"
        style={{
          fontSize: 26,
          fontWeight: 500,
          letterSpacing: "-0.01em",
          marginBottom: 4,
        }}
      >
        {title}
      </h2>
      <hr className="rule" style={{ margin: "16px 0 24px" }} />
      {children}
    </section>
  );
}

export default function StyleGuide() {
  const [lumenState, setLumenState] = useState<LumenState>("idle");
  const [modalOpen, setModalOpen] = useState(false);
  const toast = useToast();

  return (
    <div className="main">
      <div className="page">
        {/* hero */}
        <header style={{ marginBottom: 56 }} className="fin">
          <div className="row" style={{ gap: 22, alignItems: "center" }}>
            <Lumen size={88} state="speaking" />
            <div>
              <div className="kicker" style={{ marginBottom: 10 }}>
                Design System · v1
              </div>
              <h1
                className="display"
                style={{
                  fontSize: 46,
                  fontWeight: 500,
                  letterSpacing: "-0.02em",
                  lineHeight: 1.02,
                }}
              >
                Paper &amp; Ink
              </h1>
              <p
                className="serif"
                style={{ fontSize: 17, color: "var(--ink-2)", marginTop: 10, maxWidth: "56ch" }}
              >
                A warm editorial language for the Lumen AI Lecturer — ivory
                paper, warm ink, one decisive burnt-sienna accent, and a
                luminous water-drop guide.
              </p>
            </div>
          </div>
        </header>

        {/* color */}
        <Section kicker="01 · Foundations" title="Color">
          <div className="grid g2">
            {COLORS.map((g) => (
              <div key={g.group} className="card card-pad">
                <div className="mono" style={{ fontSize: 12, color: "var(--ink-3)", marginBottom: 14, letterSpacing: "0.04em" }}>
                  {g.group}
                </div>
                <div className="row wrap" style={{ gap: 14 }}>
                  {g.swatches.map(([token, hex]) => (
                    <div key={token} className="col" style={{ gap: 6, alignItems: "center" }}>
                      <div
                        style={{
                          width: 54,
                          height: 54,
                          borderRadius: 12,
                          background: `var(${token})`,
                          border: "1px solid var(--line)",
                        }}
                      />
                      <span className="mono" style={{ fontSize: 9.5, color: "var(--ink-3)" }}>
                        {hex}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Section>

        {/* type */}
        <Section kicker="02 · Foundations" title="Typography">
          <div className="card card-pad col" style={{ gap: 20 }}>
            <div>
              <span className="kicker">Fraunces · Display</span>
              <div className="display" style={{ fontSize: 44, fontWeight: 500, letterSpacing: "-0.02em", lineHeight: 1.05 }}>
                The future of learning is conversational.
              </div>
            </div>
            <hr className="rule" />
            <div>
              <span className="kicker">Newsreader · Serif reading</span>
              <p className="serif" style={{ fontSize: 18, lineHeight: 1.6, maxWidth: "62ch", color: "var(--ink)" }}>
                Lumen narrates each slide in a calm, conversational voice,
                grounding every answer in your own course materials — never
                straying beyond the chapter at hand.
              </p>
            </div>
            <hr className="rule" />
            <div>
              <span className="kicker">Inter · UI sans</span>
              <p style={{ fontSize: 15 }}>
                Navigation, buttons, forms, and tables use Inter for clean,
                legible chrome at small sizes.
              </p>
            </div>
            <hr className="rule" />
            <div>
              <span className="kicker">Spline Sans Mono · Labels &amp; numbers</span>
              <div className="row" style={{ gap: 28, marginTop: 6 }}>
                <span className="tnum" style={{ fontSize: 30, fontWeight: 600 }}>
                  98.4%
                </span>
                <span className="mono" style={{ fontSize: 12, letterSpacing: "0.16em", textTransform: "uppercase", color: "var(--ink-3)" }}>
                  Ch.1 · Slide 3
                </span>
              </div>
            </div>
          </div>
        </Section>

        {/* lumen */}
        <Section kicker="03 · Identity" title="Lumen — the avatar">
          <div className="card card-pad">
            <div className="row" style={{ gap: 48, alignItems: "center", justifyContent: "center", padding: "20px 0" }}>
              {(["idle", "speaking", "thinking"] as LumenState[]).map((s) => (
                <button
                  key={s}
                  className="col"
                  style={{
                    alignItems: "center",
                    gap: 14,
                    background: "none",
                    border: "none",
                    padding: 8,
                    borderRadius: 16,
                    outline: lumenState === s ? "2px solid var(--accent-line)" : "none",
                  }}
                  onClick={() => setLumenState(s)}
                >
                  <Lumen size={104} state={s} />
                  <span className="mono" style={{ fontSize: 11, letterSpacing: "0.14em", textTransform: "uppercase", color: lumenState === s ? "var(--accent)" : "var(--ink-3)" }}>
                    {s}
                  </span>
                </button>
              ))}
            </div>
            <hr className="rule" style={{ margin: "8px 0 18px" }} />
            <div className="row" style={{ gap: 18, alignItems: "center", justifyContent: "center" }}>
              <Lumen size={30} state="idle" />
              <Lumen size={48} state="idle" />
              <Lumen size={72} state="idle" />
              <span className="dim" style={{ fontSize: 13 }}>
                scales from a 30px brand mark (faceless) to a 72px dock guide
              </span>
            </div>
          </div>
        </Section>

        {/* buttons + badges */}
        <Section kicker="04 · Components" title="Buttons & badges">
          <div className="card card-pad col" style={{ gap: 22 }}>
            <div className="row wrap" style={{ gap: 12 }}>
              <button className="btn btn-primary" onClick={() => toast("Primary action", "good")}>
                <Icon name="sparkle" size={16} /> Primary
              </button>
              <button className="btn btn-dark">Dark</button>
              <button className="btn btn-ghost">Ghost</button>
              <button className="btn btn-soft">
                <Icon name="play" size={15} /> Soft
              </button>
              <button className="btn btn-primary btn-sm">Small</button>
              <button className="btn btn-primary" disabled>
                Disabled
              </button>
              <button className="btn btn-icon btn-ghost" aria-label="more">
                <Icon name="settings" size={18} />
              </button>
            </div>
            <div className="row wrap" style={{ gap: 10 }}>
              <Badge tone="draft">Draft</Badge>
              <Badge tone="pub" pip>
                Published
              </Badge>
              <Badge tone="pending" pip>
                Pending
              </Badge>
              <Badge tone="approved" pip>
                Approved
              </Badge>
              <Badge tone="accent">12 slides</Badge>
              <Badge tone="info">RAG</Badge>
              <Badge tone="bad" pip>
                Failed
              </Badge>
            </div>
          </div>
        </Section>

        {/* progress + stats */}
        <Section kicker="05 · Components" title="Progress & metrics">
          <div className="grid g3">
            <div className="card kpi">
              <div className="ico">
                <Icon name="layers" size={18} />
              </div>
              <Stat value="6" label="Chapters" />
            </div>
            <div className="card kpi">
              <div className="ico">
                <Icon name="flame" size={18} />
              </div>
              <Stat value="14" label="Day streak" />
            </div>
            <div className="card card-pad row" style={{ gap: 18, justifyContent: "center" }}>
              <Ring value={72} size={76} />
              <div className="col" style={{ gap: 6 }}>
                <span className="mono" style={{ fontSize: 11, color: "var(--ink-3)", letterSpacing: "0.1em" }}>
                  COMPLETION
                </span>
                <Bar value={72} />
                <Bar value={92} good />
              </div>
            </div>
          </div>
        </Section>

        {/* inputs */}
        <Section kicker="06 · Components" title="Inputs">
          <div className="card card-pad grid g2">
            <div>
              <div className="field">
                <label>Email</label>
                <input className="input" placeholder="you@hust.edu.vn" />
              </div>
              <div className="field">
                <label>Lecture notes</label>
                <textarea className="textarea" placeholder="Paste your notes…" />
                <span className="hint">Markdown supported</span>
              </div>
            </div>
            <div>
              <div className="field">
                <label>Join code</label>
                <input className="input code-input" defaultValue="SE204X" />
              </div>
              <div className="row" style={{ gap: 10 }}>
                <button className="btn btn-ghost" onClick={() => setModalOpen(true)}>
                  Open modal
                </button>
                <button className="btn btn-ghost" onClick={() => toast("Saved", "good")}>
                  Trigger toast
                </button>
              </div>
            </div>
          </div>
        </Section>

        {/* states */}
        <Section kicker="07 · Components" title="Loading & empty states">
          <div className="grid g2">
            <div className="card card-pad col" style={{ gap: 12 }}>
              <Skeleton w="60%" h={20} />
              <Skeleton />
              <Skeleton w="85%" />
              <div className="row" style={{ gap: 10, marginTop: 4 }}>
                <Spinner />
                <span className="dim">Generating script…</span>
              </div>
            </div>
            <div className="card">
              <Empty
                title="No courses yet"
                hint="Create your first course to start authoring AI-narrated lectures."
                action={<button className="btn btn-primary btn-sm">New course</button>}
              />
            </div>
          </div>
        </Section>

        {/* stage preview */}
        <Section kicker="08 · Surfaces" title="Lecture stage">
          <div
            style={{
              background: "var(--stage)",
              borderRadius: "var(--r-xl)",
              padding: "44px 40px",
              color: "#f3ece1",
              boxShadow: "var(--sh-3)",
            }}
          >
            <div className="row between" style={{ alignItems: "flex-start" }}>
              <div style={{ maxWidth: "60ch" }}>
                <span className="mono" style={{ fontSize: 11, letterSpacing: "0.18em", textTransform: "uppercase", color: "var(--accent-3)" }}>
                  Chapter 1 · Foundations
                </span>
                <h3 className="display" style={{ fontSize: 32, fontWeight: 500, margin: "10px 0 14px", color: "#fff" }}>
                  What is software engineering?
                </h3>
                <p className="serif" style={{ fontSize: 17, lineHeight: 1.6, color: "#d8cfc1" }}>
                  Software engineering applies systematic, disciplined
                  approaches to the design, development, and maintenance of
                  software — balancing requirements, constraints, and quality.
                </p>
              </div>
              <Lumen size={92} state="speaking" />
            </div>
          </div>
        </Section>
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Publish course?"
        footer={
          <>
            <button className="btn btn-ghost" onClick={() => setModalOpen(false)}>
              Cancel
            </button>
            <button
              className="btn btn-primary"
              onClick={() => {
                setModalOpen(false);
                toast("Course published", "good");
              }}
            >
              Publish
            </button>
          </>
        }
      >
        <p>
          Once published, students can enroll with the join code and begin the
          AI-narrated lectures. You can keep editing afterward.
        </p>
      </Modal>
    </div>
  );
}
