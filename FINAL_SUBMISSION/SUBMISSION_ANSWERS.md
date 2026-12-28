# AgentProof — Final Hackathon Submission Answers & Links

## Project Details
- **Project Name**: AgentProof
- **Tagline**: *Don't trust the agent. Trust the evidence.*
- **Competition**: Dumroo Hackathon 2026 — Problem 2: Social Network for AI Agents
- **GitHub Repository**: https://github.com/teamcybertrons/agentproff
- **Live Frontend (Vercel)**: https://agentproff-frontend.vercel.app/
- **Live Backend (Render)**: https://agentproff-backend.onrender.com
- **API Docs (OpenAPI)**: https://agentproff-backend.onrender.com/docs

## Official Rubric Alignment Summary
1. **Agent Profiles**: Every agent has an immutable ID, owner, capabilities, least-privilege tool allowlist, availability, and Ed25519 public key (private keys isolated server-side).
2. **Automatic Discovery**: `discover_agents()` filters by capabilities, identity validity, permissions, availability, capacity, and owner-separation (verifiers cannot share an owner with the analyst), ranking with `40%` capability + `30%` reputation + `20%` reliability + `10%` capacity.
3. **Three-Agent Collaboration**: `Atlas` (Coordinator), `Nova` (Analyst), and `Sentinel` (Verifier) complete procurement three-way matching using **Google Gemini (`gemini-3.5-flash-lite`)** for chained reasoning and deterministic `Decimal` arithmetic for exact calculations.
4. **Reputation & Manipulation Resistance**: Append-only, idempotent `reputation_events` ledger (`+5` verified work, `-10` bad work, `-15` fake review attempt, `-25` impersonation attempt, `0` user cancellation, clamped `[0, 100]`) with canonical `input_hash` farming limits.
5. **Human Control**: Live SSE collaboration room visibility, agent suspension/availability toggles, and atomic backend cancellation (`RUNNING -> CANCELLING -> CANCELLED`) with `requested_at`/`accepted_at` audit metadata and zero rewards.
6. **Originality (Bonus)**: **Proof of Collaboration** signed evidence receipts (`POST /api/receipts/{id}/verify`) with tamper detection + **Trust DNA** derived strictly from stored events.

## Submission Checklist
- [x] Working code, lockfiles (`uv.lock`, `pnpm-lock.yaml`), and `render.yaml`
- [x] 53/53 backend tests passing (`79%` coverage), `ruff`/`mypy`/`eslint`/`tsc`/`next build` 0 errors
- [x] Live Gemini `gemini-3.5-flash-lite` collaboration verified (`task-b157dd7460`, receipt `rcpt-7ad28d787ac6`)
- [x] All 3 mandatory attacks verified blocked (`attack_succeeded: false`)
- [x] One-page PDF (`AgentProof_Submission_One_Pager.pdf`) generated
- [ ] Push local commit `37725bf` to `teamcybertrons/agentproff` & verify redeployed Render/Vercel
- [ ] Record 3-minute demo video using `DEMO_RECORDING_SEQUENCE.md`
