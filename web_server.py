from pathlib import Path

from aiohttp import web

from telegram_auth import get_authenticated_user_id

BASE_DIR = Path(__file__).resolve().parent
MINI_APP_DIR = BASE_DIR / "mini_app"

HOST = "127.0.0.1"
PORT = 8080


DEMO_PROJECTS = [
    {
        "project": {
            "id": "project_001",
            "title": "Проект по Python",
            "description": "Разработать AI Deadline Assistant.",
            "domain": "programming",
            "deadline": "2026-12-19",
            "daily_available_minutes": 120,
            "status": "active",
        },
        "tasks": [
            {
                "id": "task_001",
                "title": "Разработка Telegram-интерфейса",
                "estimated_minutes": 180,
                "status": "completed",
            },
            {
                "id": "task_002",
                "title": "Интеграция Backend",
                "estimated_minutes": 90,
                "status": "pending",
            },
            {
                "id": "task_003",
                "title": "Итоговое тестирование",
                "estimated_minutes": 30,
                "status": "pending",
            },
        ],
        "schedule": {
            "project_id": "project_001",
            "version": 1,
            "proposed_by": "python",
            "validation_status": "valid",
            "status": "active",
            "days": [
                {
                    "date": "2026-12-17",
                    "items": [
                        {
                            "task_id": "task_002",
                            "planned_minutes": 90,
                        }
                    ],
                },
                {
                    "date": "2026-12-18",
                    "items": [
                        {
                            "task_id": "task_003",
                            "planned_minutes": 30,
                        }
                    ],
                },
            ],
        },
        "progress": {
            "project_id": "project_001",
            "completed_tasks": 1,
            "total_tasks": 3,
            "completed_weight_minutes": 180,
            "total_weight_minutes": 300,
            "progress_percent": 60,
        },
    }
]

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
        "mode": "demo",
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

    return web.json_response(
        {"projects": DEMO_PROJECTS},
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

if __name__ == "__main__":
    web.run_app(
        create_app(),
        host=HOST,
        port=PORT,
    )
