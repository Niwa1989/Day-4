"""Local-only command to create an administrator or agent. No default passwords."""
import argparse
import asyncio
from getpass import getpass
from app.main import app
from app.modules.users.schemas import UserCreate


async def create_account(args):
    password = getpass("Пароль (не менее 8 символов): ")
    if password != getpass("Повторите пароль: "):
        raise ValueError("Пароли не совпадают")
    async with app.router.lifespan_context(app):
        async with app.state.session_factory() as db:
            data = UserCreate(email=args.email, full_name=args.name, password=password)
            user = await app.state.services(db).users.register(data, role=args.role)
            await db.commit()
            print(f"Создан пользователь {user.email}, роль {user.role}, id={user.id}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Создание служебной учётной записи")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=["admin", "agent"], default="admin")
    asyncio.run(create_account(parser.parse_args()))
