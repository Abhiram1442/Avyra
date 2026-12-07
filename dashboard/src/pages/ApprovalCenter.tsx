import { useEffect, useState } from "react";
import { api, ApiError, type Approval } from "../lib/api";
import { formatTime } from "../lib/format";

interface Props {
  token: string;
  onUnauthorized: () => void;
}

const STATUS_LABEL: Record<string, string> = {
  approved: "Approved by you",
  rejected: "Rejected by you",
  auto_allowed: "Allowed by policy",
  auto_denied: "Denied by policy",
};

export default function ApprovalCenter({ token, onUnauthorized }: Props) {
  const [pending, setPending] = useState<Approval[]>([]);
  const [recent, setRecent] = useState<Approval[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function handleError(err: unknown) {
    if (err instanceof ApiError && err.status === 401) onUnauthorized();
    else setError("Could not reach the AVYRA service.");
  }

  async function refresh() {
    try {
      const [queue, all] = await Promise.all([
        api.approvals(token, "pending"),
        api.approvals(token),
      ]);
      setPending(queue);
      setRecent(all.filter((item) => item.status !== "pending").slice(0, 10));
      setError(null);
    } catch (err) {
      handleError(err);
    }
  }

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [token]);

  async function decide(id: string, outcome: "approved" | "rejected") {
    setBusyId(id);
    setError(null);
    try {
      await api.decide(token, id, outcome);
      await refresh();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setError("That request was already decided elsewhere.");
        await refresh();
      } else {
        handleError(err);
      }
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-8">
      {error && <p className="text-sm text-red-400">{error}</p>}

      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-400">
          Waiting for approval ({pending.length})
        </h2>

        {pending.length === 0 ? (
          <p className="rounded-xl border border-white/10 p-6 text-sm text-zinc-500">
            Nothing is waiting. Requests that need your review appear here.
          </p>
        ) : (
          <ul className="space-y-3">
            {pending.map((item) => (
              <li key={item.id} className="rounded-xl border border-amber-400/20 bg-white/[0.02] p-4">
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0 space-y-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-400">
                      <span className="rounded bg-white/5 px-2 py-0.5">{item.tool_name}</span>
                      <span>{formatTime(item.created_at)}</span>
                      <span className="truncate">{item.workspace}</span>
                    </div>
                    <p className="break-all font-mono text-sm text-zinc-100">{item.summary}</p>
                    <p className="text-sm text-zinc-400">{item.decision_reason}</p>
                    <p className="text-xs text-zinc-600">
                      Rule: {item.policy_id} · policy v{item.policy_version}
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    <button
                      onClick={() => decide(item.id, "rejected")}
                      disabled={busyId === item.id}
                      className="rounded-md border border-red-400/30 px-3 py-1.5 text-sm text-red-300 hover:bg-red-400/10 disabled:opacity-40"
                    >
                      Reject
                    </button>
                    <button
                      onClick={() => decide(item.id, "approved")}
                      disabled={busyId === item.id}
                      className="rounded-md bg-emerald-400/90 px-3 py-1.5 text-sm font-medium text-black disabled:opacity-40"
                    >
                      Approve
                    </button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-400">
          Recently decided
        </h2>
        <ul className="divide-y divide-white/5 rounded-xl border border-white/10">
          {recent.length === 0 && (
            <li className="p-4 text-sm text-zinc-500">Nothing decided yet.</li>
          )}
          {recent.map((item) => (
            <li key={item.id} className="flex items-center gap-4 p-3 text-sm">
              <span className="w-44 shrink-0 text-zinc-500">{formatTime(item.created_at)}</span>
              <span
                className={`w-40 shrink-0 ${
                  item.status === "approved" || item.status === "auto_allowed"
                    ? "text-emerald-300"
                    : "text-red-300"
                }`}
              >
                {STATUS_LABEL[item.status] ?? item.status}
              </span>
              <span className="truncate font-mono text-zinc-200">{item.summary}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}