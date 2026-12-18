import asyncio
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from aiohttp import web

from database import init_database
from services.project_view_service import get_user_project_views
from telegram_auth import get_authenticated_user_id

BASE_DIR = Path(__file__).resolve().parent
MINI_APP_DIR = BASE_DIR / "mini_app"

HOST = "127.0.0.1"
PORT = 8080


async def index_handler(
    request: web.Request,
) -> web.FileResponse:
    return web.FileResponse(MINI_APP_DIR / "index.html")


async def css_handler(
    request: web.Request,
) -> web.FileResponse:
    return web.FileResponse(MINI_APP_DIR / "style.css")


async def js_handler(
    request: web.Request,
) -> web.FileResponse:
    return web.FileResponse(MINI_APP_DIR / "app.js")

async def health_handler(
    request: web.Request,
) -> web.Response:
    return web.json_response({
        "status": "ok",
    })


async def projects_handler(
    request: web.Request,
) -> web.Response:
    authorization = request.headers.get(
        "Authorization", ""
    )

    scheme, _, init_data = authorization.partition(" ")

    if scheme.lower() != "tma" or not init_data:
        return web.json_response(
            {"error": "Требуется авторизация Telegram"},
            status=401,
            headers={"Cache-Control": "no-store"},
        )

    user_id = get_authenticated_user_id(init_data)

    if user_id is None:
        return web.json_response(
            {"error": "Недействительные данные авторизации"},
            status=401,
            headers={"Cache-Control": "no-store"},
        )

    try:
        projects = await asyncio.to_thread(get_user_project_views, user_id)
    except sqlite3.Error:
        request.app.logger.exception("Ошибка чтения проектов")
        return web.json_response(
            {"error": "Проекты временно недоступны"},
            status=503,
            headers={"Cache-Control": "no-store"},
        )

    return web.json_response(
        {"projects": projects},
        headers={"Cache-Control": "no-store"},
    )

def create_app() -> web.Application:
    app = web.Application()

    app.router.add_get("/", index_handler)
    app.router.add_get("/style.css", css_handler)
    app.router.add_get("/app.js", js_handler)

    app.router.add_get("/api/health", health_handler)
    app.router.add_get("/api/projects", projects_handler)

    return app


@asynccontextmanager
async def run_mini_app():
    runner = web.AppRunner(create_app())
    await runner.setup()
    try:
        await web.TCPSite(runner, HOST, PORT).start()
        yield
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    init_database()
    web.run_app(
        create_app(),
        host=HOST,
        port=PORT,
    )
