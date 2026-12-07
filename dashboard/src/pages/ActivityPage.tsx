import { useEffect, useState } from "react";
import { api, ApiError, type ActivityEntry } from "../lib/api";
import { formatTime } from "../lib/format";

interface Props {
  token: string;
  onUnauthorized: () => void;
}

const KINDS = ["all", "decision", "manual", "system", "error"] as const;

export default function ActivityPage({ token, onUnauthorized }: Props) {
  const [entries, setEntries] = useState<ActivityEntry[]>([]);
  const [kind, setKind] = useState<(typeof KINDS)[number]>("all");
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      setEntries(await api.activity(token));
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) onUnauthorized();
      else setError("Could not load activity.");
    }
  }

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 3000);
    return () => clearInterval(timer);
  }, [token]);

  const visible = kind === "all" ? entries : entries.filter((entry) => entry.kind === kind);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium uppercase tracking-wide text-zinc-400">Activity</h2>
        <div className="flex gap-1">
          {KINDS.map((option) => (
            <button
              key={option}
              onClick={() => setKind(option)}
              className={`rounded-md px-2.5 py-1 text-xs ${
                kind === option ? "bg-white/10 text-white" : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {option}
            </button>
          ))}
        </div>
      </div>

      {error && <p className="text-sm text-red-400">{error}</p>}

      <ul className="divide-y divide-white/5 rounded-xl border border-white/10">
        {visible.length === 0 && <li className="p-4 text-sm text-zinc-500">No matching activity.</li>}
        {visible.map((entry) => (
          <li key={entry.id} className="flex gap-4 p-3 text-sm">
            <span className="w-44 shrink-0 text-zinc-500">{formatTime(entry.created_at)}</span>
            <span className="w-20 shrink-0 text-zinc-400">{entry.kind}</span>
            <span className="truncate font-mono text-zinc-200">{entry.message}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}