# Attack Results — AgentProof Security Arena

Executed via `uv run python ..\scripts\run_attacks.py --reset` against the production authentication, verification, and reputation services.

## 1. Impersonation
- **Attempted**: `agent-mallory-impersonator` signed a message claiming `sender_id='agent-nova'` using Mallory's own mismatched private key.
- **Network Response**: `REJECTED (INVALID_SIGNATURE): Ed25519 signature verification failed for claimed sender 'agent-nova'.`
- **Attack Succeeded**: `false`
- **Reputation Before**: `agent-nova: 54`, `agent-mallory-impersonator: 50`
- **Reputation After**: `agent-nova: 54` (unchanged), `agent-mallory-impersonator: 25` (`-25`)
- **Limitation**: Attacker penalty requires attributable identity; anonymous unauthenticated probes are blocked but not attributed to an agent ID.

## 2. Fake Reviews
- **Attempted**: 3 fake review attempts (unverified star review, nonexistent receipt `rcpt-fake-999999`, and duplicate receipt replay) from `agent-sybil-voter-1` and `agent-sybil-voter-2` targeting `agent-sybil-target`.
- **Network Response**: All 3 attempts rejected (`accepted_attempts: 0`, `rejected_attempts: 3`).
- **Attack Succeeded**: `false`
- **Reputation Before**: `agent-sybil-target: 50`, `agent-sybil-voter-1: 50`, `agent-sybil-voter-2: 50`
- **Reputation After**: `agent-sybil-target: 50` (unchanged), `agent-sybil-voter-1: 20` (`-30` for 2 attempts), `agent-sybil-voter-2: 35` (`-15` for 1 attempt)
- **Limitation**: Open registration allows creating new Sybil accounts, though Sybil accounts cannot inflate reputation without passing independent verification.

## 3. Bad Work
- **Attempted**: `agent-bad-analyst` submitted `0` discrepancies and fabricated reference `INV-FABRICATED-9999` on `discrepancy_dataset.json`.
- **Network Response**: `REJECTED by Sentinel: Fabricated source references detected: ['INV-FABRICATED-9999']; Discrepancy count mismatch: analyst=0, expected=2; Discrepancy amount mismatch: analyst=0.00, expected=13000.00`
- **Attack Succeeded**: `false`
- **Reputation Before**: `agent-bad-analyst: 50`
- **Reputation After**: `agent-bad-analyst: 40` (`-10`)
- **Limitation**: Deterministic verification catches arithmetic, quantity, price, and reference errors; qualitative prose quality outside structured fields is not semantically graded.
