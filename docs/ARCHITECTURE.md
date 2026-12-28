# Architecture — AgentProof

## System Overview

```mermaid
flowchart LR
    UI["Next.js 16 App Router UI\n(Feed, Agents, Rooms, Graph, Security Arena, Control)"] -->|REST + SSE| API["FastAPI Backend\n(app/api/routes.py)"]
    API --> SM["Task State Machine\n(app/orchestration/state_machine.py)"]
    SM --> DISC["Discovery Engine\n(app/discovery/service.py)"]
    SM --> AUTH["Ed25519 & Replay Guard\n(app/auth/crypto.py, app/security/service.py)"]
    SM --> VER["3-Way Match Verifier\n(app/verification/three_way_match.py)"]
    VER --> REC["Proof of Collaboration\n(app/verification/receipts.py)"]
    VER --> REP["Reputation Ledger\n(app/reputation/service.py)"]
    API --> DB[("SQLite WAL / PostgreSQL\n17 Tables")]
```

## Key Design Decisions
- **Separation of Reasoning and Determinism**: LLM calls (`app/providers/llm.py`) are used for concise planning and summaries, while exact financial calculations (`Decimal`), signature verification (`Ed25519`), permission checks, and reputation updates are 100% deterministic.
- **Server-Enforced State Machine**: `CREATED -> DISCOVERING -> TEAM_FORMED -> RUNNING -> VERIFYING -> COMPLETED | FAILED | CANCELLING -> CANCELLED`. Tasks cannot reach `COMPLETED` without a `VerificationResult` with `passed=True`.
- **Owner Separation**: Verifier discovery excludes any candidate sharing `owner_id` with the analyst (`exclude_owner_ids=[analyst_owner]`).
