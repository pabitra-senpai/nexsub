import type { Job, Segment } from "./types";

export function timestamp(seconds: number, separator: "," | "." = ","): string {
  const safe = Math.max(0, seconds);
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const secs = Math.floor(safe % 60);
  const millis = Math.round((safe - Math.floor(safe)) * 1000) % 1000;
  return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(
    secs,
  ).padStart(2, "0")}${separator}${String(millis).padStart(3, "0")}`;
}

export function clock(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return "—";
  const total = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(total / 60);
  return `${String(minutes).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

export function toSrt(segments: Segment[]): string {
  return `${segments
    .map(
      (cue, index) =>
        `${index + 1}\n${timestamp(cue.start)} --> ${timestamp(cue.end)}\n${cue.text}`,
    )
    .join("\n\n")}\n`;
}

export function toVtt(segments: Segment[]): string {
  return `WEBVTT\n\n${segments
    .map(
      (cue, index) =>
        `${index + 1}\n${timestamp(cue.start, ".")} --> ${timestamp(cue.end, ".")}\n${cue.text}`,
    )
    .join("\n\n")}\n`;
}

export function toTxt(segments: Segment[]): string {
  return `${segments.map((cue) => cue.text).join("\n")}\n`;
}

export function toJson(segments: Segment[], job?: Partial<Job>): string {
  return `${JSON.stringify(
    {
      segments: segments.map((cue, index) => ({
        id: index + 1,
        start: cue.start,
        end: cue.end,
        text: cue.text,
      })),
      language: job?.language ?? null,
      duration: job?.duration ?? null,
    },
    null,
    2,
  )}\n`;
}

export function downloadText(filename: string, text: string, mime = "text/plain"): void {
  const blob = new Blob([text], { type: `${mime};charset=utf-8` });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
