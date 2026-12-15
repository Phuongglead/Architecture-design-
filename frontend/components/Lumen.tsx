// Lumen — the AI lecturer avatar: a luminous warm water-drop.
// States: idle (gentle breathing), speaking (faster ripples), thinking (pulse).
// Faceless below ~34px (used as the brand mark).

export type LumenState = "idle" | "speaking" | "thinking";

export function Lumen({
  size = 96,
  state = "idle",
  className = "",
}: {
  size?: number;
  state?: LumenState;
  className?: string;
}) {
  const noface = size < 34;
  return (
    <div
      className={`lumen ${state} ${noface ? "noface" : ""} ${className}`}
      style={{ ["--lumen-size" as string]: `${size}px` }}
      aria-hidden
    >
      <span className="ripple" />
      <span className="ripple r2" />
      <span className="drop" />
      <span className="face">
        <span className="eyes">
          <i className="eye" />
          <i className="eye" />
        </span>
        <span className="mouth" />
      </span>
    </div>
  );
}
