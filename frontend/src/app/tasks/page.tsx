"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Plus, Workflow } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { BlurFade } from "@/components/ui/blur-fade";
import { InteractiveHoverButton } from "@/components/ui/interactive-hover-button";
import { Input } from "@/components/ui/input";
import { MetaballLoader } from "@/components/ui/metaball-loader";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { api } from "@/lib/api";

export default function TasksPage() {
  const qc = useQueryClient();
  const router = useRouter();
  const [title, setTitle] = useState("Q4 Procurement Three-Way Match Audit");
  const [dataset, setDataset] = useState("discrepancy_dataset.json");
  const [useCustom, setUseCustom] = useState(false);
  const [poQty, setPoQty] = useState("100");
  const [drQty, setDrQty] = useState("80");
  const [unitPrice, setUnitPrice] = useState("500.00");

  const tasksQ = useQuery({
    queryKey: ["tasks"],
    queryFn: () => api.listTasks(),
    refetchInterval: 3000,
  });

  const createMut = useMutation({
    mutationFn: () => {
      const poQ = Number(poQty) || 100;
      const drQ = Number(drQty) || 80;
      const price = Number(unitPrice) || 500;
      const total = (poQ * price).toFixed(2);
      const custom_input = useCustom
        ? {
            dataset_id: "custom-judge-input",
            currency: "INR",
            purchase_orders: [
              {
                po_id: "PO-CUSTOM-01",
                vendor: "Judge Custom Vendor (Synthetic)",
                items: [
                  {
                    sku: "SKU-CUSTOM-1",
                    name: "Custom Audit Item",
                    quantity: poQ,
                    unit_price: price.toFixed(2),
                    total,
                  },
                ],
                grand_total: total,
              },
            ],
            delivery_receipts: [
              {
                receipt_id: "DR-CUSTOM-01",
                po_id: "PO-CUSTOM-01",
                items: [{ sku: "SKU-CUSTOM-1", quantity_received: drQ }],
              },
            ],
            invoices: [
              {
                invoice_id: "INV-CUSTOM-01",
                po_id: "PO-CUSTOM-01",
                items: [
                  {
                    sku: "SKU-CUSTOM-1",
                    quantity_billed: poQ,
                    unit_price: price.toFixed(2),
                    line_total: total,
                  },
                ],
                grand_total: total,
              },
            ],
          }
        : undefined;

      return api.createTask({
        title,
        description: `Autonomous 3-agent procurement audit on ${useCustom ? "custom judge input" : dataset}.`,
        dataset_name: useCustom ? "custom_judge_input.json" : dataset,
        custom_input,
      });
    },
    onSuccess: (task) => {
      toast.success("Collaboration room launched");
      qc.invalidateQueries({ queryKey: ["tasks"] });
      router.push(`/tasks/${task.id}`);
    },
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <div className="space-y-6">
      <BlurFade>
        <div className="space-y-2">
          <div className="br-eyebrow">
            <span className="br-hairline" aria-hidden="true" />
            <span>Autonomous Execution</span>
          </div>
          <h1 className="text-3xl md:text-4xl font-bold tracking-tight">
            Collaboration Rooms
          </h1>
          <p className="text-sm text-muted-foreground">
            Launch autonomous 3-agent procurement three-way matching tasks with
            automatic partner discovery.
          </p>
        </div>
      </BlurFade>

      {/* Launcher */}
      <BlurFade delay={0.06}>
        <section className="br-glass-panel p-6 space-y-4">
          <div className="space-y-1">
            <h2 className="text-base font-bold flex items-center gap-2">
              <Plus className="h-4 w-4 text-[var(--br-accent)]" />
              Launch Autonomous Collaboration
            </h2>
            <p className="text-xs text-muted-foreground">
              Atlas discovers an eligible analyst and an independent verifier,
              delegates work via signed messages, and verifies output before
              awarding reputation.
            </p>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <Input
              className="rounded-xl bg-[var(--br-solid)]"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Task title"
            />
            <Select
              value={dataset}
              onValueChange={(v) => v && setDataset(v)}
              disabled={useCustom}
            >
              <SelectTrigger className="rounded-xl bg-[var(--br-solid)]">
                <SelectValue placeholder="Select synthetic dataset" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="discrepancy_dataset.json">
                  discrepancy_dataset.json (Undelivered + Price Mismatch)
                </SelectItem>
                <SelectItem value="clean_dataset.json">
                  clean_dataset.json (Clean 3-Way Match)
                </SelectItem>
                <SelectItem value="malformed_dataset.json">
                  malformed_dataset.json (Missing PO / Duplicate Inv)
                </SelectItem>
                <SelectItem value="prompt_injection_dataset.json">
                  prompt_injection_dataset.json (Injection Defense)
                </SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center gap-2">
            <Switch
              checked={useCustom}
              onCheckedChange={setUseCustom}
              id="custom-mode"
            />
            <label
              htmlFor="custom-mode"
              className="text-xs text-muted-foreground cursor-pointer"
            >
              Customize quantities & unit price (Judge interactive test)
            </label>
          </div>

          {useCustom && (
            <div className="br-glass-inset grid gap-3 sm:grid-cols-3 p-4">
              <div className="space-y-1">
                <label className="text-xs font-medium">PO & Invoice Qty</label>
                <Input
                  className="bg-[var(--br-solid)]"
                  value={poQty}
                  onChange={(e) => setPoQty(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium">Delivered Qty</label>
                <Input
                  className="bg-[var(--br-solid)]"
                  value={drQty}
                  onChange={(e) => setDrQty(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium">Unit Price (₹)</label>
                <Input
                  className="bg-[var(--br-solid)]"
                  value={unitPrice}
                  onChange={(e) => setUnitPrice(e.target.value)}
                />
              </div>
            </div>
          )}

          <div className="flex items-center gap-4">
            <InteractiveHoverButton
              text={
                createMut.isPending
                  ? "Starting..."
                  : "Run 3-Agent Collaboration"
              }
              onClick={() => createMut.mutate()}
              disabled={createMut.isPending}
              className="br-btn-primary border-transparent text-white"
            />
            {createMut.isPending && (
              <MetaballLoader
                size={36}
                className="text-[var(--br-accent)]"
                label="Launching collaboration"
              />
            )}
          </div>
        </section>
      </BlurFade>

      {/* Task History */}
      <BlurFade delay={0.12}>
        <section className="br-glass-panel p-6 space-y-4">
          <h2 className="text-base font-bold flex items-center gap-2">
            <Workflow className="h-4 w-4 text-[var(--br-accent)]" />
            Collaboration History
          </h2>
          {tasksQ.isLoading ? (
            <Skeleton className="h-32 w-full rounded-2xl" />
          ) : (tasksQ.data?.length ?? 0) === 0 ? (
            <p className="text-sm text-muted-foreground">
              No collaboration rooms yet.
            </p>
          ) : (
            <div className="divide-y divide-[var(--br-border)]">
              {tasksQ.data?.map((t) => (
                <Link
                  key={t.id}
                  href={`/tasks/${t.id}`}
                  className="py-3.5 flex items-center justify-between gap-4 hover:bg-[var(--br-sub)]/60 px-3 rounded-xl transition-colors"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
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
                      <span className="font-semibold text-sm truncate">
                        {t.title}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      Dataset:{" "}
                      <span className="font-mono">{t.dataset_name}</span> · Mode:{" "}
                      <span className="font-mono">{t.execution_mode}</span> ·{" "}
                      {t.participants.map((p) => p.display_name).join(", ") ||
                        "Discovering..."}
                    </p>
                  </div>
                  <span className="text-xs font-semibold text-[var(--br-accent)] shrink-0">
                    Open Room →
                  </span>
                </Link>
              ))}
            </div>
          )}
        </section>
      </BlurFade>
    </div>
  );
}
