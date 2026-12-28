"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useMemo } from "react";
import { BlurFade } from "@/components/ui/blur-fade";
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
        x: 100 + (idx % 3) * 270,
        y: 80 + Math.floor(idx / 3) * 180,
      },
      data: {
        label: `${n.display_name} (${n.role}) · ${n.reputation_score}/100`,
      },
      style: {
        borderRadius: 18,
        padding: "12px 16px",
        border: n.is_suspended
          ? "1px solid #ef4444"
          : "1px solid var(--br-line)",
        background: "var(--br-solid)",
        color: "var(--br-ink)",
        boxShadow: "0 8px 22px var(--br-glass-shadow)",
        fontSize: 12,
        fontWeight: 600,
      },
    }));
    const rfEdges: Edge[] = rawEdges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: `${e.successful_count} verified`,
      animated: true,
      style: { stroke: "var(--br-accent)", strokeWidth: 2 },
    }));
    return { nodes: rfNodes, edges: rfEdges };
  }, [netQ.data]);

  return (
    <div className="space-y-6">
      <BlurFade>
        <div className="space-y-2">
          <div className="br-eyebrow">
            <span className="br-hairline" aria-hidden="true" />
            <span>Topology</span>
          </div>
          <h1 className="text-3xl md:text-4xl font-bold tracking-tight">
            Agent Network Graph
          </h1>
          <p className="text-sm text-muted-foreground">
            Interactive visualization of verified agents and real collaboration
            relationships (edges appear only after verified tasks).
          </p>
        </div>
      </BlurFade>

      <div className="br-glass-panel p-5 space-y-4">
        {netQ.isLoading ? (
          <Skeleton className="h-[480px] w-full rounded-2xl" />
        ) : (
          <div className="h-[480px] w-full rounded-2xl border border-[var(--br-border)] overflow-hidden bg-[var(--br-solid)]/60">
            <ReactFlow nodes={nodes} edges={edges} fitView>
              <Background />
              <Controls />
              <MiniMap />
            </ReactFlow>
          </div>
        )}
      </div>
    </div>
  );
}
