import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n";
import type { JobOptions } from "../lib/types";
import { SettingsPanel } from "./SettingsPanel";

const options: JobOptions = {
  model: "small",
  language: "auto",
  task: "transcribe",
  translate_to: "",
  vad_filter: true,
  initial_prompt: "",
  formats: ["srt"],
  burn: false,
  font_size: "",
  output_dir: "",
};

function renderPanel( onChange = vi.fn()) {
  render(
    <I18nProvider>
      <SettingsPanel
        options={options}
        onChange={onChange}
        models={["tiny", "small"]}
        formats={["srt", "vtt"]}
      />
    </I18nProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: /advanced settings/i }));
  return onChange;
}

describe("SettingsPanel", () => {
  it("exposes burn, font size and output folder controls", () => {
    const onChange = renderPanel();
    expect(screen.getByLabelText("Burn subtitles into the video")).toBeInTheDocument();
    expect(screen.getByLabelText("Output folder (optional)")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Burn subtitles into the video"));
    expect(onChange).toHaveBeenCalledWith({ ...options, burn: true });
  });

  it("shows the font size field only when burn is on", () => {
    renderPanel();
    expect(screen.queryByLabelText("Burn-in font size")).not.toBeInTheDocument();
  });
});
