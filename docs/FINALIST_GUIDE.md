# Finalist Live Call Preparation Guide — AgentProof

## Where Each Core Mechanism Lives
- **Agent Discovery**: `backend/app/discovery/service.py` (`DISCOVERY_WEIGHTS` & `discover_agents`).
- **Identity & Signed Messages**: `backend/app/auth/crypto.py` (`sign_envelope`, `verify_envelope_signature`) and `backend/app/security/service.py` (`verify_and_record_message`).
- **Independent Verification**: `backend/app/verification/three_way_match.py` (`compute_three_way_match`, `verify_analyst_submission`).
- **Reputation Ledger & Idempotency**: `backend/app/reputation/service.py` (`REPUTATION_RULES`, `apply_reputation_event`) and `uq_reputation_idempotency` in `backend/app/models/entities.py`.
- **Human Cancellation**: `backend/app/orchestration/runner.py` (`request_task_cancellation`).

## Practice Live-Change Scenarios
1. **Change a discovery weight**: Edit `DISCOVERY_WEIGHTS` in `backend/app/discovery/service.py`.
2. **Change a reputation penalty**: Edit `REPUTATION_RULES` in `backend/app/reputation/service.py`.
3. **Register a new specialist**: Use `POST /api/agents` or the UI modal on `/agents`.
4. **Modify a synthetic dataset**: Edit `fixtures/synthetic/discrepancy_dataset.json` or toggle custom quantities in `/tasks`.
