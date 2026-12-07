import { useEffect, useState } from "react";
import { api, ApiError, type PolicyDocument, type PolicyRule } from "../lib/api";

interface Props {
  token: string;
  onUnauthorized: () => void;
}

const TIERS: { key: PolicyRule["tier"]; label: string; note: string }[] = [
  { key: "hard_deny", label: "Always denied", note: "Checked first. A match always denies." },
  { key: "mandatory_ask", label: "Always asks you", note: "Checked next. A match always asks." },
  { key: "allow", label: "Allowed by policy", note: "Only narrow, explicit matches. Everything else asks." },
];

export default function PolicyPage({ token, onUnauthorized }: Props) {
  const [policy, setPolicy] = useState<PolicyDocument | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .policy(token)
      .then(setPolicy)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) onUnauthorized();
        else setError("Could not load the policy.");
      });
  }, [token]);

  if (error) return <p className="text-sm text-red-400">{error}</p>;
  if (!policy) return <p className="text-sm text-zinc-500">Loading policy…</p>;

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-sm font-medium uppercase tracking-wide text-zinc-400">Policy</h2>
        <p className="mt-1 text-sm text-zinc-500">
          Version {policy.version}. Rules are checked in this order. Nothing is allowed by default.
        </p>
      </div>

      {TIERS.map((tier) => {
        const rules = policy.rules.filter((rule) => rule.tier === tier.key);
        return (
          <section key={tier.key}>
            <h3 className="font-medium text-zinc-200">{tier.label}</h3>
            <p className="mb-3 text-xs text-zinc-500">{tier.note}</p>
            <ul className="divide-y divide-white/5 rounded-xl border border-white/10">
              {rules.map((rule) => (
                <li key={rule.id} className="space-y-1 p-4">
                  <div className="flex items-center justify-between gap-4">
                    <span className="font-mono text-sm text-zinc-100">{rule.id}</span>
                    <span className="text-xs text-zinc-500">{rule.action}</span>
                  </div>
                  <p className="font-mono text-xs text-zinc-400">{describeMatch(rule.match)}</p>
                  <p className="text-sm text-zinc-400">{rule.reason}</p>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

function describeMatch(match: Record<string, unknown>): string {
  const parts: string[] = [];
  if (typeof match.executable === "string") parts.push(match.executable);
  if (Array.isArray(match.args_prefix) && match.args_prefix.length > 0) {
    parts.push(match.args_prefix.join(" "));
  }
  if (typeof match.path_pattern === "string") parts.push(`path: ${match.path_pattern}`);
  return parts.length > 0 ? parts.join(" ") : "any request of this type";
}