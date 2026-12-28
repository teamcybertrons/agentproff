"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldOff, Sliders, Square } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
        suspended ? "Suspended by human operator" : "Reinstated by human operator"
      ),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agents"] });
      toast.success("Agent status updated");
    },
  });

  const availMut = useMutation({
    mutationFn: ({ id, availability }: { id: string; availability: "AVAILABLE" | "OFFLINE" }) =>
      api.setAvailability(id, availability),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agents"] });
      toast.success("Availability updated");
    },
  });

  const cancelMut = useMutation({
    mutationFn: (taskId: string) => api.cancelTask(taskId, "Emergency stop from Control Center"),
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
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Human Control Center</h1>
        <p className="text-sm text-muted-foreground">
          Monitor active tasks, enforce emergency stops, and manage agent availability and suspension.
        </p>
      </div>

      {/* Active Tasks */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <Sliders className="h-4 w-4 text-primary" />
            Running Tasks ({activeTasks.length})
          </CardTitle>
          <CardDescription>
            Stopping a task cancels backend execution, persists CANCELLED state, and blocks rewards.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {activeTasks.length === 0 ? (
            <p className="text-sm text-muted-foreground">No tasks currently running.</p>
          ) : (
            <div className="divide-y divide-border/60">
              {activeTasks.map((t) => (
                <div key={t.id} className="py-3 flex items-center justify-between gap-4">
                  <div>
                    <div className="font-medium text-sm">{t.title}</div>
                    <div className="text-xs text-muted-foreground">
                      {t.id} · Status: {t.status}
                    </div>
                  </div>
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={() => cancelMut.mutate(t.id)}
                  >
                    <Square className="mr-2 h-4 w-4" />
                    Emergency Stop
                  </Button>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Agent Governance */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base flex items-center gap-2">
            <ShieldOff className="h-4 w-4 text-amber-500" />
            Agent Governance
          </CardTitle>
          <CardDescription>
            Suspend compromised agents or toggle availability for automatic discovery.
          </CardDescription>
        </CardHeader>
        <CardContent className="divide-y divide-border/60">
          {(agentsQ.data ?? [])
            .filter((a) => !a.is_malicious_fixture)
            .map((ag) => (
              <div
                key={ag.id}
                className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm">{ag.display_name}</span>
                    <Badge variant="outline">{ag.role}</Badge>
                    <Badge variant={ag.is_suspended ? "destructive" : "secondary"}>
                      {ag.is_suspended ? "SUSPENDED" : ag.availability}
                    </Badge>
                  </div>
                  <div className="text-xs text-muted-foreground">
                    Reputation: {ag.reputation_score}/100 · Owner: {ag.owner_id}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      availMut.mutate({
                        id: ag.id,
                        availability: ag.availability === "AVAILABLE" ? "OFFLINE" : "AVAILABLE",
                      })
                    }
                  >
                    Set {ag.availability === "AVAILABLE" ? "OFFLINE" : "AVAILABLE"}
                  </Button>
                  <Button
                    size="sm"
                    variant={ag.is_suspended ? "default" : "destructive"}
                    onClick={() =>
                      suspendMut.mutate({ id: ag.id, suspended: !ag.is_suspended })
                    }
                  >
                    {ag.is_suspended ? "Reinstate" : "Suspend"}
                  </Button>
                </div>
              </div>
            ))}
        </CardContent>
      </Card>
    </div>
  );
}
