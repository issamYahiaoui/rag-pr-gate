import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchPassage, parsePassages, sourceUrl, splitCitations } from "@/lib/api";

describe("splitCitations", () => {
  it("separates text and markers", () => {
    expect(splitCitations("Use a client [1] or not [12].")).toEqual([
      { kind: "text", text: "Use a client " },
      { kind: "cite", n: 1 },
      { kind: "text", text: " or not " },
      { kind: "cite", n: 12 },
      { kind: "text", text: "." },
    ]);
  });

  it("separates backtick spans as code, leaving brackets inside them alone", () => {
    expect(splitCitations("Pass `http2=True` and `a[1]` [2]")).toEqual([
      { kind: "text", text: "Pass " },
      { kind: "code", text: "http2=True" },
      { kind: "text", text: " and " },
      { kind: "code", text: "a[1]" },
      { kind: "text", text: " " },
      { kind: "cite", n: 2 },
    ]);
  });

  it("keeps an unmatched backtick as text", () => {
    expect(splitCitations("a ` b")).toEqual([{ kind: "text", text: "a ` b" }]);
  });
});

describe("parsePassages", () => {
  it("accepts the tool output and rejects anything else", () => {
    const ok = [{ n: 1, chunk_id: "a#0", doc_id: "a", heading: "", text: "t" }];
    expect(parsePassages(ok)).toEqual(ok);
    expect(parsePassages([{ n: "1" }])).toEqual([]);
    expect(parsePassages(null)).toEqual([]);
  });
});

describe("fetchPassage", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("encodes the chunk id and validates the response", async () => {
    const body = {
      chunk_id: "httpx/a.md#3",
      doc_id: "httpx/a.md",
      heading: "H",
      text: "T",
      start: 0,
      end: 1,
    };
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body)));
    vi.stubGlobal("fetch", fetchMock);
    await expect(fetchPassage("httpx/a.md#3")).resolves.toEqual(body);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("http://localhost:8000/api/passages/httpx/a.md%233");
  });

  it("throws on a bad response", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 404 })));
    await expect(fetchPassage("x")).rejects.toThrow("HTTP 404");
  });
});

describe("sourceUrl", () => {
  it("maps corpus documents upstream", () => {
    expect(sourceUrl("httpx/advanced/ssl.md")).toContain("/docs/advanced/ssl.md");
    expect(sourceUrl("https://example.com/x")).toBe("https://example.com/x");
    expect(sourceUrl("local.pdf")).toBeNull();
  });
});
