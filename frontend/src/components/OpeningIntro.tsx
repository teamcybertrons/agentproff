"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { AnimatePresence, motion } from "motion/react";
import { HandwritingSvg } from "./ui/handwriting-svg";

const SESSION_KEY = "agentproof-intro-seen";

export function OpeningIntro({ children }: { children: ReactNode }) {
  const [showing, setShowing] = useState(false);
  const [done, setDone] = useState(true);
  const completeTimer = useRef<number | null>(null);

  const finish = useCallback(() => {
    try {
      sessionStorage.setItem(SESSION_KEY, "1");
    } catch {
      // ignore storage errors
    }
    setShowing(false);
  }, []);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    try {
      if (sessionStorage.getItem(SESSION_KEY) === "1") {
        return;
      }
    } catch {
      // continue
    }

    const raf = window.requestAnimationFrame(() => {
      setDone(false);
      setShowing(true);
    });
    const fallback = window.setTimeout(finish, 2600);
    function skip(event: KeyboardEvent) {
      if (event.key === "Escape") finish();
    }
    window.addEventListener("keydown", skip);
    return () => {
      window.cancelAnimationFrame(raf);
      window.clearTimeout(fallback);
      if (completeTimer.current !== null)
        window.clearTimeout(completeTimer.current);
      window.removeEventListener("keydown", skip);
    };
  }, [finish]);

  return (
    <>
      {children}
      {!done && (
        <AnimatePresence onExitComplete={() => setDone(true)}>
          {showing && (
            <motion.div
              key="opening"
              className="opening-intro"
              role="status"
              aria-label="Opening AgentProof"
              initial={{ opacity: 1 }}
              exit={{
                opacity: 0,
                filter: "blur(8px)",
                transition: { duration: 0.42, ease: [0.22, 1, 0.36, 1] },
              }}
              style={{ pointerEvents: showing ? "auto" : "none" }}
            >
              <div className="opening-intro-content" aria-hidden="true">
                <HandwritingSvg
                  width={385}
                  height={104}
                  strokeWidth={2.4}
                  delay={0.12}
                  duration={1.7}
                  className="h-auto w-[min(86vw,385px)]"
                  onComplete={() => {
                    if (completeTimer.current !== null)
                      window.clearTimeout(completeTimer.current);
                    completeTimer.current = window.setTimeout(finish, 180);
                  }}
                />
                <p>Team Cybertrons</p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      )}
    </>
  );
}
