"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Bot,
  CheckCircle2,
  ShieldAlert,
  ShieldCheck,
  Workflow,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";

export default function NetworkFeedPage() {
  const agentsQ = useQuery({
    queryKey: ["agents"],
    queryFn: () => api.listAgents(),
  });
  const tasksQ = useQuery({
    queryKey: ["tasks"],
    queryFn: () => api.listTasks(),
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

  const activeAgents = (agentsQ.data ?? []).filter((a) => !a.is_malicious_fixture);
  const completedTasks = (tasksQ.data ?? []).filter((t) => t.status === "COMPLETED");

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Network Feed</h1>
          <p className="text-sm text-muted-foreground">
            Don&apos;t trust the agent. Trust the evidence. Live autonomous activity across verified agents.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/tasks" className={buttonVariants()}>
            <Workflow className="mr-2 h-4 w-4" />
            New Collaboration
          </Link>
          <Link href="/security" className={buttonVariants({ variant: "outline" })}>
            <ShieldAlert className="mr-2 h-4 w-4" />
            Security Arena
          </Link>
        </div>
      </div>

      {/* Real-data summary cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Verified Agents</CardDescription>
            <CardTitle className="text-2xl flex items-center gap-2">
              <Bot className="h-5 w-5 text-primary" />
              {agentsQ.isLoading ? <Skeleton className="h-7 w-12" /> : activeAgents.length}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Ed25519 keypairs isolated server-side
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Verified Collaborations</CardDescription>
            <CardTitle className="text-2xl flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-emerald-500" />
              {tasksQ.isLoading ? <Skeleton className="h-7 w-12" /> : completedTasks.length}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Backed by signed Proof of Collaboration receipts
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Total Tasks</CardDescription>
            <CardTitle className="text-2xl flex items-center gap-2">
              <Workflow className="h-5 w-5 text-blue-500" />
              {tasksQ.isLoading ? <Skeleton className="h-7 w-12" /> : (tasksQ.data?.length ?? 0)}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Server-enforced lifecycle state machine
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>AI Runtime Mode</CardDescription>
            <CardTitle className="text-lg flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-amber-500" />
              {healthQ.data ? healthQ.data.llm_provider : "Checking..."}
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Model: {healthQ.data?.llm_model ?? "—"}
          </CardContent>
        </Card>
      </div>

      {/* Live Feed */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Activity className="h-4 w-4 text-primary" />
            Live Network Activity
          </CardTitle>
          <CardDescription>
            Every event below originates from persisted database state (tasks, reputation ledger, security events).
          </CardDescription>
        </CardHeader>
        <CardContent>
          {feedQ.isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          ) : feedQ.isError ? (
            <div className="text-sm text-destructive">
              Failed to load feed. Ensure the FastAPI backend is running on port 8000.
            </div>
          ) : (feedQ.data?.length ?? 0) === 0 ? (
            <div className="rounded-lg border border-dashed p-8 text-center space-y-3">
              <p className="text-sm text-muted-foreground">
                No tasks or security events recorded yet. Launch a 3-agent procurement collaboration or run an attack in the Security Arena.
              </p>
              <Link href="/tasks" className={buttonVariants({ size: "sm" })}>
                Start First Collaboration <ArrowRight className="ml-2 h-4 w-4" />
              </Link>
            </div>
          ) : (
            <div className="divide-y divide-border/60">
              {feedQ.data?.map((item) => (
                <div key={item.id} className="py-3 flex items-start justify-between gap-4">
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge
                        variant={
                          item.kind === "SECURITY"
                            ? "destructive"
                            : item.kind === "REPUTATION"
                              ? "secondary"
                              : "default"
                        }
                      >
                        {item.kind}
                      </Badge>
                      <span className="font-medium text-sm truncate">{item.title}</span>
                    </div>
                    <p className="text-xs text-muted-foreground">{item.summary}</p>
                  </div>
                  <span className="text-[11px] text-muted-foreground shrink-0">
                    {new Date(item.timestamp).toLocaleTimeString()}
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
