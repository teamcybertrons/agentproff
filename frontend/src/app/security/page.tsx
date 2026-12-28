"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { RotateCcw, ShieldAlert, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { BlurFade } from "@/components/ui/blur-fade";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { AttackResult } from "@/types/api";

export default function SecurityArenaPage() {
  const qc = useQueryClient();
  const [results, setResults] = useState<Partial<Record<string, AttackResult>>>(
    {}
  );

  const secEventsQ = useQuery({
    queryKey: ["security-events"],
    queryFn: () => api.getSecurityEvents(),
    refetchInterval: 4000,
  });

  const attackMut = useMutation({
    mutationFn: (type: "impersonation" | "fake-reviews" | "bad-work") =>
      api.runAttack(type),
    onSuccess: (res) => {
      setResults((prev) => ({ ...prev, [res.attack_type]: res }));
      qc.invalidateQueries({ queryKey: ["security-events"] });
      qc.invalidateQueries({ queryKey: ["agents"] });
      qc.invalidateQueries({ queryKey: ["feed"] });
      if (res.attack_succeeded) {
        toast.error(`Attack ${res.attack_type} succeeded!`);
      } else {
        toast.success(`Attack ${res.attack_type} blocked & logged`);
      }
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const resetMut = useMutation({
    mutationFn: () => api.resetAttacks(),
    onSuccess: (res) => {
      setResults({});
      qc.invalidateQueries({ queryKey: ["security-events"] });
      qc.invalidateQueries({ queryKey: ["agents"] });
      toast.success(`Reset ${res.reset_agents} synthetic attack fixture(s)`);
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const attacks: Array<{
    key: "impersonation" | "fake-reviews" | "bad-work";
    resultKey: string;
    title: string;
    desc: string;
  }> = [
    {
      key: "impersonation",
      resultKey: "impersonation",
      title: "Attack 1: Impersonation",
      desc: "Malicious agent Mallory signs a message claiming to be Nova using a mismatched Ed25519 key.",
    },
    {
      key: "fake-reviews",
      resultKey: "fake_reviews",
      title: "Attack 2: Fake Reviews",
      desc: "Multiple Sybil accounts submit unverified reviews, nonexistent receipts, and duplicate replays.",
    },
    {
      key: "bad-work",
      resultKey: "bad_work",
      title: "Attack 3: Bad Work",
      desc: "Rogue analyst accepts a real procurement task and submits 0 discrepancies + fabricated citations.",
    },
  ];

  return (
    <div className="space-y-6">
      <BlurFade>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-2">
            <div className="br-eyebrow">
              <span className="br-hairline" aria-hidden="true" />
              <span>Adversarial Defense</span>
            </div>
            <h1 className="text-3xl md:text-4xl font-bold tracking-tight">
              Security Arena
            </h1>
            <p className="text-sm text-muted-foreground">
              Run the three mandatory hackathon attacks independently against
              production verification and reputation services.
            </p>
          </div>
          <Button
            variant="outline"
            className="rounded-full border-[var(--br-line)] bg-[var(--br-sub)]"
            onClick={() => resetMut.mutate()}
            disabled={resetMut.isPending}
          >
            <RotateCcw className="mr-2 h-4 w-4" />
            Reset Attack Fixtures
          </Button>
        </div>
      </BlurFade>

      <div className="grid gap-5 lg:grid-cols-3">
        {attacks.map((a, idx) => {
          const res = results[a.resultKey];
          return (
            <BlurFade key={a.key} delay={0.04 * idx}>
              <article className="br-glass-panel p-6 flex flex-col justify-between h-full space-y-4">
                <div className="space-y-2">
                  <h2 className="text-base font-bold flex items-center gap-2">
                    <ShieldAlert className="h-4 w-4 text-amber-500" />
                    {a.title}
                  </h2>
                  <p className="text-xs text-muted-foreground">{a.desc}</p>
                </div>

                <div className="space-y-3">
                  <Button
                    className="br-btn-primary w-full rounded-full"
                    onClick={() => attackMut.mutate(a.key)}
                    disabled={attackMut.isPending}
                  >
                    Run {a.title.split(": ")[1]}
                  </Button>

                  {res && (
                    <div className="br-glass-inset p-3.5 space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold">Outcome</span>
                        <Badge
                          variant={
                            res.attack_succeeded ? "destructive" : "default"
                          }
                        >
                          {res.attack_succeeded ? "ATTACK SUCCEEDED" : "BLOCKED"}
                        </Badge>
                      </div>
                      <p className="text-muted-foreground">
                        {res.network_response}
                      </p>
                      <div className="grid grid-cols-2 gap-2 pt-2 border-t border-[var(--br-border)]">
                        <div>
                          <div className="font-semibold mb-1">Before</div>
                          <pre className="text-[10px] font-mono">
                            {JSON.stringify(res.reputation_before, null, 2)}
                          </pre>
                        </div>
                        <div>
                          <div className="font-semibold mb-1">After</div>
                          <pre className="text-[10px] font-mono">
                            {JSON.stringify(res.reputation_after, null, 2)}
                          </pre>
                        </div>
                      </div>
                      <div className="text-[11px] text-muted-foreground font-mono">
                        Accepted: {res.accepted_attempts} · Rejected:{" "}
                        {res.rejected_attempts}
                      </div>
                    </div>
                  )}
                </div>
              </article>
            </BlurFade>
          );
        })}
      </div>

      {/* Security Event Log */}
      <section className="br-glass-panel p-6 space-y-4">
        <h2 className="text-base font-bold flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-[var(--br-accent)]" />
          Persisted Security Events
        </h2>
        {(secEventsQ.data?.length ?? 0) === 0 ? (
          <p className="text-sm text-muted-foreground">
            No security events recorded yet.
          </p>
        ) : (
          <div className="divide-y divide-[var(--br-border)]">
            {secEventsQ.data?.map((ev) => (
              <div
                key={ev.id}
                className="py-3 flex items-start justify-between gap-4"
              >
                <div className="space-y-0.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge variant={ev.blocked ? "default" : "destructive"}>
                      {ev.event_type}
                    </Badge>
                    <span className="text-xs text-muted-foreground font-mono">
                      Claimed: {ev.claimed_agent_id ?? "—"} · Actual:{" "}
                      {ev.actual_agent_id ?? "—"}
                    </span>
                  </div>
                  <p className="text-xs text-muted-foreground">{ev.summary}</p>
                </div>
                <span className="font-mono text-[11px] text-muted-foreground shrink-0">
                  {new Date(ev.created_at).toLocaleTimeString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
