import { useCallback, useEffect, useRef, useState, type CSSProperties } from "react";
import {
  ApiError,
  deleteConversation,
  errorText,
  forgetPublicLinks,
  getConversation,
  interrupt,
  listConversations,
  goDeeper,
  newSession,
  refreshTurn,
  summarize,
  sendMessage,
  type AgentEvent,
  type ConversationHit,
  type ConversationSummary,
} from "./api";
import { Chat, type ChatFocus, type Turn, type Version } from "./components/Chat";
import { OwnerFooter } from "./components/OwnerFooter";
import { loadBooks } from "./scripture";
import { noteAsked } from "./examples";
import { splitAnswer } from "./sections";
import { fromSaved, terseNote, terseText } from "./saved";
import { EMPTY_PANEL, SidePanel, openInPanel, panelHasContent, type PanelState } from "./components/SidePanel";
import { Sidebar } from "./components/Sidebar";
import { BibleContext, chatPrefs, SourcesContext, useSettings } from "./settings";
import { FeedbackDialog } from "./components/FeedbackDialog";
import { SourcesView } from "./components/SourcesView";
import { GlossaryPage } from "./components/GlossaryView";
import { TermsContext } from "./components/Markdown";
import { loadGlossary } from "./glossary";
import { BibleReader } from "./components/BibleReader";
import { JournalView } from "./components/JournalView";
import { useJournalFor } from "./journal";
import { questionAbout } from "./reading";
import { AdminView } from "./components/admin/AdminView";
import { AdminReminder } from "./components/admin/Reminder";
import { PublicLinksView } from "./components/PublicLinksView";
import { AboutView } from "./components/AboutView";
import { SettingsDialog } from "./components/SettingsDialog";
import { InviteDialog } from "./components/InviteDialog";
import { UsageDialog } from "./components/UsageDialog";
import { WhatsNewDialog } from "./components/WhatsNew";
import { MyUsageDialog } from "./components/MyUsageDialog";
import { useMe, useRefreshMe } from "./components/Auth";
import { PanelResizer } from "./components/PanelResizer";
import { loadPanelWidth, loadSidebarCollapsed, panelColumn, savePanelWidth, saveSidebarCollapsed } from "./layout";

// A saved conversation is shown with its own composer, so it can be continued. Its questions are
// turns of the chat (saved.ts); markdown is its file, shown instead when its transcript is gone ("").
type View =
  | { kind: "chat" }
  | { kind: "saved"; name: string; markdown: string; session: string | null }
  | { kind: "sources" }
  | { kind: "glossary" }
  | { kind: "bible" }
  | { kind: "journal" }
  | { kind: "admin" }
  | { kind: "links" } // every public link (the owner's, from the admin page)
  | { kind: "about" };

export default function App() {
  const me = useMe();
  const refreshMe = useRefreshMe();
  useJournalFor(me.username);
  const [settings, setSettings] = useSettings(me);
  const [turns, setTurns] = useState<Turn[]>([]);
  const turnsRef = useRef(turns); // the latest turns, for async code
  turnsRef.current = turns;
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  // An answer's connection dropped (a phone changing networks): Theo is still writing it.
  const [reconnecting, setReconnecting] = useState(false);
  /** For an answer started in chat `gen`: show its connection state while that chat is shown. */
  const connection = (gen: number) => (lost: boolean) => {
    if (gen === generation.current) setReconnecting(lost);
  };
  const [view, setView] = useState<View>({ kind: "chat" });
  // Where "Back" on the Sources page and the Bible reader returns to: the chat or saved
  // conversation left open there.
  const [returnTo, setReturnTo] = useState<View | null>(null);
  // The Bible reader is mounted the first time it is opened and then kept, so it keeps its place.
  const [readerOpened, setReaderOpened] = useState(false);
  const [readerTarget, setReaderTarget] = useState<{ ref: string; n: number } | null>(null);
  const [panel, setPanel] = useState<PanelState>(EMPTY_PANEL);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(loadSidebarCollapsed);
  const [panelWidth, setPanelWidth] = useState(loadPanelWidth);
  const collapseSidebar = (c: boolean) => {
    setSidebarCollapsed(c);
    saveSidebarCollapsed(c);
  };
  const resizePanel = (w: number | null) => {
    setPanelWidth(w);
    savePanelWidth(w);
  };
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [usageOpen, setUsageOpen] = useState(false);
  const [whatsNewOpen, setWhatsNewOpen] = useState(false);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  /** Leave the chat (or saved conversation) for a page with a Back button. */
  const openPage = (next: View) => {
    setSidebarOpen(false);
    if (view.kind === "chat" || view.kind === "saved") setReturnTo(view.kind === "saved" || turns.length ? view : null);
    if (next.kind === "bible") setReaderOpened(true);
    setView(next);
  };
  const openPageRef = useRef(openPage);
  openPageRef.current = openPage;
  /** A link: "read:<ref>" opens the Bible reader there; anything else opens in the side panel. */
  const openItem = useCallback((target: string) => {
    if (target.startsWith("read:")) {
      setReaderTarget((t) => ({ ref: target.slice(5), n: (t?.n ?? 0) + 1 }));
      openPageRef.current({ kind: "bible" });
    } else setPanel((p) => openInPanel(p, target));
  }, []);
  const session = useRef<string | null>(null);
  // The Claude Code session behind this chat, so it can be resumed (a saved conversation, or this
  // chat after a server restart).
  const conversation = useRef<string | null>(null);
  // Server chats opened by resuming one; the server can't refresh their answers (yet).
  const resumed = useRef(new Set<string>());
  const openSession = async (resume: string | null) => {
    const id = await newSession(resume, chatPrefs(settings));
    if (resume) resumed.current.add(id);
    return id;
  };

  const refreshHistory = useCallback(() => {
    listConversations().then(setConversations).catch(() => {});
  }, []);
  useEffect(refreshHistory, [refreshHistory]);
  useEffect(() => {
    loadBooks(); // book names for linking Scripture references
    loadGlossary(); // terms to underline in answers
  }, []);

  // Leaving or reloading the page while Theo is answering would lose the answer: ask first.
  useEffect(() => {
    if (!busy) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = ""; // older browsers need this to show the prompt
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [busy]);

  // Each reset of the turn list (New chat, opening a conversation) starts a new generation;
  // events from a request of an older generation are ignored.
  const generation = useRef(0);
  // How many questions each server chat has answered, so a turn knows its index there (Refresh).
  const answered = useRef<Record<string, number>>({});

  // Apply one streamed event to the turn being answered.
  const applier = (gen: number) => (e: AgentEvent) => {
    if (gen !== generation.current || e.type === "session") return;
    if (e.type === "done" && e.conversation) conversation.current = e.conversation;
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
        if (e.agent === false) {
          // no lengths, saved conversation or place in the server's chat: only the words
          Object.assign(t, { working: null, error: e.error });
          return [...ts.slice(0, -1), t];
        }
        // Record the version just written: the thorough one if this was "Go deeper".
        const v = t.working === "extended" ? "extended" : "regular";
        if (!e.error || t.text) t.versions = { ...(t.versions ?? {}), [v]: t.text };
        t.view = v;
        t.working = null;
        t.read = e.read;
        t.error = e.error;
        t.cost = e.cost_usd;
        t.timing = e.timing ?? null;
        t.conversation = e.conversation ?? t.conversation ?? null;
        t.cached = e.cached;
        t.settings = e.settings ?? t.settings ?? null;
        t.saved = e.saved ?? null;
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
    noteAsked(text); // an example question, if it is one, isn't offered again
    const gen = generation.current;
    let byAgent = true;
    const show = applier(gen);
    const apply = (e: AgentEvent) => {
      if (e.type === "done" && e.agent === false) byAgent = false;
      show(e);
    };
    setNotice(null);
    setBusy(true);
    setTurns((ts) => [...ts, { question: text, text: "", steps: [], read: [], streaming: true, started: Date.now() }]);
    try {
      if (!session.current) session.current = await openSession(conversation.current);
      try {
        await sendMessage(session.current, text, apply, connection(gen));
      } catch (err) {
        // The server was restarted or the chat expired: pick the conversation up again if it was
        // saved, otherwise start afresh, and ask again.
        if (!(err instanceof ApiError && err.status === 404)) throw err;
        try {
          session.current = await openSession(conversation.current);
        } catch {
          conversation.current = null;
          session.current = await newSession(null, chatPrefs(settings));
          setNotice("The chat was restarted, so Theo no longer remembers the earlier questions.");
        }
        await sendMessage(session.current, text, apply, connection(gen));
      }
      if (byAgent) placeLastTurn(gen, session.current);
    } catch (err) {
      apply({ type: "done", answer: "", read: [], cost_usd: null, error: errorText(err) });
    } finally {
      finish(gen);
    }
    if (byAgent && settings.length === "terse" && gen === generation.current) showTerse(gen);
  };

  const updateTurn = (gen: number, i: number, f: (t: Turn) => Turn) => {
    if (gen === generation.current) setTurns((ts) => ts.map((t, j) => (j === i ? f(t) : t)));
  };

  /** Show the terse version of turn i (default: the last), summarizing the regular one if needed. */
  const showTerse = async (gen: number, i?: number) => {
    await new Promise((r) => setTimeout(r, 0)); // let the finished answer render first
    const idx = i ?? turnsRef.current.length - 1;
    const target = turnsRef.current[idx];
    const regular = target?.versions?.regular;
    if (!target || !regular) return;
    if (target.versions?.terse) return updateTurn(gen, idx, (t) => ({ ...t, view: "terse", text: t.versions!.terse! }));
    updateTurn(gen, idx, (t) => ({ ...t, working: "terse" }));
    try {
      // kept with the conversation, so it's there when the conversation is opened again
      const answerOf = target.conversation ? { conversation: target.conversation, question: target.question } : undefined;
      const r = await summarize(splitAnswer(regular).main, settings.profile.audience, answerOf);
      const terse = terseText(r.text, regular);
      updateTurn(gen, idx, (t) => ({
        ...t,
        versions: { ...(t.versions ?? {}), terse },
        view: "terse",
        text: terse,
        working: null,
        note: terseNote(r.unverified),
      }));
    } catch (err) {
      updateTurn(gen, idx, (t) => ({ ...t, working: null, note: `Couldn't shorten this answer: ${(err as Error).message}` }));
    }
  };

  /** Switch turn i to another length, making it first if needed. */
  const changeLength = async (i: number, v: Version) => {
    const t = turns[i];
    if (!t || busy) return;
    const gen = generation.current;
    if (t.versions?.[v]) return updateTurn(gen, i, (x) => ({ ...x, view: v, text: x.versions![v]!, note: null }));
    if (v === "terse") return showTerse(gen, i);
    if (v === "regular") return;
    // Go deeper: a thorough follow-up in the same chat, shown as this turn's extended version.
    if (!session.current || i !== turns.length - 1) return;
    const sid = session.current;
    const apply = applier(gen);
    setBusy(true);
    setNotice(null);
    updateTurn(gen, i, (x) => ({ ...x, text: "", streaming: true, working: "extended", view: "extended", note: null, started: Date.now() }));
    try {
      await goDeeper(sid, t.question, apply, connection(gen));
      // The server counted it as another question in this chat (Refresh indexes).
      answered.current[sid] = (answered.current[sid] ?? 0) + 1;
    } catch (err) {
      apply({ type: "done", answer: "", read: [], cost_usd: null, error: errorText(err) });
    } finally {
      finish(gen);
      updateTurn(gen, i, (x) =>
        x.versions?.extended ? x : { ...x, view: "regular", text: x.versions?.regular ?? x.text, working: null },
      );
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
    setTurns((ts) => [...ts.slice(0, i), { question: ts[i].question, text: "", steps: [], read: [], streaming: true, started: Date.now() }]);
    try {
      await refreshTurn(session.current, target.idx, turns[i].question, (e) => {
        if (e.type !== "session") return apply(e);
        // The new server chat holds the earlier turns (replayed) and then this one.
        session.current = e.id;
        answered.current[e.id] = target.idx;
        if (gen === generation.current)
          setTurns((ts) => ts.map((t, j) => (j < i && t.server ? { ...t, server: { sid: e.id, idx: t.server.idx } } : t)));
      }, connection(gen));
      placeLastTurn(gen, session.current);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 404 || err.status === 409)) {
        // Refused before anything ran: put the answers back and explain. Only a 404 means the
        // server chat is gone; after a 409 it still holds the conversation.
        if (err.status === 404) session.current = null;
        if (gen === generation.current) setTurns(before);
        setNotice(`${err.message.replace(/\.?$/, ".")} The answers above are still shown.`);
      } else
        apply({ type: "done", answer: "", read: [], cost_usd: null, error: errorText(err) });
    } finally {
      finish(gen);
    }
  };

  const stop = () => {
    if (session.current) interrupt(session.current);
  };

  const newChat = () => {
    if (busy) {
      if (!window.confirm("Theo is still answering. Stop the answer and start a new chat?")) return;
      stop();
    }
    generation.current++;
    session.current = null;
    conversation.current = null;
    setTurns([]);
    setNotice(null);
    setReconnecting(false);
    setView({ kind: "chat" });
    setPanel(EMPTY_PANEL);
    setSidebarOpen(false);
  };

  /** Delete the saved conversation being shown, everywhere it is kept, after asking. */
  const removeConversation = async () => {
    if (view.kind !== "saved" || busy) return;
    const title = conversations.find((c) => c.name === view.name)?.title ?? "this conversation";
    if (
      !window.confirm(
        `Delete "${title}"?\n\nIt will be removed from Theo for good, and can't be continued. ` +
          "A public link made from it will only say that it was deleted. This can't be undone.",
      )
    )
      return;
    try {
      await deleteConversation(view.name);
    } catch (err) {
      setNotice(errorText(err));
      return;
    }
    forgetPublicLinks();
    newChat();
    setNotice(`Deleted "${title}".`);
    refreshHistory();
  };

  /** A question from the Bible reader: asked in the conversation the reader was opened from. */
  const askFromReader = (text: string) => {
    if (busy) return;
    setView(returnTo ?? { kind: "chat" });
    ask(text);
  };

  /** The question a search result opened a conversation at, and the words to highlight there. */
  const [focus, setFocus] = useState<ChatFocus | null>(null);

  const openConversation = async (name: string, at: { turn: number; marks: string[] } | null = null) => {
    if (busy) {
      if (!window.confirm("Theo is still answering. Stop the answer and open this conversation?")) return;
      stop();
    }
    setSidebarOpen(false);
    try {
      const c = await getConversation(name);
      const resume = conversations.find((x) => x.name === name)?.session ?? null;
      generation.current++;
      session.current = null;
      conversation.current = resume;
      // Each question as the chat showed it; the Markdown only if its transcript is gone.
      setTurns(c.turns ? c.turns.map((t) => fromSaved(t, c.session)) : []);
      setNotice(null);
      setReconnecting(false);
      setView({ kind: "saved", name: c.name, markdown: c.turns ? "" : c.markdown, session: resume });
      setFocus(at ? { ...at, n: (focus?.n ?? 0) + 1 } : null);
    } catch (err) {
      setNotice(errorText(err));
    }
  };


  return (
    <SourcesContext.Provider value={settings.sources}>
    <BibleContext.Provider value={settings.answer.bible}>
    <TermsContext.Provider value={settings.terms}>
      <div
        className={`app ${panelHasContent(panel) ? "with-panel" : ""} ${sidebarCollapsed ? "side-collapsed" : ""}`}
        style={{ "--pane": panelColumn(panelWidth) } as CSSProperties}
      >
        <Sidebar
          open={sidebarOpen}
          collapsed={sidebarCollapsed}
          onCollapse={collapseSidebar}
          conversations={conversations}
          current={view.kind === "saved" ? view.name : null}
          onOpenSettings={() => {
            setSidebarOpen(false);
            setSettingsOpen(true);
          }}
          onOpenUsage={() => {
            setSidebarOpen(false);
            setUsageOpen(true);
          }}
          onOpenWhatsNew={() => {
            setSidebarOpen(false);
            setWhatsNewOpen(true);
          }}
          onOpenFeedback={() => {
            setSidebarOpen(false);
            setFeedbackOpen(true);
          }}
          onOpenSources={() => openPage({ kind: "sources" })}
          onOpenGlossary={() => openPage({ kind: "glossary" })}
          onOpenBible={() => openPage({ kind: "bible" })}
          onOpenJournal={() => openPage({ kind: "journal" })}
          onOpenAbout={() => openPage({ kind: "about" })}
          onOpenAdmin={() => {
            refreshMe();
            openPage({ kind: "admin" });
          }}
          onNewChat={newChat}
          onOpenConversation={(name) => openConversation(name)}
          onOpenHit={(hit: ConversationHit) => openConversation(hit.name, { turn: hit.turn, marks: hit.marks })}
          onClose={() => setSidebarOpen(false)}
        />
        <main className="main">
          <header className="topbar">
            <button className="icon-btn menu" onClick={() => setSidebarOpen(true)} aria-label="Open menu">
              ☰
            </button>
            <span className="topbar-title">
              {view.kind === "saved"
                ? "Saved conversation"
                : view.kind === "sources"
                  ? "Sources"
                  : view.kind === "glossary"
                    ? "Glossary"
                  : view.kind === "journal"
                    ? "My journal"
                  : view.kind === "bible"
                    ? "Bible"
                    : view.kind === "admin"
                      ? "Admin"
                      : view.kind === "links"
                        ? "Public links"
                      : view.kind === "about"
                        ? "About"
                        : "Theo"}
            </span>
            {(view.kind === "sources" || view.kind === "glossary" || view.kind === "bible" || view.kind === "journal" || view.kind === "admin" || view.kind === "about") && returnTo && (
              <button className="btn" onClick={() => setView(returnTo)}>
                {busy ? "Back to the answer" : returnTo.kind === "saved" ? "Back to the conversation" : "Back to chat"}
              </button>
            )}
            {view.kind === "links" && (
              <button className="btn" onClick={() => setView({ kind: "admin" })}>
                Back to Admin
              </button>
            )}
            {view.kind === "saved" && (
              <button className="btn danger" onClick={removeConversation} disabled={busy} title="Delete this conversation">
                Delete
              </button>
            )}
            {view.kind !== "chat" && (
              <button className="btn" onClick={newChat}>
                New chat
              </button>
            )}
          </header>
          {readerOpened && (
            <BibleReader
              active={view.kind === "bible"}
              target={readerTarget}
              onOpen={openItem}
            />
          )}
          {view.kind === "bible" ? null : view.kind === "about" ? (
            <section className="chat">
              <div className="turns saved">
                <AboutView />
              </div>
            </section>
          ) : view.kind === "admin" ? (
            <section className="chat">
              <div className="turns saved">
                <AdminView
                  onInvite={() => setInviteOpen(true)}
                  onChanged={refreshMe}
                  onOpenLinks={() => setView({ kind: "links" })}
                />
              </div>
            </section>
          ) : view.kind === "links" ? (
            <section className="chat">
              <div className="turns saved">
                <PublicLinksView />
              </div>
            </section>
          ) : view.kind === "journal" ? (
            <section className="chat">
              <div className="turns saved">
                <JournalView onOpen={openItem} />
              </div>
            </section>
          ) : view.kind === "glossary" ? (
            <section className="chat">
              <div className="turns saved">
                <GlossaryPage onOpen={openItem} />
              </div>
            </section>
          ) : view.kind === "sources" ? (
            <section className="chat">
              <div className="turns saved">
                <SourcesView onOpen={openItem} onAsk={busy ? undefined : askFromReader} />
              </div>
            </section>
          ) : (
            <Chat
              turns={turns}
              busy={busy}
              details={settings.details && me.role === "owner"}
              notice={reconnecting ? "Connection lost. Theo is still working on the answer: reconnecting…" : notice}
              onSend={ask}
              onWhatsNew={() => setWhatsNewOpen(true)}
              onStop={stop}
              onPassage={openItem}
              // A continued conversation's earlier turns aren't in this chat's own history, so a
              // refresh couldn't replay them (see /api/sessions/{id}/refresh).
              onRefresh={view.kind === "saved" ? null : refresh}
              onLength={changeLength}
              currentSession={busy || resumed.current.has(session.current ?? "") ? null : session.current}
              earlier={view.kind === "saved" && view.markdown ? view.markdown : undefined}
              continuing={view.kind === "saved"}
              focus={view.kind === "saved" ? focus : null}
              savedSession={view.kind === "saved" ? view.session : null}
              canContinue={view.kind === "chat" || view.session !== null}
            />
          )}
          <OwnerFooter />
        </main>
        {panelHasContent(panel) && (
          <SidePanel
            state={panel}
            onChange={setPanel}
            onOpen={openItem}
            prefs={chatPrefs(settings)}
            busy={busy}
            onAskDeep={(ref, q) => askFromReader(questionAbout(ref, q))}
            onAsk={askFromReader}
            resizer={<PanelResizer width={panelWidth} onChange={resizePanel} />}
          />
        )}
        {me.auth && me.role === "owner" && (
          <AdminReminder
            attention={me.attention}
            hidden={view.kind === "admin"}
            onOpen={() => openPage({ kind: "admin" })}
            onRefresh={refreshMe}
          />
        )}
        <SettingsDialog open={settingsOpen} settings={settings} onSettings={setSettings} onClose={() => setSettingsOpen(false)} />
        <InviteDialog open={inviteOpen} onClose={() => setInviteOpen(false)} />
        <WhatsNewDialog open={whatsNewOpen} onClose={() => setWhatsNewOpen(false)} />
        {me.role === "owner" ? (
          <UsageDialog open={usageOpen} onClose={() => setUsageOpen(false)} />
        ) : (
          <MyUsageDialog open={usageOpen} onClose={() => setUsageOpen(false)} />
        )}
        <FeedbackDialog
          open={feedbackOpen}
          onClose={() => setFeedbackOpen(false)}
          context={
            turns.length
              ? { question: turns[turns.length - 1].question, answer: turns[turns.length - 1].text, conversation: conversation.current }
              : view.kind === "saved"
                ? { question: `Saved conversation: ${view.name}`, answer: "", conversation: view.session }
                : null
          }
        />
      </div>
    </TermsContext.Provider>
    </BibleContext.Provider>
    </SourcesContext.Provider>
  );
}
