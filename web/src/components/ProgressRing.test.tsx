import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProgressRing } from "../components/ProgressRing";

describe("ProgressRing", () => {
  it("exposes the percentage to assistive technology", () => {
    render(<ProgressRing value={0.42} />);
    const ring = screen.getByRole("progressbar");
    expect(ring).toHaveAttribute("aria-valuemin", "0");
    expect(ring).toHaveAttribute("aria-valuemax", "100");
    expect(ring).toHaveAttribute("aria-valuenow", "42");
    expect(screen.getByText("42%")).toBeInTheDocument();
  });

  it("clamps out-of-range values", () => {
    render(<ProgressRing value={2} />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
  });
});
