import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  getConversation,
  interrupt,
  listConversations,
  newSession,
  refreshTurn,
  sendMessage,
  type AgentEvent,
  type ConversationSummary,
} from "./api";
import { Chat, type Turn } from "./components/Chat";
import { SavedConversation } from "./components/AnswerView";
import { PassagePanel } from "./components/PassagePanel";
import { Sidebar } from "./components/Sidebar";
import { useSettings } from "./settings";

type View = { kind: "chat" } | { kind: "saved"; name: string; markdown: string };

export default function App() {
  const [settings, setSettings] = useSettings();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [view, setView] = useState<View>({ kind: "chat" });
  const [passage, setPassage] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const session = useRef<string | null>(null);

  const refreshHistory = useCallback(() => {
    listConversations().then(setConversations).catch(() => {});
  }, []);
  useEffect(refreshHistory, [refreshHistory]);

  // Each reset of the turn list (New chat, opening a conversation) starts a new generation;
  // events from a request of an older generation are ignored.
  const generation = useRef(0);
  // How many questions each server chat has answered, so a turn knows its index there (Refresh).
  const answered = useRef<Record<string, number>>({});

  // Apply one streamed event to the turn being answered.
  const applier = (gen: number) => (e: AgentEvent) => {
    if (gen !== generation.current || e.type === "session") return;
    setTurns((ts) => {
      if (!ts.length) return ts;
      const t = { ...ts[ts.length - 1] };
      if (e.type === "text") t.text += e.text;
      else if (e.type === "reset") {
        if (t.text.trim()) t.steps = [...t.steps, { kind: "note", text: t.text.trim() }];
        t.text = "";
      } else if (e.type === "activity")
        t.steps = [...t.steps, { kind: "activity", label: e.label, detail: e.detail }];
      else if (e.type === "result") t.steps = [...t.steps, { kind: "result", detail: e.detail }];
      else if (e.type === "done") {
        t.streaming = false;
        t.text = e.answer || t.text;
        t.read = e.read;
        t.error = e.error;
        t.cost = e.cost_usd;
        t.cached = e.cached;
      }
      return [...ts.slice(0, -1), t];
    });
  };

  /** Record that the server chat answered the last turn, so Refresh can name it by index. */
  const placeLastTurn = (gen: number, sid: string) => {
    if (gen !== generation.current) return;
    const idx = answered.current[sid] ?? 0;
    answered.current[sid] = idx + 1;
    setTurns((ts) => (ts.length ? [...ts.slice(0, -1), { ...ts[ts.length - 1], server: { sid, idx } }] : ts));
  };

  const finish = (gen: number) => {
    if (gen === generation.current)
      setTurns((ts) => ts.map((t) => (t.streaming ? { ...t, streaming: false } : t)));
    setBusy(false);
    refreshHistory();
  };

  const ask = async (text: string) => {
    const gen = generation.current;
    const apply = applier(gen);
    setView({ kind: "chat" });
    setNotice(null);
    setBusy(true);
    setTurns((ts) => [...ts, { question: text, text: "", steps: [], read: [], streaming: true }]);
    try {
      if (!session.current) session.current = await newSession();
      try {
        await sendMessage(session.current, text, apply);
      } catch (err) {
        // The server was restarted or the chat expired: start a fresh one and ask again.
        if (!(err instanceof ApiError && err.status === 404)) throw err;
        session.current = await newSession();
        setNotice("The chat was restarted, so Theo no longer remembers the earlier questions.");
        await sendMessage(session.current, text, apply);
      }
      placeLastTurn(gen, session.current);
    } catch (err) {
      apply({ type: "done", answer: "", read: [], cost_usd: null, error: String((err as Error).message ?? err) });
    } finally {
      finish(gen);
    }
  };

  // Answer turn i again without the cache. The server starts a new chat, replays the earlier
  // questions from the cache, and asks this one fresh; later turns are dropped.
  const refresh = async (i: number) => {
    const target = turns[i]?.server;
    if (busy || !session.current || !target || target.sid !== session.current) return;
    const later = turns.length - 1 - i;
    if (later > 0 && !window.confirm(`Refreshing this answer removes the ${later} question${later > 1 ? "s" : ""} after it. Continue?`))
      return;
    const gen = generation.current;
    const apply = applier(gen);
    setNotice(null);
    setBusy(true);
    const before = turns;
    setTurns((ts) => [...ts.slice(0, i), { question: ts[i].question, text: "", steps: [], read: [], streaming: true }]);
    try {
      await refreshTurn(session.current, target.idx, turns[i].question, (e) => {
        if (e.type !== "session") return apply(e);
        // The new server chat holds the earlier turns (replayed) and then this one.
        session.current = e.id;
        answered.current[e.id] = target.idx;
        if (gen === generation.current)
          setTurns((ts) => ts.map((t, j) => (j < i && t.server ? { ...t, server: { sid: e.id, idx: t.server.idx } } : t)));
      });
      placeLastTurn(gen, session.current);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 404 || err.status === 409)) {
        // Refused before anything ran: put the answers back and explain. Only a 404 means the
        // server chat is gone; after a 409 it still holds the conversation.
        if (err.status === 404) session.current = null;
        if (gen === generation.current) setTurns(before);
        setNotice(`${err.message.replace(/\.?$/, ".")} The answers above are still shown.`);
      } else
        apply({ type: "done", answer: "", read: [], cost_usd: null, error: String((err as Error).message ?? err) });
    } finally {
      finish(gen);
    }
  };

  const stop = () => {
    if (session.current) interrupt(session.current);
  };

  const newChat = () => {
    if (busy) stop();
    generation.current++;
    session.current = null;
    setTurns([]);
    setNotice(null);
    setView({ kind: "chat" });
    setPassage(null);
    setSidebarOpen(false);
  };

  const openConversation = async (name: string) => {
    setSidebarOpen(false);
    try {
      const c = await getConversation(name);
      setView({ kind: "saved", name: c.name, markdown: c.markdown });
    } catch (err) {
      setNotice(String((err as Error).message ?? err));
    }
  };

  const closePassage = useCallback(() => setPassage(null), []);

  return (
    <div className={`app ${passage ? "with-panel" : ""}`}>
      <Sidebar
        open={sidebarOpen}
        conversations={conversations}
        current={view.kind === "saved" ? view.name : null}
        settings={settings}
        onSettings={setSettings}
        onNewChat={newChat}
        onOpenConversation={openConversation}
        onClose={() => setSidebarOpen(false)}
      />
      <main className="main">
        <header className="topbar">
          <button className="icon-btn menu" onClick={() => setSidebarOpen(true)} aria-label="Open menu">
            ☰
          </button>
          <span className="topbar-title">{view.kind === "saved" ? "Saved conversation" : "Theo"}</span>
          {view.kind === "saved" && (
            <button className="btn" onClick={() => setView({ kind: "chat" })}>
              Back to chat
            </button>
          )}
        </header>
        {view.kind === "chat" ? (
          <Chat
            turns={turns}
            busy={busy}
            details={settings.details}
            notice={notice}
            onSend={ask}
            onStop={stop}
            onPassage={setPassage}
            onRefresh={refresh}
            currentSession={busy ? null : session.current}
          />
        ) : (
          <section className="chat">
            <div className="turns saved">
              <SavedConversation markdown={view.markdown} onPassage={setPassage} />
            </div>
          </section>
        )}
      </main>
      {passage && <PassagePanel id={passage} onOpen={setPassage} onClose={closePassage} />}
    </div>
  );
}
