"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  Download,
  FileCheck2,
  ShieldAlert,
  Square,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { API_BASE, api } from "@/lib/api";

export default function TaskRoomPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [liveEvents, setLiveEvents] = useState<string[]>([]);
  const [tamperCheck, setTamperCheck] = useState<Record<string, unknown> | null>(null);

  const taskQ = useQuery({
    queryKey: ["task", id],
    queryFn: () => api.getTask(id),
    refetchInterval: (q) => {
      const st = q.state.data?.status;
      return st && ["COMPLETED", "FAILED", "CANCELLED"].includes(st) ? false : 1500;
    },
  });

  const receiptId = taskQ.data?.receipt_id;
  const receiptQ = useQuery({
    queryKey: ["receipt", receiptId],
    queryFn: () => api.getReceipt(receiptId!),
    enabled: Boolean(receiptId),
  });

  useEffect(() => {
    const es = new EventSource(`${API_BASE}/api/tasks/${id}/events`);
    es.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        setLiveEvents((prev) => [...prev.slice(-15), `${parsed.event_type}`]);
        qc.invalidateQueries({ queryKey: ["task", id] });
      } catch {
        // ignore keep-alive
      }
    };
    return () => es.close();
  }, [id, qc]);

  const cancelMut = useMutation({
    mutationFn: () => api.cancelTask(id, "Stopped by human operator from Collaboration Room"),
    onSuccess: (task) => {
      qc.invalidateQueries({ queryKey: ["task", id] });
      if (task.status === "CANCELLED") {
        toast.warning("Task stopped on backend (CANCELLED)");
      } else {
        toast.info(`Task status: ${task.status}`);
      }
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const verifyMut = useMutation({
    mutationFn: (tamper: boolean) =>
      api.verifyReceipt(
        receiptId!,
        tamper && receiptQ.data?.receipt_payload
          ? {
              ...(receiptQ.data.receipt_payload as Record<string, unknown>),
              verification_result: "TAMPERED_BY_TEST",
            }
          : undefined
      ),
    onSuccess: (res) => {
      setTamperCheck(res as unknown as Record<string, unknown>);
      if (res.valid) toast.success("Receipt signature & payload verified");
      else toast.error("Tampering detected!");
    },
  });

  if (taskQ.isLoading) return <Skeleton className="h-96 w-full" />;
  if (taskQ.isError || !taskQ.data) {
    return <div className="text-sm text-destructive">Task not found.</div>;
  }

  const t = taskQ.data;
  const isTerminal = ["COMPLETED", "FAILED", "CANCELLED"].includes(t.status);

  const exportReceipt = () => {
    if (!receiptQ.data) return;
    const blob = new Blob([JSON.stringify(receiptQ.data, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${receiptId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link href="/tasks" className={buttonVariants({ variant: "ghost", size: "sm" })}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          All Rooms
        </Link>

        {!isTerminal && (
          <Button
            variant="destructive"
            size="sm"
            onClick={() => cancelMut.mutate()}
            disabled={cancelMut.isPending}
          >
            <Square className="mr-2 h-4 w-4" />
            Stop Task
          </Button>
        )}
      </div>

      {/* Header */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <div>
              <div className="flex items-center gap-2">
                <CardTitle className="text-xl">{t.title}</CardTitle>
                <Badge
                  variant={
                    t.status === "COMPLETED"
                      ? "default"
                      : t.status === "CANCELLED" || t.status === "FAILED"
                        ? "destructive"
                        : "secondary"
                  }
                >
                  {t.status}
                </Badge>
              </div>
              <CardDescription className="mt-1">
                Task ID: <code>{t.id}</code> · Dataset: <code>{t.dataset_name}</code> · Mode:{" "}
                <code>{t.execution_mode}</code>
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">{t.description}</p>
          {t.cancellation_reason && (
            <div className="text-xs text-destructive font-medium">
              Cancelled: {t.cancellation_reason}
            </div>
          )}
          {liveEvents.length > 0 && (
            <div className="flex flex-wrap gap-1.5 text-[11px] text-muted-foreground">
              <span>SSE Stream:</span>
              {liveEvents.map((e, i) => (
                <Badge key={i} variant="outline" className="text-[10px]">
                  {e}
                </Badge>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Discovered Team */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Automatic Discovery & Team</CardTitle>
          <CardDescription>
            Partners discovered dynamically by capability, identity, permissions, and owner separation.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-3">
          {t.participants.map((p) => (
            <div key={`${p.agent_id}-${p.role}`} className="rounded-lg border p-3 space-y-1">
              <div className="flex items-center justify-between">
                <Link href={`/agents/${p.agent_id}`} className="font-medium text-sm hover:underline">
                  {p.display_name}
                </Link>
                <Badge variant="outline">{p.role}</Badge>
              </div>
              <div className="text-xs text-muted-foreground">
                Score: {p.matching_score.toFixed(3)}
              </div>
              <p className="text-[11px] text-muted-foreground">{p.selection_reason}</p>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Signed Agent Messages */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Signed Agent-to-Agent Messages</CardTitle>
          <CardDescription>
            Every message is Ed25519 signed, nonce-checked, and verified server-side.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {t.messages.map((m) => (
            <div key={m.id} className="rounded-lg border p-3 space-y-1.5">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2 text-xs font-medium">
                  <code>{m.sender_id}</code> → <code>{m.recipient_id}</code>
                  <Badge variant="secondary">{m.message_type}</Badge>
                </div>
                <Badge variant={m.signature_valid ? "default" : "destructive"}>
                  {m.signature_valid ? "Ed25519 Verified" : "Invalid Signature"}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">{m.action_reason}</p>
              <pre className="text-[11px] bg-muted/50 p-2 rounded overflow-x-auto">
                {JSON.stringify(m.payload, null, 2)}
              </pre>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Independent Verification */}
      {t.verification && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              {t.verification.passed ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
              ) : (
                <XCircle className="h-4 w-4 text-destructive" />
              )}
              Independent Verification ({t.verification.verifier_agent_id})
            </CardTitle>
            <CardDescription>{t.verification.notes}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="text-xs">
              Discrepancies found: <strong>{t.verification.discrepancies_found.length}</strong>
            </div>
            {t.verification.discrepancies_found.length > 0 && (
              <pre className="text-[11px] bg-muted/50 p-3 rounded overflow-x-auto">
                {JSON.stringify(t.verification.discrepancies_found, null, 2)}
              </pre>
            )}
          </CardContent>
        </Card>
      )}

      {/* Proof of Collaboration Receipt */}
      {receiptId && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <FileCheck2 className="h-4 w-4 text-primary" />
              Proof of Collaboration Receipt
            </CardTitle>
            <CardDescription>
              Signed provenance receipt binding task inputs, outputs, verification, and reputation events.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => verifyMut.mutate(false)}>
                Verify Authentic Receipt
              </Button>
              <Button size="sm" variant="outline" onClick={() => verifyMut.mutate(true)}>
                <ShieldAlert className="mr-2 h-4 w-4" />
                Simulate Tamper Check
              </Button>
              <Button size="sm" variant="secondary" onClick={exportReceipt}>
                <Download className="mr-2 h-4 w-4" />
                Export JSON
              </Button>
            </div>
            {tamperCheck && (
              <pre className="text-[11px] bg-muted/50 p-3 rounded overflow-x-auto">
                {JSON.stringify(tamperCheck, null, 2)}
              </pre>
            )}
            {receiptQ.data && (
              <pre className="text-[11px] bg-muted/50 p-3 rounded overflow-x-auto max-h-64">
                {JSON.stringify(receiptQ.data, null, 2)}
              </pre>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
