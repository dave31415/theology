import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, reconnect, refreshTurn, sendMessage, type AgentEvent } from "../api";

const enc = new TextEncoder();
const line = (e: object) => JSON.stringify(e) + "\n";
const text = (t: string) => line({ type: "text", text: t });
const done = line({ type: "done", answer: "All of it.", read: [], cost_usd: null, error: null });

/** A response streaming `chunks`, then ending, or failing if `fail` (the network dropped). */
function stream(chunks: string[], fail = false): Response {
  const queue = [...chunks];
  const body = new ReadableStream<Uint8Array>({
    pull(c) {
      // One chunk per read, so they are all delivered before the failure (error() drops queued ones)
      const ch = queue.shift();
      if (ch !== undefined) c.enqueue(enc.encode(ch));
      else if (fail) c.error(new TypeError("Load failed"));
      else c.close();
    },
  });
  return new Response(body, { status: 200 });
}

afterEach(() => vi.unstubAllGlobals());
reconnect.firstWaitMs = 1;

describe("an answer whose connection drops (a phone changing networks)", () => {
  it("picks up from the events it had, and says it is reconnecting meanwhile", async () => {
    const urls: string[] = [];
    const replies = [
      stream([text("One "), text("two "), '{"type":"text","te'], true), // dropped mid-line
      new Response("", { status: 502 }), // the proxy, while the phone is between networks
      stream([text("three "), done]),
    ];
    vi.stubGlobal("fetch", async (url: string) => {
      urls.push(url);
      return replies.shift()!;
    });
    const events: AgentEvent[] = [];
    const states: boolean[] = [];
    await sendMessage("s1", "Q?", (e) => events.push(e), (lost) => states.push(lost));
    expect(urls).toEqual([
      "/api/sessions/s1/messages",
      "/api/sessions/s1/events?after=2",
      "/api/sessions/s1/events?after=2",
    ]);
    expect(events.map((e) => (e.type === "text" ? e.text : e.type))).toEqual(["One ", "two ", "three ", "done"]);
    expect(states[0]).toBe(true);
    expect(states[states.length - 1]).toBe(false);
  });

  it("also reconnects when the stream just ends early, and follows a refresh to its new chat", async () => {
    const urls: string[] = [];
    const replies = [stream([line({ type: "session", id: "s2" }), text("Hm ")]), stream([done])];
    vi.stubGlobal("fetch", async (url: string) => {
      urls.push(url);
      return replies.shift()!;
    });
    const events: AgentEvent[] = [];
    await refreshTurn("s1", 0, "Q?", (e) => events.push(e));
    expect(urls[1]).toBe("/api/sessions/s2/events?after=2");
    expect(events[events.length - 1].type).toBe("done");
  });

  it("gives up when the chat is gone", async () => {
    const replies = [stream([text("One ")], true), new Response(JSON.stringify({ detail: "No such chat" }), { status: 404 })];
    vi.stubGlobal("fetch", async () => replies.shift()!);
    await expect(sendMessage("s1", "Q?", () => {})).rejects.toBeInstanceOf(ApiError);
  });
});
