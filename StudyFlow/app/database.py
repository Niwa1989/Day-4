from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi import Request


class Base(DeclarativeBase):
    pass


def make_engine(url):
    options = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {}
    if url in ("sqlite://", "sqlite:///:memory:"):
        options["poolclass"] = StaticPool
    engine = create_engine(url, **options)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def configure_sqlite(connection, _):
            connection.create_function("casefold", 1, lambda s: s.casefold() if s else "", deterministic=True)
            connection.execute("PRAGMA foreign_keys=ON")
    return engine


def get_db(request: Request):
    with request.app.state.session_factory() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def make_sessions(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)
