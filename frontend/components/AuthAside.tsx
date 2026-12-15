"use client";

import { Lumen } from "@/components/Lumen";

export function AuthAside() {
  return (
    <aside className="auth-aside">
      <div className="auth-brand">
        <Lumen size={34} state="idle" />
        <b>Lumen</b>
      </div>
      <div className="auth-quote">
        <Lumen size={96} state="speaking" />
        <div className="display" style={{ marginTop: 26 }}>
          The classroom that teaches itself.
        </div>
        <p>
          Author a course once. Lumen narrates every slide, answers questions
          grounded in your materials, and tracks each student&rsquo;s progress.
        </p>
      </div>
      <div className="auth-foot">HUST · Software Engineering</div>
    </aside>
  );
}
