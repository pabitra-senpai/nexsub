import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { I18nProvider } from "../i18n";
import type { Job } from "../lib/types";
import { reduceEvent } from "../hooks/useJob";
import { TranscriptStream } from "./TranscriptStream";

const base: Job = {
  id: "job-1",
  status: "processing",
  progress: 0.2,
  message: "Halfway",
  created_at: 1,
  started_at: 1,
  finished_at: null,
  elapsed: 2,
  eta: 8,
  segments: [],
  files: {},
  file_sizes: {},
  language: null,
  duration: null,
  error: null,
  options: {},
};

describe("reduceEvent", () => {
  it("appends streamed cues and applies progress", () => {
    let job = reduceEvent(base, { type: "progress", progress: 0.5, message: "Transcribing" });
    job = reduceEvent(job, {
      type: "segment",
      segment: { id: 1, start: 0, end: 1, text: "hello" },
    });
    expect(job.progress).toBe(0.5);
    expect(job.segments.map((cue) => cue.text)).toEqual(["hello"]);
  });

  it("replaces cues with the final transcript on done", () => {
    const done = reduceEvent(base, {
      type: "done",
      segments: [{ id: 1, start: 0, end: 1, text: "final" }],
      files: { srt: "talk.srt" },
    });
    expect(done.status).toBe("done");
    expect(done.files.srt).toBe("talk.srt");
    expect(done.segments[0].text).toBe("final");
  });
});

describe("TranscriptStream", () => {
  it("renders cues in a live log", () => {
    render(
      <I18nProvider>
        <TranscriptStream
          segments={[{ id: 1, start: 1.5, end: 2, text: "hello world" }]}
        />
      </I18nProvider>,
    );
    expect(screen.getByRole("log")).toBeInTheDocument();
    expect(screen.getByText("hello world")).toBeInTheDocument();
    expect(screen.getByText("00:00:01.500")).toBeInTheDocument();
  });
});
