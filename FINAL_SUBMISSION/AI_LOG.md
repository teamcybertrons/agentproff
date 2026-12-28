# AI Usage Log — AgentProof

## What AI Was Used For
- Scaffolding the monorepo (`backend/` FastAPI + `frontend/` Next.js App Router), SQLAlchemy ORM models, Pydantic v2 contracts, Ed25519 signing utilities, synthetic procurement fixtures, and automated tests.

## AI-Generated Mistakes Caught & Fixed
1. **SQLite Foreign-Key Flush Order**: Added `await db.flush()` after `AgentPublicKey` before `AgentPrivateKey` so `PRAGMA foreign_keys=ON` succeeds.
2. **Missing `greenlet` Dependency**: Added `greenlet` for `sqlalchemy[asyncio]`.
3. **`shadcn` v4 Base UI Props**: Replaced `<Button asChild>` with `buttonVariants(...)` and handled `string | null` in `Select` handlers.
4. **Next.js 16 `<Suspense>` Boundary**: Wrapped `<AppShell>` in `<Suspense>` for `usePathname()`.
5. **`asyncpg` URL & SSL Normalization**: Normalized `postgres://`, `postgresql://`, `+psycopg` to `postgresql+asyncpg://` and mapped `?sslmode=require` to `connect_args={"ssl": "require"}`.
6. **Deprecated `gemini-2.5-flash` & Cancellation Race**: Added automatic recovery to `gemini-3.5-flash-lite`, fixed `execution_mode` default (`pending:<provider>` -> `Text`), and prevented `_execute_task_safe` from overwriting `CANCELLING`/`CANCELLED` with `FAILED`.
