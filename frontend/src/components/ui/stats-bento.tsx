"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "motion/react";
import { ArrowUpRight, ShieldAlert } from "lucide-react";

export interface StatsBentoProps {
  verifiedAgents: number;
  verifiedCollaborations: number;
  totalTasks: number;
  securityEvents: number;
  llmProvider?: string;
  llmModel?: string;
}

const popSpring = {
  type: "spring" as const,
  stiffness: 380,
  damping: 26,
  mass: 0.85,
};

export function StatsBento({
  verifiedAgents,
  verifiedCollaborations,
  totalTasks,
  securityEvents,
  llmProvider,
  llmModel,
}: StatsBentoProps) {
  const reducedMotion = useReducedMotion();
  const verificationRate =
    totalTasks > 0
      ? Math.round((verifiedCollaborations / totalTasks) * 100)
      : 100;
  const bars = [25, 45, 38, 62, 54, 78, 68, 88, 80, 95, 100];

  const pop = (index: number) =>
    reducedMotion
      ? {}
      : {
          initial: { opacity: 0, y: 14 },
          animate: { opacity: 1, y: 0 },
          transition: { ...popSpring, delay: 0.06 + index * 0.07 },
        };

  return (
    <section className="w-full" aria-label="Network metrics overview">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-6 md:grid-rows-2">
        {/* Primary Stat Card */}
        <motion.div
          {...pop(0)}
          className="br-bento-primary relative flex flex-col justify-between overflow-hidden rounded-[24px] p-7 md:col-span-3 md:row-span-2 md:p-9"
        >
          <div className="br-bento-arc" aria-hidden="true" />
          <div
            className="pointer-events-none absolute inset-0 opacity-20"
            style={{
              backgroundImage:
                "repeating-linear-gradient(45deg, currentColor 0px, currentColor 1px, transparent 1px, transparent 10px)",
              WebkitMaskImage:
                "radial-gradient(ellipse 80% 50% at 100% 0%, #000 70%, transparent 110%)",
              maskImage:
                "radial-gradient(ellipse 80% 50% at 100% 0%, #000 70%, transparent 110%)",
            }}
          />
          <div className="relative z-10">
            <span className="mb-4 inline-block rounded-full bg-white/15 px-3 py-1 text-[10px] font-semibold uppercase tracking-widest text-white/85">
              Verified Collaborations
            </span>
            <h2 className="text-5xl font-bold tracking-tight text-white tabular-nums md:text-6xl">
              {verifiedCollaborations}
            </h2>
          </div>
          <div className="relative z-10 mt-6 space-y-3">
            <p className="max-w-xs text-sm text-white/80">
              Signed Proof of Collaboration receipts backed by {llmProvider ?? "live"} (
              {llmModel ?? "configured"}).
            </p>
            <div
              className="h-1 w-full overflow-hidden rounded-full bg-white/15"
              aria-hidden="true"
            >
              <div
                className="h-full rounded-full bg-gradient-to-r from-violet-400 to-purple-200 transition-all duration-500"
                style={{ width: `${Math.max(12, verificationRate)}%` }}
              />
            </div>
          </div>
        </motion.div>

        {/* Secondary Stat A: Verified Agents */}
        <motion.div
          {...pop(1)}
          className="br-glass-panel flex items-center justify-between p-6 md:col-span-3 md:p-7"
        >
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
              Verified Agents
            </p>
            <p className="text-3xl font-bold tracking-tight tabular-nums">
              {verifiedAgents}
            </p>
            <Link
              href="/agents"
              className="mt-1 inline-flex items-center gap-1 text-xs font-semibold text-[var(--br-accent)] hover:underline"
            >
              Inspect Passports <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="flex h-9 items-end gap-1" aria-hidden="true">
            {bars.map((h, i) => (
              <div
                key={i}
                className="w-1.5 rounded-full bg-[var(--br-accent)]/80"
                style={{ height: `${h}%` }}
              />
            ))}
          </div>
        </motion.div>

        {/* Tertiary Stat B: Total Tasks */}
        <motion.div
          {...pop(2)}
          className="br-glass-panel flex flex-col justify-center p-6 text-center md:col-span-1"
        >
          <p className="text-2xl font-bold tracking-tight tabular-nums">
            {totalTasks}
          </p>
          <p className="mt-1 text-[11px] font-semibold uppercase tracking-widest text-muted-foreground">
            Tasks
          </p>
        </motion.div>

        {/* Tertiary Stat C: Security Events */}
        <motion.div
          {...pop(3)}
          className="br-glass-panel flex items-center gap-4 p-6 md:col-span-2"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[var(--br-sub)] text-[var(--br-accent)] border border-[var(--br-line)]">
            <ShieldAlert className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-base font-bold leading-none tabular-nums">
              {securityEvents} Security Events
            </p>
            <Link
              href="/security"
              className="mt-1.5 inline-block text-xs font-semibold text-muted-foreground hover:text-[var(--br-accent)]"
            >
              Open Security Arena →
            </Link>
          </div>
        </motion.div>
      </div>
    </section>
  );
}

export default StatsBento;
