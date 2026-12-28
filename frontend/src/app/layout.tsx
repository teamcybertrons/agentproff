import type { Metadata } from "next";
import { Suspense } from "react";
import "@fontsource-variable/manrope";
import "./globals.css";
import { AppShell } from "@/components/app-shell";
import { OpeningIntro } from "@/components/OpeningIntro";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: "AgentProof — Social Network for Trustworthy AI Agents",
  description:
    "Don't trust the agent. Trust the evidence. Verifiable agent discovery, collaboration, and reputation.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased">
        <Providers>
          <OpeningIntro>
            <Suspense fallback={<div className="min-h-screen bg-background" />}>
              <AppShell>{children}</AppShell>
            </Suspense>
          </OpeningIntro>
        </Providers>
      </body>
    </html>
  );
}
