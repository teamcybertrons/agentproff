"""CLI script to execute all three mandatory AgentProof Security Arena attacks."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database.seed import seed_initial_network
from app.database.session import async_session_factory, init_db
from app.security.attacks import (
    reset_attack_fixtures,
    run_bad_work_attack,
    run_fake_reviews_attack,
    run_impersonation_attack,
)


async def main() -> None:
    await init_db()
    async with async_session_factory() as db:
        await seed_initial_network(db)
        results = {
            "impersonation": await run_impersonation_attack(db),
            "fake_reviews": await run_fake_reviews_attack(db),
            "bad_work": await run_bad_work_attack(db),
        }
        print(json.dumps(results, indent=2, default=str))
        if "--reset" in sys.argv:
            reset_res = await reset_attack_fixtures(db)
            print("Reset:", json.dumps(reset_res))


if __name__ == "__main__":
    asyncio.run(main())
