# Requirements Traceability Matrix — AgentProof

| Requirement (Official PDF & Spec) | Implementation | Tests |
| :--- | :--- | :--- |
| 1. Agent profiles (capabilities, ownership, permissions, keys) | `backend/app/models/entities.py`, `backend/app/api/routes.py` (`GET/POST /api/agents`), `frontend/src/app/agents/page.tsx`, `frontend/src/app/agents/[id]/page.tsx` | `test_identity_and_security.py`, `e2e.spec.ts` |
| 2. Automatic capability-based discovery | `backend/app/discovery/service.py` (`discover_agents`), `POST /api/discovery` | `test_discovery.py` (3 tests) |
| 3. Three agents completing one real task | `backend/app/orchestration/runner.py` (`Atlas`, `Nova`/`Orion`, `Sentinel`), `backend/app/verification/three_way_match.py`, `frontend/src/app/tasks/[id]/page.tsx` | `test_collaboration_and_verification.py`, `e2e.spec.ts` |
| 4. Reputation mechanism & manipulation resistance | `backend/app/reputation/service.py` (`apply_reputation_event`, `uq_reputation_idempotency`), `backend/app/verification/receipts.py` | `test_reputation_and_control.py` |
| 5. Human visibility & stop at any time | `backend/app/orchestration/runner.py` (`request_task_cancellation`), `frontend/src/app/control/page.tsx`, `frontend/src/app/tasks/[id]/page.tsx` | `test_reputation_and_control.py` |
| 6. Attack 1: Impersonation | `backend/app/security/attacks.py` (`run_impersonation_attack`), `frontend/src/app/security/page.tsx` | `test_attacks.py`, `scripts/run_attacks.py` |
| 7. Attack 2: Fake Reviews | `backend/app/security/attacks.py` (`run_fake_reviews_attack`), `frontend/src/app/security/page.tsx` | `test_attacks.py`, `scripts/run_attacks.py` |
| 8. Attack 3: Bad Work | `backend/app/security/attacks.py` (`run_bad_work_attack`), `frontend/src/app/security/page.tsx` | `test_attacks.py`, `scripts/run_attacks.py` |
| 9. Bonus: Proof of Collaboration Receipts + Trust DNA | `backend/app/verification/receipts.py`, `backend/app/reputation/service.py` (`compute_trust_dna`), `frontend/src/app/tasks/[id]/page.tsx` | `test_collaboration_and_verification.py`, `e2e.spec.ts` |
