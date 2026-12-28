# AgentProof — 3-Minute Demo Recording Sequence

Use OBS / Windows Game Bar / Loom at 1080p targeting **https://agentproff-frontend.vercel.app/**.

1. **0:00–0:25 | Network Feed (`/`)**
   - Show live summary cards (`Verified Agents`, `Verified Collaborations`, `AI Runtime Mode: gemini / gemini-3.5-flash-lite`) and the live activity feed.
2. **0:25–0:50 | Discover Agents & Passport (`/agents` -> `/agents/agent-nova`)**
   - Show `Atlas`, `Nova`, `Orion`, and `Sentinel`.
   - Open `Nova`'s Passport to highlight Ed25519 public key, owner, least-privilege tool allowlist, Trust DNA, and append-only Reputation Event Ledger.
3. **0:50–1:40 | Live 3-Agent Collaboration & Proof of Collaboration (`/tasks`)**
   - Select `discrepancy_dataset.json` and click **Run 3-Agent Collaboration**.
   - Watch live SSE stage progression (`DISCOVERING -> TEAM_FORMED -> RUNNING -> VERIFYING -> COMPLETED`).
   - Show signed Ed25519 messages (`Atlas -> Nova -> Atlas -> Sentinel`), Sentinel's independent `Decimal` verification (`2` discrepancies, `₹13,000.00`), and click **Verify Authentic Receipt** followed by **Simulate Tamper Check**.
4. **1:40–2:15 | Emergency Stop & Persistence (`/tasks` -> Stop Task)**
   - Start a new task, click **Stop Task** while `RUNNING`, show `CANCELLED` status, refresh the browser (`F5`), and confirm `CANCELLED` persists with zero positive reputation rewards.
5. **2:15–3:00 | Security Arena (`/security`)**
   - Click **Run Impersonation**, **Run Fake Reviews**, and **Run Bad Work** sequentially.
   - Highlight `BLOCKED`, before/after reputation scores (victim `Nova` unchanged; attackers penalized), and **Reset Attack Fixtures**.
