"use client";

import { motion } from "motion/react";
import { cn } from "@/lib/utils";

// Precomputed vector stroke path for "AgentProof" wordmark (zero external font CDN dependency)
const AGENTPROOF_STROKE_PATH =
  "M 18 76 L 34 22 L 50 76 M 23 58 L 45 58 " +
  "M 84 44 C 76 34 62 38 62 56 C 62 74 76 78 84 68 L 84 44 L 84 84 C 84 94 70 96 64 90 " +
  "M 98 58 L 122 58 C 122 42 110 38 102 44 C 96 50 96 74 108 76 C 116 76 120 72 122 68 " +
  "M 134 76 L 134 42 M 134 52 C 138 40 156 40 156 54 L 156 76 " +
  "M 174 26 L 174 68 C 174 76 180 78 186 74 M 166 42 L 184 42 " +
  "M 200 76 L 200 24 L 222 24 C 236 24 236 52 222 52 L 200 52 " +
  "M 244 76 L 244 42 M 244 54 C 248 42 258 40 264 44 " +
  "M 284 40 C 270 40 268 76 284 76 C 300 76 298 40 284 40 " +
  "M 322 40 C 308 40 306 76 322 76 C 338 76 336 40 322 40 " +
  "M 366 26 C 356 22 350 28 350 40 L 350 76 M 342 44 L 360 44";

interface HandwritingSvgProps {
  path?: string;
  text?: string;
  className?: string;
  strokeClassName?: string;
  duration?: number;
  delay?: number;
  strokeWidth?: number;
  width?: number;
  height?: number;
  ease?: "linear" | "easeIn" | "easeOut" | "easeInOut";
  onComplete?: () => void;
}

export function HandwritingSvg({
  path = AGENTPROOF_STROKE_PATH,
  className,
  strokeClassName,
  duration = 1.8,
  delay = 0.15,
  strokeWidth = 2.4,
  width = 385,
  height = 104,
  ease = "easeInOut",
  onComplete,
}: HandwritingSvgProps) {
  return (
    <svg
      data-handwriting-svg="true"
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className={cn("text-[var(--br-ink)]", className)}
      aria-hidden={true}
    >
      <title>AgentProof Wordmark</title>
      <motion.path
        d={path}
        fill="none"
        stroke="currentColor"
        strokeWidth={strokeWidth}
        strokeLinecap="round"
        strokeLinejoin="round"
        className={strokeClassName}
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ delay, duration, ease }}
        onAnimationComplete={onComplete}
      />
    </svg>
  );
}

export default HandwritingSvg;
