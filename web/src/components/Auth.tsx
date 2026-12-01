// Signing in: the sign-in page, the page an invitation link opens, and the gate that shows one
// of them, or the app once someone is signed in.
import { createContext, useContext, useEffect, useState, type FormEvent, type ReactNode } from "react";
import { acceptInvitation, checkInvitation, getMe, login, logout, SIGNED_OUT, type Me } from "../api";
import { content } from "../content";

const MeContext = createContext<Me | null>(null);

/** The signed-in user (inside AuthGate). */
export function useMe(): Me {
  const me = useContext(MeContext);
  if (!me) throw new Error("useMe outside AuthGate");
  return me;
}

export async function signOut() {
  await logout().catch(() => {});
  window.dispatchEvent(new Event(SIGNED_OUT));
}

// /join/7KQM-X4TP (and the older, longer /invite/… links)
const inviteToken = () => window.location.pathname.match(/^\/(?:join|invite)\/([\w-]+)\/?$/)?.[1] ?? null;

export function AuthGate({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined: still checking
  const [token, setToken] = useState(inviteToken);

  useEffect(() => {
    getMe().then(setMe).catch(() => setMe(null));
    const out = () => setMe(null);
    window.addEventListener(SIGNED_OUT, out);
    return () => window.removeEventListener(SIGNED_OUT, out);
  }, []);

  const signedIn = (m: Me) => {
    if (token) {
      window.history.replaceState(null, "", "/");
      setToken(null);
    }
    setMe(m);
  };

  if (me === undefined) return null;
  if (token && me && me.auth)
    return (
      <SignedInWithInvite
        me={me}
        onContinue={() => {
          window.history.replaceState(null, "", "/");
          setToken(null);
        }}
        onSignOut={async () => {
          await logout().catch(() => {});
          setMe(null);                       // the invitation page shows next
        }}
      />
    );
  if (token && !me) return <InvitePage token={token} onDone={signedIn} />;
  if (!me) return <SignInPage onDone={signedIn} />;
  return <MeContext.Provider value={me}>{children}</MeContext.Provider>;
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="auth">
      <div className="auth-card">
        <h1 className="welcome-logo">
          <img className="logo-for-light" src="/logo-light.png" alt={content.logoAlt} width="160" height="160" />
          <img className="logo-for-dark" src="/logo-dark.png" alt={content.logoAlt} width="160" height="160" />
        </h1>
        <h2>{title}</h2>
        {children}
      </div>
    </main>
  );
}

/** An invitation link opened while signed in: it's for a new account, so say so. */
function SignedInWithInvite({ me, onContinue, onSignOut }: { me: Me; onContinue: () => void; onSignOut: () => void }) {
  return (
    <Card title="This is an invitation link">
      <p className="muted">
        You're signed in as <strong>{me.name}</strong>. The invitation is for creating a new account: to use it, sign out
        first, or open the link in a private window.
      </p>
      <div className="auth-form">
        <button className="btn primary wide" onClick={onContinue}>Go to Theo</button>
        <button className="btn wide" onClick={onSignOut}>Sign out and use this invitation</button>
      </div>
    </Card>
  );
}

function useSubmit(action: () => Promise<Me>, onDone: (m: Me) => void) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onDone(await action());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  };
  return { error, busy, submit };
}

function SignInPage({ onDone }: { onDone: (m: Me) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const { error, busy, submit } = useSubmit(() => login(username, password), onDone);
  return (
    <Card title="Sign in">
      <form onSubmit={submit} className="auth-form">
        <label>
          Username
          <input autoFocus autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="btn primary wide" disabled={busy || !username || !password}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="muted small">Theo is by invitation. Ask the person who invited you if you've lost your password.</p>
      </form>
    </Card>
  );
}

function InvitePage({ token, onDone }: { token: string; onDone: (m: Me) => void }) {
  const [valid, setValid] = useState<boolean | null>(null);
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const { error, busy, submit } = useSubmit(() => {
    if (password !== again) return Promise.reject(new Error("The two passwords don't match."));
    return acceptInvitation(token, username, name, password);
  }, onDone);

  useEffect(() => {
    checkInvitation(token).then(() => setValid(true)).catch(() => setValid(false));
  }, [token]);

  if (valid === null) return null;
  if (!valid)
    return (
      <Card title="This invitation can't be used">
        <p className="muted">It has expired or has already been used. Ask for a new one, or sign in if you already have an account.</p>
        <a className="btn wide" href="/">Sign in</a>
      </Card>
    );
  return (
    <Card title="You're invited to Theo">
      <form onSubmit={submit} className="auth-form">
        <label>
          Your name
          <input autoFocus autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Username <span className="muted small">(or your email address)</span>
          <input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
        </label>
        <label>
          Password <span className="muted small">(at least 10 characters)</span>
          <input type="password" autoComplete="new-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} />
        </label>
        <label>
          Password again
          <input type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} />
        </label>
        {error && <p className="error">{error}</p>}
        <button className="btn primary wide" disabled={busy || !name || !username || !password}>
          {busy ? "Creating your account…" : "Create account"}
        </button>
      </form>
    </Card>
  );
}
