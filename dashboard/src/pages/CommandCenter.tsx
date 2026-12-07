import { useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type ActivityEntry } from "../lib/api";
import { formatTime } from "../lib/format";

interface Props {
  token: string;
  onUnauthorized: () => void;
}

export default function CommandCenter({ token, onUnauthorized }: Props) {
  const [paused, setPaused] = useState<boolean | null>(null);
  const [pendingCount, setPendingCount] = useState(0);
  const [activity, setActivity] = useState<ActivityEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [toggling, setToggling] = useState(false);

  async function refresh() {
    try {
      const [status, pending, log] = await Promise.all([
        api.status(token),
        api.approvals(token, "pending"),
        api.activity(token),
      ]);
      setPaused(status.paused);
      setPendingCount(pending.length);
      setActivity(log.slice(0, 12));
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onUnauthorized();
        return;
      }
      setError("Lost contact with the AVYRA service.");
    }
  }

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [token]);

  async function togglePause() {
    if (paused === null) return;
    setToggling(true);
    try {
      const result = paused ? await api.resume(token) : await api.pause(token);
      setPaused(result.paused);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) onUnauthorized();
      else setError("Could not change the pause state.");
    } finally {
      setToggling(false);
    }
  }

  return (
    <div className="space-y-6">
      {error && <p className="text-sm text-red-400">{error}</p>}

      <section className="grid gap-4 md:grid-cols-3">
        <Card title="Automation">
          <p className={`text-2xl font-semibold ${paused ? "text-amber-300" : "text-emerald-300"}`}>
            {paused === null ? "…" : paused ? "Paused" : "Running"}
          </p>
          <p className="mt-1 text-sm text-zinc-400">
            {paused
              ? "Every request now waits for your decision."
              : "Safe requests are handled by policy."}
          </p>
          <button
            onClick={togglePause}
            disabled={paused === null || toggling}
            className="mt-4 rounded-md border border-white/10 px-3 py-1.5 text-sm hover:bg-white/5 disabled:opacity-40"
          >
            {paused ? "Resume automation" : "Pause automation"}
          </button>
        </Card>

        <Card title="Waiting for you">
          <p className="text-2xl font-semibold">{pendingCount}</p>
          <p className="mt-1 text-sm text-zinc-400">requests in the approval queue</p>
        </Card>

        <Card title="Service">
          <p className={`text-2xl font-semibold ${error ? "text-red-400" : "text-emerald-300"}`}>
            {error ? "Offline" : "Online"}
          </p>
          <p className="mt-1 text-sm text-zinc-400">Refreshes every 3 seconds</p>
        </Card>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-zinc-400">
          Recent activity
        </h2>
        <ul className="divide-y divide-white/5 rounded-xl border border-white/10">
          {activity.length === 0 && (
            <li className="p-4 text-sm text-zinc-500">No activity yet.</li>
          )}
          {activity.map((entry) => (
            <li key={entry.id} className="flex gap-4 p-3 text-sm">
              <span className="w-44 shrink-0 text-zinc-500">{formatTime(entry.created_at)}</span>
              <span className="w-20 shrink-0 text-zinc-400">{entry.kind}</span>
              <span className="truncate font-mono text-zinc-200">{entry.message}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.03] p-5">
      <h3 className="text-xs font-medium uppercase tracking-wide text-zinc-500">{title}</h3>
      <div className="mt-3">{children}</div>
    </div>
  );
}