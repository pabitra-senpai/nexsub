import { describe, expect, it } from "vitest";
import { timestamp, toJson, toSrt, toTxt, toVtt } from "./format";

const segments = [
  { id: 1, start: 0.5, end: 1.25, text: "hello" },
  { id: 2, start: 2, end: 3, text: "world" },
];

describe("export formatting", () => {
  it("rounds timestamps half-up without floating point drift", () => {
    expect(timestamp(0.0005)).toBe("00:00:00,001");
    expect(timestamp(65.5, ".")).toBe("00:01:05.500");
  });

  it("renders SRT, VTT, TXT and JSON from edited cues", () => {
    expect(toSrt(segments)).toContain("1\n00:00:00,500 --> 00:00:01,250\nhello");
    expect(toVtt(segments)).toContain("00:00:02.000 --> 00:00:03.000");
    expect(toTxt(segments)).toBe("hello\nworld\n");
    expect(JSON.parse(toJson(segments, { language: "bn" }))).toMatchObject({
      language: "bn",
      segments: [{ text: "hello" }, { text: "world" }],
    });
  });
});
