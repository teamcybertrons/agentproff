"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Background,
  Controls,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useMemo } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";

export default function NetworkGraphPage() {
  const netQ = useQuery({
    queryKey: ["network-graph"],
    queryFn: () => api.getNetwork(),
    refetchInterval: 5000,
  });

  const { nodes, edges } = useMemo(() => {
    const rawNodes = netQ.data?.nodes ?? [];
    const rawEdges = netQ.data?.edges ?? [];
    const rfNodes: Node[] = rawNodes.map((n, idx) => ({
      id: n.id,
      position: {
        x: 120 + (idx % 3) * 260,
        y: 80 + Math.floor(idx / 3) * 180,
      },
      data: {
        label: `${n.display_name} (${n.role}) · ${n.reputation_score}/100`,
      },
      style: {
        borderRadius: 12,
        padding: 12,
        border: n.is_suspended ? "1px solid #ef4444" : "1px solid #3b82f6",
        background: "var(--card)",
        color: "var(--foreground)",
        fontSize: 12,
        fontWeight: 500,
      },
    }));
    const rfEdges: Edge[] = rawEdges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: `${e.successful_count} verified`,
      animated: true,
    }));
    return { nodes: rfNodes, edges: rfEdges };
  }, [netQ.data]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Agent Network Graph</h1>
        <p className="text-sm text-muted-foreground">
          Live visualization of verified agents and actual collaboration relationships (no synthetic edges).
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Collaboration Topology</CardTitle>
          <CardDescription>
            Edges appear only after agents complete verified tasks together.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {netQ.isLoading ? (
            <Skeleton className="h-[460px] w-full" />
          ) : (
            <div className="h-[460px] w-full rounded-lg border overflow-hidden">
              <ReactFlow nodes={nodes} edges={edges} fitView>
                <Background />
                <Controls />
              </ReactFlow>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
