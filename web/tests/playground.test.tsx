import { render, screen } from "@testing-library/react";
import { APICallError } from "ai";
import { describe, expect, it } from "vitest";

import { GateRun } from "@/components/gate-run";
import { DEFAULT_QUESTION, describeError, initialQuestion } from "@/lib/api";
import { formatDelta, recordedGate } from "@/lib/recorded";

const apiError = (statusCode: number) =>
  new APICallError({ message: "x", url: "u", requestBodyValues: undefined, statusCode });

describe("initialQuestion", () => {
  it("uses #q= when it is a usable question and the default otherwise", () => {
    expect(initialQuestion("  How do I stream?  ")).toBe("How do I stream?");
    expect(initialQuestion(undefined)).toBe(DEFAULT_QUESTION);
    expect(initialQuestion(["a", "b"])).toBe(DEFAULT_QUESTION);
    expect(initialQuestion("   ")).toBe(DEFAULT_QUESTION);
    expect(initialQuestion("x".repeat(501))).toBe(DEFAULT_QUESTION);
  });
});

describe("describeError", () => {
  it("says what to do for each failure", () => {
    expect(describeError(apiError(429))).toMatch(/Wait a minute/);
    expect(describeError(apiError(413))).toMatch(/shorter/);
    expect(describeError(apiError(504))).toMatch(/too long/);
    expect(describeError(apiError(503))).toMatch(/budget/);
    expect(describeError(apiError(500))).toMatch(/HTTP 500/);
    expect(describeError(new TypeError("Failed to fetch"))).toMatch(/Could not reach/);
    expect(describeError(new Error("odd"))).toBe("odd");
  });
});

describe("recorded gate", () => {
  it("holds a failing run followed by a passing one", () => {
    expect(recordedGate.runs.map((r) => r.passed)).toEqual([false, true]);
    expect(recordedGate.runs[0]?.metrics.some((m) => m.failed)).toBe(true);
  });

  it("formats deltas with a sign", () => {
    expect(formatDelta(-0.06)).toBe("−0.060");
    expect(formatDelta(0)).toBe("±0.000");
    expect(formatDelta(null)).toBe("new");
  });

  it("renders the failed run with its lost questions and a link to ask them live", () => {
    const run = recordedGate.runs[0]!;
    render(<GateRun run={run} step={1} />);
    expect(screen.getByRole("heading", { name: /gate failed/ })).toBeTruthy();
    expect(screen.getByText(/beyond the threshold/)).toBeTruthy();
    const links = screen.getAllByRole("link", { name: "Ask it live" });
    expect(links).toHaveLength(run.changed_cases.length);
    expect(links[0]?.getAttribute("href")).toMatch(/^\/#q=/);
  });
});
