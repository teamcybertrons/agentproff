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
import { BlurFade } from "@/components/ui/blur-fade";
import { Button } from "@/components/ui/button";
import { MetaballLoader } from "@/components/ui/metaball-loader";
import { Skeleton } from "@/components/ui/skeleton";
import { API_BASE, api } from "@/lib/api";
import { formatAgentLabel, formatEventLabel } from "@/lib/format";

export default function TaskRoomPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [liveEvents, setLiveEvents] = useState<string[]>([]);
  const [tamperCheck, setTamperCheck] = useState<Record<string, unknown> | null>(
    null
  );

  const taskQ = useQuery({
    queryKey: ["task", id],
    queryFn: () => api.getTask(id),
    refetchInterval: (q) => {
      const st = q.state.data?.status;
      return st && ["COMPLETED", "FAILED", "CANCELLED"].includes(st)
        ? false
        : 1500;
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
    mutationFn: () =>
      api.cancelTask(id, "Stopped by human operator from Collaboration Room"),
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

  if (taskQ.isLoading) return <Skeleton className="h-96 w-full rounded-[24px]" />;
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
        <Link
          href="/tasks"
          className="inline-flex items-center gap-2 rounded-full border border-[var(--br-line)] bg-[var(--br-sub)] px-4 py-2 text-xs font-semibold hover:border-[var(--br-accent)]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          All Rooms
        </Link>

        {!isTerminal && (
          <Button
            variant="destructive"
            size="sm"
            className="rounded-full px-4"
            onClick={() => cancelMut.mutate()}
            disabled={cancelMut.isPending}
          >
            <Square className="mr-2 h-3.5 w-3.5" />
            Stop Task
          </Button>
        )}
      </div>

      {/* Header */}
      <BlurFade>
        <section className="br-glass-panel p-6 space-y-3">
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div>
              <div className="flex items-center gap-2.5 flex-wrap">
                <h1 className="text-2xl font-bold tracking-tight">{t.title}</h1>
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
              <p className="text-xs text-muted-foreground mt-1.5">
                Task ID: <code className="font-mono">{t.id}</code> · Dataset:{" "}
                <code className="font-mono">{t.dataset_name}</code> · Mode:{" "}
                <code className="font-mono">{t.execution_mode}</code>
              </p>
            </div>
            {!isTerminal && (
              <div className="flex items-center gap-2.5 text-xs text-[var(--br-accent)] font-semibold">
                <MetaballLoader
                  size={44}
                  className="text-[var(--br-accent)]"
                  label="Collaboration in progress"
                />
                <span>Live execution…</span>
              </div>
            )}
          </div>

          <p className="text-sm text-muted-foreground">{t.description}</p>
          {t.failure_reason && (
            <div className="br-glass-inset p-3 text-xs text-destructive font-medium">
              Failure: {t.failure_reason}
            </div>
          )}
          {t.cancellation_reason && (
            <div className="br-glass-inset p-3 text-xs text-destructive font-medium">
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
        </section>
      </BlurFade>

      {/* Discovered Team */}
      <section className="br-glass-panel p-6 space-y-4">
        <div>
          <h2 className="text-base font-bold">Automatic Discovery & Team</h2>
          <p className="text-xs text-muted-foreground">
            Partners discovered dynamically by capability, identity,
            permissions, and owner separation.
          </p>
        </div>
        <div className="grid gap-3 md:grid-cols-3">
          {t.participants.map((p) => (
            <div
              key={`${p.agent_id}-${p.role}`}
              className="br-glass-inset p-4 space-y-1.5"
            >
              <div className="flex items-center justify-between">
                <Link
                  href={`/agents/${p.agent_id}`}
                  className="font-semibold text-sm hover:text-[var(--br-accent)] hover:underline"
                >
                  {p.display_name}
                </Link>
                <Badge variant="outline">{p.role}</Badge>
              </div>
              <div className="text-xs text-muted-foreground font-mono">
                Score: {p.matching_score.toFixed(3)}
              </div>
              <p className="text-[11px] text-muted-foreground">
                {p.selection_reason}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Signed Agent Messages */}
      <section className="br-glass-panel p-6 space-y-4">
        <div>
          <h2 className="text-base font-bold">Signed Agent-to-Agent Messages</h2>
          <p className="text-xs text-muted-foreground">
            Every message is Ed25519 signed, nonce-checked, and verified
            server-side.
          </p>
        </div>
        <div className="space-y-3">
          {t.messages.map((m) => (
            <div key={m.id} className="br-glass-inset p-4 space-y-2.5">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2 text-xs font-semibold">
                  <span>{formatAgentLabel(m.sender_id)}</span>
                  <span className="text-muted-foreground">→</span>
                  <span>{formatAgentLabel(m.recipient_id)}</span>
                  <Badge variant="secondary">{formatEventLabel(m.message_type)}</Badge>
                </div>
                <Badge variant={m.signature_valid ? "default" : "destructive"}>
                  {m.signature_valid ? "Ed25519 Verified" : "Invalid Signature"}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground leading-relaxed">{m.action_reason}</p>
              <details className="text-xs">
                <summary className="cursor-pointer font-semibold text-[var(--br-accent)] select-none">
                  View Signed Payload
                </summary>
                <pre className="mt-2 text-[11px] bg-[var(--br-solid)] p-3 rounded-xl border border-[var(--br-border)] overflow-x-auto">
                  {JSON.stringify(m.payload, null, 2)}
                </pre>
              </details>
            </div>
          ))}
        </div>
      </section>

      {/* Independent Verification */}
      {t.verification && (
        <section className="br-glass-panel p-6 space-y-3">
          <h2 className="text-base font-bold flex items-center gap-2">
            {t.verification.passed ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            ) : (
              <XCircle className="h-4 w-4 text-destructive" />
            )}
            Independent Verification ({t.verification.verifier_agent_id})
          </h2>
          <p className="text-xs text-muted-foreground">{t.verification.notes}</p>
          <div className="text-xs">
            Discrepancies found:{" "}
            <strong>{t.verification.discrepancies_found.length}</strong>
          </div>
          {t.verification.discrepancies_found.length > 0 && (
            <pre className="text-[11px] font-mono bg-[var(--br-solid)] p-3 rounded-xl border border-[var(--br-border)] overflow-x-auto">
              {JSON.stringify(t.verification.discrepancies_found, null, 2)}
            </pre>
          )}
        </section>
      )}

      {/* Proof of Collaboration Receipt */}
      {receiptId && (
        <section className="br-glass-panel p-6 space-y-4">
          <div>
            <h2 className="text-base font-bold flex items-center gap-2">
              <FileCheck2 className="h-4 w-4 text-[var(--br-accent)]" />
              Proof of Collaboration Receipt
            </h2>
            <p className="text-xs text-muted-foreground">
              Signed provenance receipt binding task inputs, outputs,
              verification, and reputation events.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              className="br-btn-primary rounded-full"
              onClick={() => verifyMut.mutate(false)}
            >
              Verify Authentic Receipt
            </Button>
            <Button
              size="sm"
              variant="outline"
              className="rounded-full"
              onClick={() => verifyMut.mutate(true)}
            >
              <ShieldAlert className="mr-2 h-4 w-4" />
              Simulate Tamper Check
            </Button>
            <Button
              size="sm"
              variant="secondary"
              className="rounded-full"
              onClick={exportReceipt}
            >
              <Download className="mr-2 h-4 w-4" />
              Export JSON
            </Button>
          </div>
          {tamperCheck && (
            <pre className="text-[11px] font-mono bg-[var(--br-solid)] p-3 rounded-xl border border-[var(--br-border)] overflow-x-auto">
              {JSON.stringify(tamperCheck, null, 2)}
            </pre>
          )}
          {receiptQ.data && (
            <details className="text-xs">
              <summary className="cursor-pointer font-semibold text-[var(--br-accent)] select-none">
                View Raw Signed Receipt JSON
              </summary>
              <pre className="mt-2 text-[11px] bg-[var(--br-solid)] p-3 rounded-xl border border-[var(--br-border)] overflow-x-auto max-h-64">
                {JSON.stringify(receiptQ.data, null, 2)}
              </pre>
            </details>
          )}
        </section>
      )}
    </div>
  );
}
