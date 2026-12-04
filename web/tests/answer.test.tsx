import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AnswerText } from "@/components/answer";

describe("AnswerText", () => {
  it("renders citations as buttons that open their passage", () => {
    const passage = {
      n: 1,
      chunk_id: "httpx/http2.md#1",
      doc_id: "httpx/http2.md",
      heading: "HTTP/2",
      text: "t",
    };
    const onCite = vi.fn();
    render(<AnswerText text="Pass http2=True [1] and [9]." passages={[passage]} onCite={onCite} />);
    fireEvent.click(screen.getByRole("button", { name: /Open source 1/ }));
    expect(onCite).toHaveBeenCalledWith(passage);
    expect(screen.getByText("[9]")).toBeTruthy();
  });

  it("renders backtick spans as inline code", () => {
    const { container } = render(
      <AnswerText text="Use `httpx.AsyncClient(http2=True)` [1]" passages={[]} onCite={vi.fn()} />,
    );
    expect(container.querySelector("code")?.textContent).toBe("httpx.AsyncClient(http2=True)");
    expect(container.textContent).not.toContain("`");
  });
});
