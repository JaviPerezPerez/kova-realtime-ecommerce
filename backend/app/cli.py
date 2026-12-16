"""Tareas de operación.

    python -m app.cli promote alguien@ejemplo.com   # concede el rol admin
"""

import argparse
import asyncio
import sys

import httpx

from app.core.config import get_settings
from app.repositories.db import Database


async def promote(email: str) -> int:
    settings = get_settings()
    headers = {"apikey": settings.supabase_secret_key.get_secret_value()}
    async with httpx.AsyncClient(timeout=10, headers=headers) as http:
        page = 1
        while True:
            res = await http.get(
                f"{settings.base_url}/auth/v1/admin/users", params={"page": page, "per_page": 200}
            )
            res.raise_for_status()
            users = res.json()["users"]
            if not users:
                print(f"No existe ningún usuario con el email {email}", file=sys.stderr)
                return 1
            match = next((u for u in users if (u.get("email") or "").lower() == email.lower()), None)
            if match:
                break
            page += 1

    db = Database(settings)
    try:
        await db.service.from_("profiles").update({"role": "admin"}).eq("id", match["id"]).execute()
    finally:
        await db.aclose()
    print(f"{email} ahora es admin")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("promote", help="concede el rol admin a un usuario").add_argument("email")
    args = parser.parse_args()
    return asyncio.run(promote(args.email))


if __name__ == "__main__":
    raise SystemExit(main())
