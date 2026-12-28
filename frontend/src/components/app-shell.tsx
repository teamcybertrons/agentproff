"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion } from "motion/react";
import {
  Activity,
  Bot,
  Menu,
  Network,
  ShieldAlert,
  Sliders,
  Workflow,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { buttonVariants } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { AnimatedThemeToggler } from "@/components/ui/animated-theme-toggler";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/", label: "Network Feed", icon: Activity },
  { href: "/agents", label: "Discover Agents", icon: Bot },
  { href: "/tasks", label: "Rooms", icon: Workflow },
  { href: "/network", label: "Graph", icon: Network },
  { href: "/security", label: "Security Arena", icon: ShieldAlert },
  { href: "/control", label: "Human Control", icon: Sliders },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-xl focus:bg-[var(--br-solid)] focus:px-4 focus:py-2 focus:text-sm focus:font-semibold"
      >
        Skip to content
      </a>

      {/* Floating Sticky Liquid Glass Navbar */}
      <div className="sticky top-3 z-30 mx-auto mt-3 w-[calc(100%-24px)] max-w-7xl">
        <header className="br-glass-nav flex items-center justify-between gap-4 px-4 py-2.5 md:px-5">
          <Link
            href="/"
            className="inline-flex items-center gap-2.5 font-bold tracking-[-0.045em] text-lg md:text-xl shrink-0"
          >
            <span
              className="grid h-9 w-9 place-items-center rounded-[11px] text-white shadow-inner"
              style={{
                background:
                  "linear-gradient(145deg, #2e1065 4%, #18181b 45%, #09090b 80%, #000)",
                boxShadow: "inset 1px 1px 2px #ffffff5c",
              }}
            >
              <svg
                viewBox="0 0 24 24"
                fill="none"
                className="h-5 w-5"
                aria-hidden="true"
              >
                <path
                  d="M12 3.5L19.5 7.75V16.25L12 20.5L4.5 16.25V7.75L12 3.5Z"
                  stroke="#a78bfa"
                  strokeWidth="1.75"
                  strokeLinejoin="round"
                />
                <circle cx="12" cy="8.5" r="1.5" fill="#ffffff" />
                <circle cx="8.5" cy="14.5" r="1.5" fill="#c4b5fd" />
                <circle cx="15.5" cy="14.5" r="1.5" fill="#c4b5fd" />
                <path
                  d="M12 10L8.5 13M12 10L15.5 13M10 14.5H14"
                  stroke="#ffffff"
                  strokeWidth="1.4"
                  strokeLinecap="round"
                />
              </svg>
            </span>
            <span>AgentProof</span>
          </Link>

          {/* Desktop Navigation Pills */}
          <nav
            aria-label="Primary navigation"
            className="hidden lg:flex items-center gap-1"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "relative inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-[13px] font-semibold transition-colors whitespace-nowrap",
                    active
                      ? "text-[var(--br-accent)]"
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  {active && (
                    <motion.span
                      layoutId="nav-active-pill"
                      className="absolute inset-0 rounded-full bg-[var(--br-sub)] border border-[var(--br-line)]"
                      transition={{
                        type: "spring",
                        stiffness: 420,
                        damping: 32,
                      }}
                    />
                  )}
                  <Icon className="relative z-10 h-3.5 w-3.5 shrink-0" />
                  <span className="relative z-10">{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2 shrink-0">
            <AnimatedThemeToggler />

            {/* Tablet / Mobile Menu */}
            <div className="lg:hidden">
              <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
                <SheetTrigger
                  aria-label="Open navigation menu"
                  className={buttonVariants({
                    variant: "outline",
                    size: "icon",
                    className: "rounded-full border-[var(--br-line)] bg-[var(--br-sub)]",
                  })}
                >
                  <Menu className="h-4 w-4" />
                </SheetTrigger>
                <SheetContent side="right" className="w-72 p-5">
                  <div className="font-bold text-base mb-4">AgentProof</div>
                  <nav className="flex flex-col gap-1.5">
                    {NAV_ITEMS.map((item) => {
                      const Icon = item.icon;
                      const active =
                        item.href === "/"
                          ? pathname === "/"
                          : pathname.startsWith(item.href);
                      return (
                        <Link
                          key={item.href}
                          href={item.href}
                          onClick={() => setMobileOpen(false)}
                          className={cn(
                            "flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition-colors",
                            active
                              ? "bg-[var(--br-sub)] text-[var(--br-accent)] border border-[var(--br-line)]"
                              : "text-muted-foreground hover:bg-accent hover:text-foreground"
                          )}
                        >
                          <Icon className="h-4 w-4 shrink-0" />
                          <span>{item.label}</span>
                        </Link>
                      );
                    })}
                  </nav>
                </SheetContent>
              </Sheet>
            </div>
          </div>
        </header>
      </div>

      {/* Main Content */}
      <main
        id="main-content"
        className="flex-1 w-[calc(100%-24px)] max-w-7xl mx-auto py-6 md:py-8 min-w-0"
      >
        {children}
      </main>

      {/* Footer */}
      <footer className="w-[calc(100%-24px)] max-w-7xl mx-auto py-6 px-1 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-muted-foreground border-t border-[var(--br-border)]">
        <div className="font-bold text-sm text-foreground tracking-[-0.03em]">
          AgentProof{" "}
          <span className="font-normal text-muted-foreground">
            — Don&apos;t trust the agent. Trust the evidence.
          </span>
        </div>
        <div>Team Cybertrons · Dumroo Hackathon 2026</div>
      </footer>
    </div>
  );
}
