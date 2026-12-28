"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldOff, Sliders, Square } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { BlurFade } from "@/components/ui/blur-fade";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

export default function HumanControlPage() {
  const qc = useQueryClient();

  const agentsQ = useQuery({
    queryKey: ["agents"],
    queryFn: () => api.listAgents({ include_malicious: false } as never),
  });
  const tasksQ = useQuery({
    queryKey: ["tasks"],
    queryFn: () => api.listTasks(),
    refetchInterval: 2000,
  });

  const suspendMut = useMutation({
    mutationFn: ({ id, suspended }: { id: string; suspended: boolean }) =>
      api.suspendAgent(
        id,
        suspended,
        suspended
          ? "Suspended by human operator"
          : "Reinstated by human operator"
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agents"] });
      toast.success("Agent status updated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const availMut = useMutation({
    mutationFn: ({
      id,
      availability,
    }: {
      id: string;
      availability: "AVAILABLE" | "OFFLINE";
    }) => api.setAvailability(id, availability),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agents"] });
      toast.success("Availability updated");
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const cancelMut = useMutation({
    mutationFn: (taskId: string) =>
      api.cancelTask(taskId, "Emergency stop from Control Center"),
    onSuccess: (task) => {
      qc.invalidateQueries({ queryKey: ["tasks"] });
      if (task.status === "CANCELLED") {
        toast.warning("Task stopped on backend (CANCELLED)");
      } else {
        toast.info(`Task status: ${task.status}`);
      }
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const activeTasks = (tasksQ.data ?? []).filter(
    (t) => !["COMPLETED", "FAILED", "CANCELLED"].includes(t.status)
  );

  return (
    <div className="space-y-6">
      <BlurFade>
        <div className="space-y-2">
          <div className="br-eyebrow">
            <span className="br-hairline" aria-hidden="true" />
            <span>Operator Governance</span>
          </div>
          <h1 className="text-3xl md:text-4xl font-bold tracking-tight">
            Human Control Center
          </h1>
          <p className="text-sm text-muted-foreground">
            Monitor active tasks, enforce emergency stops, and manage agent
            availability and suspension.
          </p>
        </div>
      </BlurFade>

      {/* Active Tasks — never hidden behind animations */}
      <section className="br-glass-panel p-6 space-y-4">
        <div>
          <h2 className="text-base font-bold flex items-center gap-2">
            <Sliders className="h-4 w-4 text-[var(--br-accent)]" />
            Running Tasks ({activeTasks.length})
          </h2>
          <p className="text-xs text-muted-foreground">
            Stopping a task cancels backend execution, persists CANCELLED state,
            and blocks rewards.
          </p>
        </div>
        {activeTasks.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No tasks currently running.
          </p>
        ) : (
          <div className="divide-y divide-[var(--br-border)]">
            {activeTasks.map((t) => (
              <div
                key={t.id}
                className="py-3 flex items-center justify-between gap-4"
              >
                <div>
                  <div className="font-semibold text-sm">{t.title}</div>
                  <div className="text-xs text-muted-foreground font-mono">
                    {t.id} · Status: {t.status}
                  </div>
                </div>
                <Button
                  variant="destructive"
                  size="sm"
                  className="rounded-full px-4"
                  onClick={() => cancelMut.mutate(t.id)}
                >
                  <Square className="mr-2 h-3.5 w-3.5" />
                  Emergency Stop
                </Button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Agent Governance */}
      <section className="br-glass-panel p-6 space-y-4">
        <div>
          <h2 className="text-base font-bold flex items-center gap-2">
            <ShieldOff className="h-4 w-4 text-amber-500" />
            Agent Governance
          </h2>
          <p className="text-xs text-muted-foreground">
            Suspend compromised agents or toggle availability for automatic
            discovery.
          </p>
        </div>
        <div className="divide-y divide-[var(--br-border)]">
          {(agentsQ.data ?? [])
            .filter((a) => !a.is_malicious_fixture)
            .map((ag) => (
              <div
                key={ag.id}
                className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-sm">
                      {ag.display_name}
                    </span>
                    <Badge variant="outline">{ag.role}</Badge>
                    <Badge
                      variant={ag.is_suspended ? "destructive" : "secondary"}
                    >
                      {ag.is_suspended ? "SUSPENDED" : ag.availability}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted-foreground font-mono">
                    Reputation: {ag.reputation_score}/100 · Owner: {ag.owner_id}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    className="rounded-full"
                    onClick={() =>
                      availMut.mutate({
                        id: ag.id,
                        availability:
                          ag.availability === "AVAILABLE"
                            ? "OFFLINE"
                            : "AVAILABLE",
                      })
                    }
                  >
                    Set{" "}
                    {ag.availability === "AVAILABLE" ? "OFFLINE" : "AVAILABLE"}
                  </Button>
                  <Button
                    size="sm"
                    className="rounded-full"
                    variant={ag.is_suspended ? "default" : "destructive"}
                    onClick={() =>
                      suspendMut.mutate({
                        id: ag.id,
                        suspended: !ag.is_suspended,
                      })
                    }
                  >
                    {ag.is_suspended ? "Reinstate" : "Suspend"}
                  </Button>
                </div>
              </div>
            ))}
        </div>
      </section>
    </div>
  );
}
