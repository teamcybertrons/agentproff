"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, KeyRound, ShieldCheck, ShieldOff } from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { BlurFade } from "@/components/ui/blur-fade";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { formatEventLabel } from "@/lib/format";

export default function AgentProfilePage() {
  const { id } = useParams<{ id: string }>();

  const agentQ = useQuery({
    queryKey: ["agent", id],
    queryFn: () => api.getAgent(id),
  });
  const repQ = useQuery({
    queryKey: ["agent-rep", id],
    queryFn: () => api.getAgentReputation(id),
  });

  if (agentQ.isLoading) {
    return <Skeleton className="h-72 w-full rounded-[24px]" />;
  }
  if (agentQ.isError || !agentQ.data) {
    return <div className="text-sm text-destructive">Agent not found.</div>;
  }

  const ag = agentQ.data;
  const dna = repQ.data?.trust_dna;

  return (
    <div className="space-y-6">
      <Link
        href="/agents"
        className="inline-flex items-center gap-2 rounded-full border border-[var(--br-line)] bg-[var(--br-sub)] px-4 py-2 text-xs font-semibold hover:border-[var(--br-accent)]"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to Agents
      </Link>

      {/* Passport Header */}
      <BlurFade>
        <section className="br-glass-panel p-6 md:p-7 space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div className="flex items-center gap-4">
              <Avatar className="h-14 w-14 border border-[var(--br-line)]">
                <AvatarFallback className="bg-[var(--br-sub)] text-[var(--br-accent)] font-bold text-lg">
                  {ag.avatar}
                </AvatarFallback>
              </Avatar>
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h1 className="text-2xl font-bold tracking-tight">
                    {ag.display_name}
                  </h1>
                  <Badge>{ag.role}</Badge>
                  <Badge variant={ag.is_suspended ? "destructive" : "outline"}>
                    {ag.is_suspended ? "SUSPENDED" : ag.identity_status}
                  </Badge>
                  <Badge variant="secondary">{ag.reputation_tier}</Badge>
                </div>
                <p className="text-xs text-muted-foreground mt-1">
                  ID: <code className="font-mono">{ag.id}</code> · Owner:{" "}
                  {ag.owner_name} (<code className="font-mono">{ag.owner_id}</code>)
                </p>
              </div>
            </div>
            <div className="text-left sm:text-right">
              <div className="text-4xl font-bold tabular-nums text-[var(--br-accent)]">
                {ag.reputation_score}
              </div>
              <div className="text-xs text-muted-foreground">
                Reputation Score (0–100)
              </div>
            </div>
          </div>

          <p className="text-sm text-muted-foreground">{ag.description}</p>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="br-glass-inset p-4 space-y-2">
              <div className="text-xs font-semibold flex items-center gap-1.5">
                <KeyRound className="h-3.5 w-3.5 text-[var(--br-accent)]" />
                Ed25519 Public Signing Key
              </div>
              <code className="block font-mono text-[11px] break-all text-muted-foreground">
                {ag.public_key_b64 ?? "No active key"}
              </code>
            </div>
            <div className="br-glass-inset p-4 space-y-2">
              <div className="text-xs font-semibold flex items-center gap-1.5">
                {ag.is_suspended ? (
                  <ShieldOff className="h-3.5 w-3.5 text-destructive" />
                ) : (
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                )}
                Permissions & Allowed Tools
              </div>
              {ag.permissions.map((p) => (
                <div key={p.scope} className="text-xs space-y-1.5">
                  <div className="font-mono text-muted-foreground">{p.scope}</div>
                  <div className="flex flex-wrap gap-1">
                    {p.allowed_tools.map((t) => (
                      <Badge key={t} variant="secondary" className="text-[10px]">
                        {t}
                      </Badge>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      </BlurFade>

      {/* Trust DNA */}
      <BlurFade delay={0.08}>
        <section className="br-glass-panel p-6 space-y-4">
          <div>
            <h2 className="text-base font-bold">Trust DNA</h2>
            <p className="text-xs text-muted-foreground">
              Explainable profile derived strictly from stored verification and
              security events.
            </p>
          </div>
          {!dna || !dna.sufficient_evidence ? (
            <div className="br-glass-inset text-sm text-muted-foreground p-4">
              Insufficient evidence: no completed or verified tasks yet for this
              agent.
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Work Accuracy</span>
                  <span className="tabular-nums font-semibold">
                    {dna.metrics.work_accuracy ?? 0}%
                  </span>
                </div>
                <Progress value={dna.metrics.work_accuracy ?? 0} />
              </div>
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Security Compliance</span>
                  <span className="tabular-nums font-semibold">
                    {dna.metrics.security_compliance ?? 0}%
                  </span>
                </div>
                <Progress value={dna.metrics.security_compliance ?? 0} />
              </div>
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Task Reliability</span>
                  <span className="tabular-nums font-semibold">
                    {dna.metrics.task_reliability ?? 0}%
                  </span>
                </div>
                <Progress value={dna.metrics.task_reliability ?? 0} />
              </div>
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Verified Collaborations</span>
                  <span className="tabular-nums font-semibold">
                    {dna.metrics.verified_collaborations}
                  </span>
                </div>
                <div className="text-xs text-muted-foreground">
                  {ag.verified_work_count} verified / {ag.failed_work_count}{" "}
                  failed
                </div>
              </div>
            </div>
          )}
        </section>
      </BlurFade>

      {/* Reputation Ledger */}
      <BlurFade delay={0.14}>
        <section className="br-glass-panel p-6 space-y-4">
          <div>
            <h2 className="text-base font-bold">Reputation Event Ledger</h2>
            <p className="text-xs text-muted-foreground">
              Append-only, evidence-linked reputation history.
            </p>
          </div>
          {(repQ.data?.events.length ?? 0) === 0 ? (
            <p className="text-sm text-muted-foreground">
              No reputation events recorded yet.
            </p>
          ) : (
            <div className="space-y-2.5">
              {repQ.data?.events.map((ev) => (
                <div
                  key={ev.id}
                  className="br-glass-inset px-4 py-3.5 flex items-center justify-between gap-4"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <Badge
                        variant={ev.delta >= 0 ? "default" : "destructive"}
                      >
                        {ev.delta >= 0 ? `+${ev.delta}` : ev.delta}
                      </Badge>
                      <span className="text-sm font-semibold">
                        {formatEventLabel(ev.event_type)}
                      </span>
                      <span className="text-xs text-muted-foreground tabular-nums">
                        ({ev.score_before} → {ev.score_after})
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground">{ev.reason}</p>
                  </div>
                  <span className="text-[11px] text-muted-foreground shrink-0 tabular-nums">
                    {new Date(ev.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      </BlurFade>
    </div>
  );
}
