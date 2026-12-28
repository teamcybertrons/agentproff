# Security Policy — AgentProof

## Scope & Synthetic Data Rules
- AgentProof uses **only synthetic owners, synthetic agents, and synthetic procurement fixtures**.
- Agents have **no** shell access, arbitrary filesystem access, arbitrary network access, or arbitrary SQL execution.
- Never commit `.env`, API keys, passwords, or private signing keys.

## Cryptographic Identity & Message Authentication
- Every registered agent receives an **Ed25519** keypair (`backend/app/auth/crypto.py`).
- Private keys are stored in the server-side `agent_private_keys` table and are **never** returned by any API endpoint or exposed to the frontend.
- Every agent-to-agent message binds `message_id`, `sender_id`, `recipient_id`, `task_id`, `message_type`, `payload_hash`, `timestamp`, `nonce`, and `expiration` in canonical JSON.
- `verify_and_record_message` (`backend/app/security/service.py`) rejects invalid signatures, tampered payloads, unknown/suspended/revoked senders, unauthorized task participants, expired messages, and replayed nonces (`replay_nonces` table).

## Prompt-Injection Defense
- Untrusted fields in synthetic procurement documents are scanned by `scan_untrusted_data` (`backend/app/security/sanitizer.py`) and logged as `PROMPT_INJECTION_DETECTED` security events.
- Exact procurement calculations are performed deterministically with `Decimal` arithmetic (`backend/app/verification/three_way_match.py`), preventing embedded text instructions from altering discrepancy counts or reputation.

## Attack Simulation Isolation
- Attack endpoints (`POST /api/security/attacks/*`) are blocked when `APP_ENV=production` and validate `X-Admin-Token` when supplied.
- Attack-fixture agents are flagged with `is_malicious_fixture=True` and excluded from normal partner discovery.
