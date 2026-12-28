# AI Usage Log — AgentProof

## Purpose
In accordance with Dumroo Hackathon 2026 rules, this log documents how AI tools were used during development, what AI-generated mistakes occurred, and what was corrected or rejected.

## What AI Was Used For
- Scaffolding the monorepo structure (`backend/` FastAPI + `frontend/` Next.js App Router).
- Writing initial SQLAlchemy ORM models (`backend/app/models/entities.py`), Pydantic v2 contracts (`backend/app/schemas/contracts.py`), Ed25519 signing utilities (`backend/app/auth/crypto.py`), and Playwright/Pytest test suites.
- Generating synthetic procurement fixtures (`fixtures/synthetic/*.json`) and Next.js UI pages.

## AI-Generated Mistakes & Corrections
1. **SQLite Foreign-Key Flush Order (`seed.py`, `routes.py`, `attacks.py`)**:
   - *What happened*: AI initially added `AgentPublicKey` and `AgentPrivateKey` in the same session flush without an intermediate `await db.flush()`. Under `PRAGMA foreign_keys=ON`, SQLite rejected the `agent_private_keys` insert with `sqlite3.IntegrityError: FOREIGN KEY constraint failed`.
   - *Fix*: Added `await db.flush()` immediately after inserting `AgentPublicKey` before inserting `AgentPrivateKey`, verified by running `scripts/run_attacks.py`.
2. **Missing `greenlet` Dependency (`backend/pyproject.toml`)**:
   - *What happened*: AI installed `sqlalchemy` and `aiosqlite` without `greenlet`, causing `pytest` to fail on `sqlalchemy.ext.asyncio` import.
   - *Fix*: Installed `greenlet` via `uv add greenlet` and verified all 14 backend tests pass.
3. **`shadcn@latest` v4 Base UI Props (`frontend/src/app/*`)**:
   - *What happened*: AI generated `<Button asChild><Link ... /></Button>` and `onValueChange={setState}` assuming Radix UI primitives, whereas `shadcn@latest` v4 uses `@base-ui/react` (`buttonVariants` on `<Link>` and nullable `Select` values). Also defined `NavLinks` inside `AppShell`, triggering `react-hooks/static-components`.
   - *Fix*: Moved `NavLinks` to module scope, replaced `<Button asChild>` with `buttonVariants(...)` on `<Link>` / triggers, and handled `string | null` in `Select` handlers.
4. **Ruff `B008` on FastAPI `Depends()`**:
   - *What happened*: Ruff flagged FastAPI's standard `db: AsyncSession = Depends(get_db)` parameter defaults.
   - *Fix*: Configured `ignore = ["B008"]` in `backend/pyproject.toml` and fixed import sorting.

## Rejected Suggestions
- **Heavy orchestration frameworks**: Rejected adding LangGraph or external message brokers in favor of an explicit, auditable Python state machine (`backend/app/orchestration/state_machine.py`) and in-process SSE bus (`backend/app/events/bus.py`) to keep the codebase transparent for live inspection.
