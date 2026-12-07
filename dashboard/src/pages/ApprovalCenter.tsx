import { useEffect, useState } from "react";
import { type Approval as ApprovalItem } from "../lib/api";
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
  const [selected, setSelected] = useState<Approval | null>(null);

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
      {selected && <DetailPanel item={selected} onClose={() => setSelected(null)} />}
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
              <li key={item.id} onClick={() => setSelected(item)} className="cursor-pointer rounded-xl border border-amber-400/20 bg-white/[0.02] p-4 hover:bg-white/[0.04]">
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
                      onClick={(event) => { event.stopPropagation(); decide(item.id, "rejected"); }}
                      disabled={busyId === item.id}
                      className="rounded-md border border-red-400/30 px-3 py-1.5 text-sm text-red-300 hover:bg-red-400/10 disabled:opacity-40"
                    >
                      Reject
                    </button>
                    <button
                      onClick={(event) => { event.stopPropagation(); decide(item.id, "approved"); }}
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
            <li key={item.id} onClick={() => setSelected(item)} className="flex cursor-pointer items-center gap-4 p-3 text-sm hover:bg-white/[0.03]">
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

function DetailPanel({ item, onClose }: { item: Approval; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-10 flex items-start justify-center bg-black/60 p-6" onClick={onClose}>
      <div
        className="mt-16 w-full max-w-2xl space-y-4 rounded-xl border border-white/10 bg-[#0b0d10] p-6"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h3 className="font-semibold">Request detail</h3>
          <button onClick={onClose} className="text-sm text-zinc-400 hover:text-zinc-200">Close</button>
        </div>
        <dl className="grid grid-cols-[9rem_1fr] gap-y-2 text-sm">
          <dt className="text-zinc-500">Request ID</dt><dd className="font-mono break-all">{item.id}</dd>
          <dt className="text-zinc-500">Tool</dt><dd>{item.tool_name}</dd>
          <dt className="text-zinc-500">Action</dt><dd className="font-mono break-all">{item.summary}</dd>
          <dt className="text-zinc-500">Workspace</dt><dd className="font-mono break-all">{item.workspace}</dd>
          <dt className="text-zinc-500">Session</dt><dd className="font-mono">{item.session_id}</dd>
          <dt className="text-zinc-500">Policy decision</dt><dd>{item.decision}</dd>
          <dt className="text-zinc-500">Matched rule</dt><dd className="font-mono">{item.policy_id} (v{item.policy_version})</dd>
          <dt className="text-zinc-500">Reason</dt><dd>{item.decision_reason}</dd>
          <dt className="text-zinc-500">Final status</dt><dd>{STATUS_LABEL[item.status] ?? item.status}</dd>
          <dt className="text-zinc-500">Received</dt><dd>{formatTime(item.created_at)}</dd>
          <dt className="text-zinc-500">Resolved</dt><dd>{item.resolved_at ? formatTime(item.resolved_at) : "?"}</dd>
        </dl>
      </div>
    </div>
  );
}
