from contextlib import asynccontextmanager
import logging
from types import SimpleNamespace
from fastapi import FastAPI
from app.core.config import Settings
from app.core.database import Base, make_engine, make_sessions
from app.core.events import EventBus, SLABreachedEvent, TicketCreatedEvent, TicketStatusChangedEvent
from app.core.exceptions import register_exception_handlers
from app.modules.users.router import router as users_router
from app.modules.users.repository import UserRepository
from app.modules.users.service import UserService
from app.modules.tickets.router import router as tickets_router
from app.modules.tickets.repository import TicketRepository
from app.modules.tickets.service import TicketService
from app.modules.sla.router import router as sla_router
from app.modules.sla.repository import SLARepository
from app.modules.sla.service import SLAService
from app.modules.notifications.router import router as notifications_router
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService


def create_app(settings=None):
    settings = settings or Settings()
    engine = make_engine(settings.database_url)
    bus = EventBus()

    def services(db):
        users = UserService(UserRepository(db), settings)
        tickets = TicketService(TicketRepository(db), users, bus, db)
        sla = SLAService(SLARepository(db), tickets, bus, db)
        notifications = NotificationService(NotificationRepository(db))
        return SimpleNamespace(users=users, tickets=tickets, sla=sla, notifications=notifications)

    async def ticket_created(event, db):
        await services(db).sla.handle_created(event)
        await services(db).notifications.handle_created(event)

    async def status_changed(event, db):
        await services(db).notifications.handle_status(event)

    async def sla_breached(event, db):
        await services(db).notifications.handle_breached(event)

    bus.subscribe(TicketCreatedEvent, ticket_created)
    bus.subscribe(TicketStatusChangedEvent, status_changed)
    bus.subscribe(SLABreachedEvent, sla_breached)
    logger = logging.getLogger("servicedesk")
    logger.setLevel(logging.INFO)

    @asynccontextmanager
    async def lifespan(app):
        handler = logging.FileHandler(settings.log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        logger.info("ServiceDesk started")
        try:
            yield
        finally:
            logger.info("ServiceDesk stopped")
            logger.removeHandler(handler)
            handler.close()
            await engine.dispose()

    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
    app.state.settings, app.state.engine = settings, engine
    app.state.session_factory = make_sessions(engine)
    app.state.services, app.state.event_bus = services, bus
    register_exception_handlers(app)
    for router in (users_router, tickets_router, sla_router, notifications_router):
        app.include_router(router)

    @app.get("/", include_in_schema=False)
    async def index():
        return {"application": settings.app_name, "docs": "/docs", "redoc": "/redoc"}

    return app


app = create_app()
