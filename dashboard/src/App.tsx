import { useState, type FormEvent } from "react";
import { api, ApiError } from "./lib/api";
import CommandCenter from "./pages/CommandCenter";
import ApprovalCenter from "./pages/ApprovalCenter";
import ActivityPage from "./pages/ActivityPage";
import PolicyPage from "./pages/PolicyPage";

type Tab = "command" | "approvals" | "activity" | "policy";

export default function App() {
  const [token, setToken] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<Tab>("command");

  async function connect(event: FormEvent) {
    event.preventDefault();
    const candidate = input.trim();
    setBusy(true);
    setError(null);
    try {
      await api.status(candidate);
      setToken(candidate);
      setInput("");
      setTab("command");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setError("That token was rejected.");
      } else {
        setError("Cannot reach the AVYRA service. Is it running on port 8765?");
      }
    } finally {
      setBusy(false);
    }
  }

  function signOut(reason?: string) {
    setToken(null);
    setError(reason ?? null);
  }

  if (!token) {
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <form onSubmit={connect} className="w-full max-w-md space-y-4 rounded-xl border border-white/10 bg-white/[0.03] p-8">
          <div>
            <h1 className="text-xl font-semibold tracking-tight">AVYRA</h1>
            <p className="mt-1 text-sm text-zinc-400">Paste your local API token to connect.</p>
          </div>
          <input
            type="password"
            autoComplete="off"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Token"
            className="w-full rounded-md border border-white/10 bg-black/40 px-3 py-2 font-mono text-sm outline-none focus:border-cyan-400/60"
          />
          {error && <p className="text-sm text-red-400">{error}</p>}
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="w-full rounded-md bg-cyan-400/90 px-3 py-2 text-sm font-medium text-black disabled:opacity-40"
          >
            {busy ? "Connecting…" : "Connect"}
          </button>
          <p className="text-xs text-zinc-500">Find the token in %LOCALAPPDATA%\AVYRA\api_token.txt</p>
        </form>
      </main>
    );
  }

  const handleExpired = () => signOut("Session ended. Paste your token again.");

  return (
    <div className="min-h-screen">
      <header className="flex items-center justify-between border-b border-white/10 px-6 py-4">
        <div className="flex items-center gap-8">
          <span className="font-semibold tracking-tight">AVYRA</span>
          <nav className="flex gap-1">
            <TabButton active={tab === "command"} onClick={() => setTab("command")}>
              Command Center
            </TabButton>
            <TabButton active={tab === "approvals"} onClick={() => setTab("approvals")}>
              Approvals
            </TabButton>
            <TabButton active={tab === "activity"} onClick={() => setTab("activity")}>
              Activity
            </TabButton>
            <TabButton active={tab === "policy"} onClick={() => setTab("policy")}>
              Policy
            </TabButton>
          </nav>
        </div>
        <button onClick={() => signOut()} className="text-sm text-zinc-400 hover:text-zinc-200">
          Sign out
        </button>
      </header>

      <main className="mx-auto max-w-5xl p-6">
        {tab === "command" && <CommandCenter token={token} onUnauthorized={handleExpired} />}
        {tab === "approvals" && <ApprovalCenter token={token} onUnauthorized={handleExpired} />}
        {tab === "activity" && <ActivityPage token={token} onUnauthorized={handleExpired} />}
        {tab === "policy" && <PolicyPage token={token} onUnauthorized={handleExpired} />}
      </main>
    </div>
  );
}

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`rounded-md px-3 py-1.5 text-sm ${
        active ? "bg-white/10 text-white" : "text-zinc-400 hover:text-zinc-200"
      }`}
    >
      {children}
    </button>
  );
}