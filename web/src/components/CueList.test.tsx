import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n";
import type { Segment } from "../lib/types";
import { CueList } from "./CueList";

const cues: Segment[] = [
  { id: 1, start: 0, end: 2, text: "first line" },
  { id: 2, start: 2.5, end: 4, text: "second line" },
];

describe("CueList", () => {
  it("marks the active cue and seeks on click", () => {
    const onSeek = vi.fn();
    render(
      <I18nProvider>
        <CueList segments={cues} activeId={1} onSeek={onSeek} onChange={() => undefined} />
      </I18nProvider>,
    );
    expect(screen.getByLabelText("Cue 1 Text").closest("li")).toHaveAttribute("aria-current", "true");
    fireEvent.click(screen.getByRole("button", { name: /cue 2: 00:00:02.500 — seek/i }));
    expect(onSeek).toHaveBeenCalledWith(cues[1]);
  });

  it("edits cue text inline", () => {
    const onChange = vi.fn();
    render(
      <I18nProvider>
        <CueList segments={cues} activeId={null} onSeek={() => undefined} onChange={onChange} />
      </I18nProvider>,
    );
    fireEvent.change(screen.getByLabelText("Cue 1 Text"), { target: { value: "edited" } });
    expect(onChange).toHaveBeenCalledWith(0, { ...cues[0], text: "edited" });
  });
});
