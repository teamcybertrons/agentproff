"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, KeyRound, ShieldCheck, ShieldOff } from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";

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
    return <Skeleton className="h-72 w-full" />;
  }
  if (agentQ.isError || !agentQ.data) {
    return <div className="text-sm text-destructive">Agent not found.</div>;
  }

  const ag = agentQ.data;
  const dna = repQ.data?.trust_dna;

  return (
    <div className="space-y-6">
      <Link href="/agents" className={buttonVariants({ variant: "ghost", size: "sm" })}>
        <ArrowLeft className="mr-2 h-4 w-4" />
        Back to Agents
      </Link>

      {/* Passport Header */}
      <Card>
        <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-4">
            <Avatar className="h-12 w-12">
              <AvatarFallback>{ag.avatar}</AvatarFallback>
            </Avatar>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <CardTitle className="text-xl">{ag.display_name}</CardTitle>
                <Badge>{ag.role}</Badge>
                <Badge variant={ag.is_suspended ? "destructive" : "outline"}>
                  {ag.is_suspended ? "SUSPENDED" : ag.identity_status}
                </Badge>
                <Badge variant="secondary">{ag.reputation_tier}</Badge>
              </div>
              <CardDescription className="mt-1">
                ID: <code>{ag.id}</code> · Owner: {ag.owner_name} (<code>{ag.owner_id}</code>)
              </CardDescription>
            </div>
          </div>
          <div className="text-left sm:text-right">
            <div className="text-3xl font-bold">{ag.reputation_score}</div>
            <div className="text-xs text-muted-foreground">Reputation Score (0–100)</div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">{ag.description}</p>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-lg border p-3 space-y-2">
              <div className="text-xs font-medium flex items-center gap-1.5">
                <KeyRound className="h-3.5 w-3.5 text-primary" />
                Ed25519 Public Signing Key
              </div>
              <code className="block text-[11px] break-all text-muted-foreground">
                {ag.public_key_b64 ?? "No active key"}
              </code>
            </div>
            <div className="rounded-lg border p-3 space-y-2">
              <div className="text-xs font-medium flex items-center gap-1.5">
                {ag.is_suspended ? (
                  <ShieldOff className="h-3.5 w-3.5 text-destructive" />
                ) : (
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                )}
                Permissions & Allowed Tools
              </div>
              {ag.permissions.map((p) => (
                <div key={p.scope} className="text-xs space-y-1">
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
        </CardContent>
      </Card>

      {/* Trust DNA */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Trust DNA</CardTitle>
          <CardDescription>
            Explainable profile derived strictly from stored verification and security events.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {!dna || !dna.sufficient_evidence ? (
            <div className="text-sm text-muted-foreground rounded-lg border border-dashed p-4">
              Insufficient evidence: no completed or verified tasks yet for this agent.
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Work Accuracy</span>
                  <span>{dna.metrics.work_accuracy ?? 0}%</span>
                </div>
                <Progress value={dna.metrics.work_accuracy ?? 0} />
              </div>
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Security Compliance</span>
                  <span>{dna.metrics.security_compliance ?? 0}%</span>
                </div>
                <Progress value={dna.metrics.security_compliance ?? 0} />
              </div>
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Task Reliability</span>
                  <span>{dna.metrics.task_reliability ?? 0}%</span>
                </div>
                <Progress value={dna.metrics.task_reliability ?? 0} />
              </div>
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span>Verified Collaborations</span>
                  <span>{dna.metrics.verified_collaborations}</span>
                </div>
                <div className="text-xs text-muted-foreground">
                  {ag.verified_work_count} verified / {ag.failed_work_count} failed
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Reputation Ledger */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Reputation Event Ledger</CardTitle>
          <CardDescription>Append-only, evidence-linked reputation history.</CardDescription>
        </CardHeader>
        <CardContent>
          {(repQ.data?.events.length ?? 0) === 0 ? (
            <p className="text-sm text-muted-foreground">No reputation events recorded yet.</p>
          ) : (
            <div className="divide-y divide-border/60">
              {repQ.data?.events.map((ev) => (
                <div key={ev.id} className="py-3 flex items-center justify-between gap-4">
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <Badge variant={ev.delta >= 0 ? "default" : "destructive"}>
                        {ev.delta >= 0 ? `+${ev.delta}` : ev.delta}
                      </Badge>
                      <span className="text-sm font-medium">{ev.event_type}</span>
                      <span className="text-xs text-muted-foreground">
                        ({ev.score_before} → {ev.score_after})
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground">{ev.reason}</p>
                  </div>
                  <span className="text-[11px] text-muted-foreground">
                    {new Date(ev.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
