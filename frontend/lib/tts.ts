// Lecture narration TTS. Two providers, chosen at runtime via configureTTS:
//   "groq"    -> server-side Orpheus audio (per-course persona) over /learn/tts
//   "browser" -> Web Speech API (SpeechSynthesis), also the fallback if Groq fails
// Word-boundary callbacks drive the caption + avatar animation in both modes.

import { api, getToken } from "@/lib/api";

export interface SpeakOptions {
  lang?: string; // e.g. "en-US" (browser fallback only)
  rate?: number; // 0.5 - 2.0 (browser fallback only)
  voice?: string; // Orpheus persona id (groq provider)
  onBoundary?: (charIndex: number) => void;
  onEnd?: () => void;
  onStart?: () => void;
}

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

// "browser" = Web Speech API; "groq" = server-side Orpheus audio via /learn/tts.
let provider: "browser" | "groq" = "browser";
let audio: HTMLAudioElement | null = null;
let epoch = 0; // invalidates in-flight Groq fetches on cancel/new speak
let ttsRate = 1.0;

export function configureTTS(p: "browser" | "groq"): void {
  provider = p;
}

export function setRate(r: number): void {
  ttsRate = r;
  if (audio) audio.playbackRate = r;
}

export function ttsSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

/** Pick the closest available voice for a BCP-47 language tag. */
function pickVoice(lang: string): SpeechSynthesisVoice | undefined {
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return undefined;
  const exact = voices.find((v) => v.lang === lang);
  if (exact) return exact;
  const base = lang.split("-")[0];
  return voices.find((v) => v.lang.startsWith(base)) ?? voices[0];
}

let current: SpeechSynthesisUtterance | null = null;

export function speak(text: string, opts: SpeakOptions = {}): void {
  cancel();
  if (provider === "groq" && text.trim()) {
    speakGroq(text, opts);
    return;
  }
  speakBrowser(text, opts);
}

function speakGroq(text: string, opts: SpeakOptions): void {
  const mine = ++epoch;
  opts.onStart?.();
  const token = getToken();
  fetch(`${api.base}/learn/tts`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify({ text: text.slice(0, 1500), voice: opts.voice ?? null }),
  })
    .then(async (r) => {
      if (!r.ok) throw new Error("tts");
      const { audio_b64, timings } = await r.json() as {
        audio_b64: string;
        timings: Array<{ word: string; start: number; end: number }>;
      };
      const bytes = Uint8Array.from(atob(audio_b64), (c) => c.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes], { type: "audio/wav" }));
      if (mine !== epoch) return URL.revokeObjectURL(url);
      const a = new Audio(url);
      a.playbackRate = ttsRate;
      audio = a;
      if (timings.length && opts.onBoundary) {
        a.ontimeupdate = () => {
          const t = a.currentTime;
          let wi = 0;
          for (let i = 0; i < timings.length; i++) {
            if (timings[i].start <= t) wi = i;
            else break;
          }
          let charOff = 0;
          for (let i = 0; i <= wi; i++) charOff += timings[i].word.length + 1;
          opts.onBoundary!(charOff);
        };
      }
      a.onended = () => {
        URL.revokeObjectURL(url);
        if (audio === a) audio = null;
        opts.onEnd?.();
      };
      a.play().catch(() => {}); // AbortError on rapid slide advance is expected
    })
    .catch(() => {
      if (mine === epoch) speakBrowser(text, opts);
    });
}

function speakBrowser(text: string, opts: SpeakOptions = {}): void {
  if (!ttsSupported() || !text.trim()) {
    // no speech engine: fire onEnd after an estimated reading delay so the
    // lecture still advances gracefully (slides-only fallback)
    const ms = Math.min(12000, Math.max(2500, text.length * 45));
    opts.onStart?.();
    window.setTimeout(() => opts.onEnd?.(), ms);
    return;
  }
  cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = opts.lang ?? "en-US";
  u.rate = opts.rate ?? ttsRate;
  const voice = pickVoice(u.lang);
  if (voice) u.voice = voice;

  if (opts.onBoundary) {
    u.onboundary = (e) => opts.onBoundary?.(e.charIndex);
  }
  u.onstart = () => opts.onStart?.();
  u.onend = () => {
    if (current === u) current = null;
    opts.onEnd?.();
  };
  current = u;
  window.speechSynthesis.speak(u);
}

export function pause(): void {
  if (audio) {
    audio.pause();
    return;
  }
  if (ttsSupported() && window.speechSynthesis.speaking) {
    window.speechSynthesis.pause();
  }
}

export function resume(): void {
  if (audio) {
    void audio.play();
    return;
  }
  if (ttsSupported() && window.speechSynthesis.paused) {
    window.speechSynthesis.resume();
  }
}

export function cancel(): void {
  epoch++;
  if (audio) {
    audio.pause();
    audio = null;
  }
  if (ttsSupported()) {
    window.speechSynthesis.cancel();
  }
  current = null;
}

/** Voices load asynchronously in some browsers; warm them up early. */
export function warmVoices(): void {
  if (ttsSupported()) {
    window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = () => {
      window.speechSynthesis.getVoices();
    };
  }
}

// Pre-rendered persona samples live in /public/voices/<persona>.wav so the
// teacher can audition every voice without round-tripping to the TTS API.
let preview: HTMLAudioElement | null = null;

/** Stop any in-flight persona preview. */
export function stopPreview(): void {
  if (preview) {
    preview.pause();
    preview = null;
  }
}

/** Play the pre-downloaded sample for an Orpheus persona. */
export function previewVoice(persona: string, onEnd?: () => void): void {
  stopPreview();
  const a = new Audio(`/voices/${persona}.wav`);
  preview = a;
  a.onended = () => {
    if (preview === a) preview = null;
    onEnd?.();
  };
  void a.play().catch(() => {
    // sample missing/unplayable: fall back to a spoken line so preview still works
    if (preview === a) preview = null;
    speakBrowser("Hello — this is how your AI lecturer will sound.", { onEnd });
  });
}
