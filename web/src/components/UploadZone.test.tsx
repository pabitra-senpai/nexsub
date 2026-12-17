import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n";
import { UploadZone } from "./UploadZone";

function renderZone(onFiles: (files: File[]) => void) {
  return render(
    <I18nProvider>
      <UploadZone onFiles={onFiles} />
    </I18nProvider>,
  );
}

describe("UploadZone", () => {
  it("is keyboard accessible", () => {
    const click = vi.spyOn(HTMLInputElement.prototype, "click").mockImplementation(() => undefined);
    renderZone(() => undefined);
    const zone = screen.getByRole("button", { name: /drop your media here/i });
    fireEvent.keyDown(zone, { key: "Enter" });
    expect(click).toHaveBeenCalled();
    click.mockRestore();
  });

  it("passes dropped files to the handler", () => {
    const onFiles = vi.fn();
    renderZone(onFiles);
    const zone = screen.getByRole("button", { name: /drop your media here/i });
    const file = new File(["data"], "talk.mp4", { type: "video/mp4" });
    fireEvent.drop(zone, { dataTransfer: { files: [file] } });
    expect(onFiles).toHaveBeenCalledWith([file]);
  });
});
