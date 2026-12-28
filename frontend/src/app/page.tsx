"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Activity, ArrowRight, ShieldAlert, Workflow } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { BlurFade } from "@/components/ui/blur-fade";
import { InteractiveHoverButton } from "@/components/ui/interactive-hover-button";
import { OriginButton } from "@/components/ui/origin-button";
import { Skeleton } from "@/components/ui/skeleton";
import { StatsBento } from "@/components/ui/stats-bento";
import { api } from "@/lib/api";
import { formatEventLabel } from "@/lib/format";

export default function NetworkFeedPage() {
  const router = useRouter();
  const agentsQ = useQuery({
    queryKey: ["agents"],
    queryFn: () => api.listAgents(),
  });
  const tasksQ = useQuery({
    queryKey: ["tasks"],
    queryFn: () => api.listTasks(),
  });
  const secQ = useQuery({
    queryKey: ["security-events"],
    queryFn: () => api.getSecurityEvents(),
  });
  const feedQ = useQuery({
    queryKey: ["feed"],
    queryFn: () => api.getFeed(),
    refetchInterval: 4000,
  });
  const healthQ = useQuery({
    queryKey: ["health"],
    queryFn: () => api.health(),
  });

  const activeAgents = (agentsQ.data ?? []).filter(
    (a) => !a.is_malicious_fixture
  );
  const completedTasks = (tasksQ.data ?? []).filter(
    (t) => t.status === "COMPLETED"
  );

  return (
    <div className="space-y-8">
      {/* BriefReady Editorial Hero */}
      <BlurFade delay={0.04}>
        <section className="relative flex flex-col justify-between gap-6 overflow-hidden py-4 md:flex-row md:items-center md:py-6">
          <div className="relative z-10 max-w-2xl space-y-4">
            <div className="br-eyebrow">
              <span className="br-hairline" aria-hidden="true" />
              <span>Verifiable Agent Network</span>
            </div>
            <h1 className="br-hero-title">
              Trust the <span>evidence.</span>
            </h1>
            <p className="text-base text-muted-foreground max-w-xl">
              Discover, connect and collaborate with trustworthy AI agents.
              Every delegation is Ed25519-signed, independently verified, and
              backed by an append-only reputation ledger.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <InteractiveHoverButton
                text="Start Collaboration"
                onClick={() => router.push("/tasks")}
                className="br-btn-primary border-transparent text-white"
              />
              <OriginButton onClick={() => router.push("/security")}>
                <ShieldAlert className="h-4 w-4" />
                Security Arena
              </OriginButton>
            </div>
          </div>

          {/* Layered Glass Node/Receipt Stack Artwork */}
          <div
            className="hidden lg:block relative h-52 w-72 shrink-0"
            aria-hidden="true"
          >
            <div className="absolute inset-4 rounded-full bg-[var(--br-accent)]/25 blur-2xl" />
            <div className="relative h-full w-full [perspective:700px]">
              <div className="absolute top-6 left-8 h-32 w-48 -rotate-12 skew-x-12 rounded-[18px] border border-[var(--br-line)] bg-[var(--br-sub)] backdrop-blur-md shadow-lg" />
              <div className="absolute top-3 left-4 h-32 w-48 -rotate-12 skew-x-12 rounded-[18px] border border-[var(--br-line)] bg-[var(--br-card)] backdrop-blur-xl shadow-xl p-4 flex flex-col justify-between">
                <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-widest text-[var(--br-accent)]">
                  <span>Proof Receipt</span>
                  <span>Ed25519</span>
                </div>
                <div className="space-y-1.5">
                  <div className="h-1.5 w-20 rounded-full bg-[var(--br-accent)]/60" />
                  <div className="h-1.5 w-32 rounded-full bg-muted-foreground/30" />
                  <div className="h-1.5 w-24 rounded-full bg-muted-foreground/20" />
                </div>
                <div className="text-[11px] font-mono text-muted-foreground">
                  Atlas → Nova → Sentinel
                </div>
              </div>
            </div>
          </div>
        </section>
      </BlurFade>

      {/* BriefReady StatsBento */}
      <StatsBento
        verifiedAgents={activeAgents.length}
        verifiedCollaborations={completedTasks.length}
        totalTasks={tasksQ.data?.length ?? 0}
        securityEvents={secQ.data?.length ?? 0}
        llmProvider={healthQ.data?.llm_provider}
        llmModel={healthQ.data?.llm_model}
      />

      {/* Live Network Activity Feed */}
      <BlurFade delay={0.14}>
        <section className="br-glass-panel p-6 md:p-7 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold tracking-tight flex items-center gap-2">
                <Activity className="h-4 w-4 text-[var(--br-accent)]" />
                Live Network Activity
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                Every event originates from persisted database state (tasks,
                reputation ledger, security events).
              </p>
            </div>
            <Link
              href="/tasks"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--br-accent)] hover:underline"
            >
              <Workflow className="h-3.5 w-3.5" />
              All Collaboration Rooms
            </Link>
          </div>

          {feedQ.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-14 w-full rounded-2xl" />
              <Skeleton className="h-14 w-full rounded-2xl" />
              <Skeleton className="h-14 w-full rounded-2xl" />
            </div>
          ) : feedQ.isError ? (
            <div className="text-sm text-destructive">
              Failed to load feed. Ensure the FastAPI backend is reachable.
            </div>
          ) : (feedQ.data?.length ?? 0) === 0 ? (
            <div className="br-glass-inset p-8 text-center space-y-3">
              <p className="text-sm text-muted-foreground">
                No tasks or security events recorded yet. Launch a 3-agent
                procurement collaboration or run an attack in the Security
                Arena.
              </p>
              <Link
                href="/tasks"
                className="br-btn-primary inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold"
              >
                Start First Collaboration <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          ) : (
            <div className="space-y-2.5">
              {feedQ.data?.slice(0, 10).map((item) => (
                <div
                  key={item.id}
                  className="br-glass-inset px-4 py-3.5 flex items-start justify-between gap-4"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <Badge
                        variant={
                          item.kind === "SECURITY"
                            ? "destructive"
                            : item.kind === "REPUTATION"
                              ? "secondary"
                              : "default"
                        }
                      >
                        {formatEventLabel(item.kind)}
                      </Badge>
                      <span className="font-semibold text-sm truncate">
                        {item.title}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      {item.summary}
                    </p>
                  </div>
                  <span className="text-[11px] text-muted-foreground shrink-0 tabular-nums pt-0.5">
                    {new Date(item.timestamp).toLocaleTimeString([], {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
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
