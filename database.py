import sqlite3
from pathlib import Path
from datetime import date, datetime, timezone
import json
from contextlib import closing

from models import (
    MINUTES_PER_DAY,
    Project,
    ProjectDraft,
    Task,
    Schedule,
    ScheduleItem,
    Conversation,
    ConversationMessage,
)


# Получаем путь к папке, в которой находится database.py.
BASE_DIR = Path(__file__).resolve().parent

# Формируем путь к файлу базы данных.
DATABASE_PATH = BASE_DIR / "database.db"


def get_connection() -> sqlite3.Connection:
    """Создаёт и возвращает подключение к базе данных."""

    connection = sqlite3.connect(DATABASE_PATH)

    # Включаем проверку внешних ключей.
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# --------------------------------------------------------
# -------------------- Project ---------------------------
# --------------------------------------------------------

def create_projects_table() -> None:
    """Создаёт таблицу проектов, если её ещё нет."""

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            domain TEXT,
            deadline TEXT NOT NULL,
            daily_available_minutes INTEGER NOT NULL,
            available_weekdays TEXT NOT NULL,
            user_context TEXT,
            status TEXT NOT NULL
        )
        """
    )

    connection.commit()
    connection.close()


def save_project(project: Project) -> int:
    """Сохраняет проект и возвращает его ID."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO projects (
                user_id,
                title,
                description,
                domain,
                deadline,
                daily_available_minutes,
                available_weekdays,
                user_context,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project.user_id,
                project.title,
                project.description,
                project.domain,
                project.deadline.isoformat(),
                project.daily_available_minutes,
                json.dumps(project.available_weekdays),
                project.user_context,
                project.status,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_project(project_id: int) -> Project | None:
    """Находит проект по ID и возвращает Pydantic-модель."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM projects WHERE id = ?",
            (project_id,),
        )

        row = cursor.fetchone()

    finally:
        connection.close()

    if row is None:
        return None

    project_data = dict(row)

    project_data["deadline"] = date.fromisoformat(
        project_data["deadline"]
    )

    project_data["available_weekdays"] = json.loads(
        project_data["available_weekdays"]
    )

    return Project.model_validate(project_data)


def get_project_for_user(
    project_id: int,
    user_id: int,
) -> Project | None:
    """Находит проект, принадлежащий конкретному пользователю."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM projects
            WHERE id = ? AND user_id = ?
            """,
            (project_id, user_id),
        )

        row = cursor.fetchone()

    finally:
        connection.close()

    if row is None:
        return None

    project_data = dict(row)

    project_data["deadline"] = date.fromisoformat(
        project_data["deadline"]
    )

    project_data["available_weekdays"] = json.loads(
        project_data["available_weekdays"]
    )

    return Project.model_validate(project_data)


def update_project(
    project: Project,
    user_id: int,
) -> None:
    """Обновляет проект только для его владельца."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE projects
            SET
                title = ?,
                description = ?,
                domain = ?,
                deadline = ?,
                daily_available_minutes = ?,
                available_weekdays = ?,
                user_context = ?,
                status = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                project.title,
                project.description,
                project.domain,
                project.deadline.isoformat(),
                project.daily_available_minutes,
                json.dumps(project.available_weekdays),
                project.user_context,
                project.status,
                project.id,
                user_id,
            ),
        )

        if cursor.rowcount == 0:
            raise ValueError(
                "Проект не найден или у пользователя нет к нему доступа."
            )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_projects_by_user(user_id: int) -> list[Project]:
    """Возвращает все проекты конкретного пользователя."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM projects
            WHERE user_id = ?
            ORDER BY id
            """,
            (user_id,),
        )

        rows = cursor.fetchall()

    finally:
        connection.close()

    projects = []

    for row in rows:
        project_data = dict(row)

        project_data["deadline"] = date.fromisoformat(
            project_data["deadline"]
        )

        project_data["available_weekdays"] = json.loads(
            project_data["available_weekdays"]
        )

        project = Project.model_validate(project_data)
        projects.append(project)

    return projects


def delete_project(
    project_id: int,
    user_id: int,
) -> None:
    """Удаляет проект и все связанные данные только для его владельца."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.cursor()

        # Проверяем владельца проекта.
        cursor.execute(
            """
            SELECT id
            FROM projects
            WHERE id = ? AND user_id = ?
            """,
            (project_id, user_id),
        )

        if cursor.fetchone() is None:
            raise ValueError(
                "Проект не найден или у пользователя нет к нему доступа."
            )

        # Удаляем сообщения из диалогов проекта.
        cursor.execute(
            """
            DELETE FROM conversation_messages
            WHERE conversation_id IN (
                SELECT id
                FROM conversations
                WHERE project_id = ?
            )
            """,
            (project_id,),
        )

        # Удаляем диалоги проекта.
        cursor.execute(
            """
            DELETE FROM conversations
            WHERE project_id = ?
            """,
            (project_id,),
        )

        # Удаляем элементы расписаний проекта.
        cursor.execute(
            """
            DELETE FROM schedule_items
            WHERE schedule_id IN (
                SELECT id
                FROM schedules
                WHERE project_id = ?
            )
            """,
            (project_id,),
        )

        # Удаляем расписания проекта.
        cursor.execute(
            """
            DELETE FROM schedules
            WHERE project_id = ?
            """,
            (project_id,),
        )

        # Удаляем задачи проекта.
        cursor.execute(
            """
            DELETE FROM tasks
            WHERE project_id = ?
            """,
            (project_id,),
        )

        # Удаляем сам проект.
        cursor.execute(
            """
            DELETE FROM projects
            WHERE id = ? AND user_id = ?
            """,
            (project_id, user_id),
        )

        if cursor.rowcount == 0:
            raise ValueError("Не удалось удалить проект.")

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# --------------------------------------------------------
# ---------------------- Task ----------------------------
# --------------------------------------------------------

def create_tasks_table() -> None:
    """Создаёт таблицу задач, если её ещё нет."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                estimated_minutes INTEGER NOT NULL,
                remaining_estimated_minutes INTEGER NOT NULL,
                priority INTEGER NOT NULL,
                task_order INTEGER NOT NULL,
                depends_on TEXT NOT NULL,
                status TEXT NOT NULL,
                completed_at TEXT,

                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
            """
        )

        connection.commit()

    finally:
        connection.close()


def save_task(task: Task) -> int:
    """Создаёт новую задачу и возвращает её ID из SQLite."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO tasks (
                project_id,
                title,
                description,
                estimated_minutes,
                remaining_estimated_minutes,
                priority,
                task_order,
                depends_on,
                status,
                completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.project_id,
                task.title,
                task.description,
                task.estimated_minutes,
                task.remaining_estimated_minutes,
                task.priority,
                task.order,
                json.dumps(task.depends_on),
                task.status,
                task.completed_at.isoformat()
                if task.completed_at else None,
            ),
        )

        connection.commit()

        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_task(task_id: int) -> Task | None:
    """Находит задачу по ID и возвращает Pydantic-модель."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,),
        )

        row = cursor.fetchone()

    finally:
        connection.close()

    if row is None:
        return None

    task_data = dict(row)

    task_data["order"] = task_data.pop("task_order")
    task_data["depends_on"] = json.loads(task_data["depends_on"])

    if task_data["completed_at"] is not None:
        task_data["completed_at"] = date.fromisoformat(
            task_data["completed_at"]
        )

    return Task.model_validate(task_data)


def get_tasks_by_project(project_id: int) -> list[Task]:
    """Возвращает все задачи указанного проекта."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM tasks
            WHERE project_id = ?
            ORDER BY task_order
            """,
            (project_id,),
        )

        rows = cursor.fetchall()

    finally:
        connection.close()

    tasks = []

    for row in rows:
        task_data = dict(row)

        task_data["order"] = task_data.pop("task_order")
        task_data["depends_on"] = json.loads(task_data["depends_on"])

        if task_data["completed_at"] is not None:
            task_data["completed_at"] = date.fromisoformat(
                task_data["completed_at"]
            )

        task = Task.model_validate(task_data)
        tasks.append(task)

    return tasks


class AnalysisConflict(Exception):
    """Проект недоступен или уже получил набор задач."""


def get_project_analysis(project_id: int, user_id: int) -> str | None:
    with closing(get_connection()) as connection:
        row = connection.execute("""
            SELECT a.result_json FROM project_analyses a
            JOIN projects p ON p.id = a.project_id
            WHERE p.id = ? AND p.user_id = ?
        """, (project_id, user_id)).fetchone()
        return row[0] if row else None


def save_tasks_atomically(
    tasks: list[Task],
    dependency_indexes: list[list[int]],
    *,
    user_id: int | None = None,
    analysis_json: str | None = None,
) -> list[Task]:
    """Сохраняет набор задач и их зависимости одной транзакцией."""

    if len(tasks) != len(dependency_indexes):
        raise ValueError(
            "Количество задач и списков зависимостей не совпадает."
        )

    # Проверяем зависимости до обращения к базе.
    for task_index, dependencies in enumerate(dependency_indexes):
        if len(dependencies) != len(set(dependencies)):
            raise ValueError("Обнаружены повторяющиеся зависимости.")

        for dependency_index in dependencies:
            if not 0 <= dependency_index < len(tasks):
                raise ValueError("Указан неверный индекс зависимости.")

            if dependency_index == task_index:
                raise ValueError("Задача не может зависеть сама от себя.")

    connection = get_connection()

    try:
        cursor = connection.cursor()
        task_ids = []
        if analysis_json is not None:
            if not tasks or user_id is None:
                raise ValueError("Для анализа нужны задачи и владелец проекта.")
            project_id = tasks[0].project_id
            if any(task.project_id != project_id for task in tasks):
                raise ValueError("Задачи относятся к разным проектам.")
            cursor.execute("BEGIN IMMEDIATE")
            cursor.execute("""
                INSERT INTO project_analyses (project_id, result_json)
                SELECT id, ? FROM projects
                WHERE id = ? AND user_id = ?
                  AND NOT EXISTS (SELECT 1 FROM tasks WHERE project_id = projects.id)
                ON CONFLICT(project_id) DO NOTHING
            """, (analysis_json, project_id, user_id))
            if cursor.rowcount != 1:
                raise AnalysisConflict()

        # Сначала сохраняем все задачи без зависимостей.
        for task in tasks:
            cursor.execute(
                """
                INSERT INTO tasks (
                    project_id, title, description, estimated_minutes,
                    remaining_estimated_minutes, priority, task_order,
                    depends_on, status, completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.project_id,
                    task.title,
                    task.description,
                    task.estimated_minutes,
                    task.remaining_estimated_minutes,
                    task.priority,
                    task.order,
                    json.dumps([]),
                    task.status,
                    (
                        task.completed_at.isoformat()
                        if task.completed_at
                        else None
                    ),
                ),
            )

            task_ids.append(cursor.lastrowid)

        # Теперь связываем задачи по полученным ID.
        for task_index, dependencies in enumerate(dependency_indexes):
            dependency_ids = [
                task_ids[index] for index in dependencies
            ]

            cursor.execute(
                """
                UPDATE tasks
                SET depends_on = ?
                WHERE id = ?
                """,
                (
                    json.dumps(dependency_ids),
                    task_ids[task_index],
                ),
            )

        connection.commit()

        # Обновляем ID и зависимости в Python-объектах.
        for index, task in enumerate(tasks):
            task.id = task_ids[index]
            task.depends_on = [
                task_ids[dependency_index]
                for dependency_index in dependency_indexes[index]
            ]

        return tasks

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_task(task: Task) -> None:
    """Обновляет существующую задачу в базе данных."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE tasks
            SET
                project_id = ?,
                title = ?,
                description = ?,
                estimated_minutes = ?,
                remaining_estimated_minutes = ?,
                priority = ?,
                task_order = ?,
                depends_on = ?,
                status = ?,
                completed_at = ?
            WHERE id = ?
            """,
            (
                task.project_id,
                task.title,
                task.description,
                task.estimated_minutes,
                task.remaining_estimated_minutes,
                task.priority,
                task.order,
                json.dumps(task.depends_on),
                task.status,
                task.completed_at.isoformat() if task.completed_at else None,
                task.id,
            ),
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def delete_task(task_id: int) -> None:
    """Безопасно удаляет задачу, если она не используется."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # 1. Проверяем, существует ли задача.
        cursor.execute(
            "SELECT project_id FROM tasks WHERE id = ?",
            (task_id,),
        )

        task = cursor.fetchone()

        if task is None:
            raise ValueError(f"Задача {task_id} не найдена.")

        # 2. Проверяем, используется ли задача в расписаниях.
        cursor.execute(
            """
            SELECT 1
            FROM schedule_items
            WHERE task_id = ?
            LIMIT 1
            """,
            (task_id,),
        )

        if cursor.fetchone() is not None:
            raise ValueError(
                f"Нельзя удалить задачу {task_id}: "
                "она используется в расписании."
            )

        # 3. Проверяем, зависит ли от задачи другая задача.
        cursor.execute(
            "SELECT id, depends_on FROM tasks"
        )

        all_tasks = cursor.fetchall()

        for other_task_id, dependencies_json in all_tasks:
            dependencies = json.loads(dependencies_json)

            if task_id in dependencies:
                raise ValueError(
                    f"Нельзя удалить задачу {task_id}: "
                    f"от неё зависит задача {other_task_id}."
                )

        # 4. Удаляем задачу.
        cursor.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,),
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# --------------------------------------------------------
# ---------------------- Schedules -----------------------
# --------------------------------------------------------

def create_schedules_table() -> None:
    """Создаёт таблицу расписаний."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS schedules (
                id INTEGER PRIMARY KEY,
                project_id INTEGER NOT NULL,

                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
            """
        )

        connection.commit()

    finally:
        connection.close()


def migrate_schedule_columns() -> None:
    """Обновляет старые базы, не меняя существующие варианты расписания."""
    with closing(get_connection()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        columns = {row[1] for row in connection.execute("PRAGMA table_info(schedules)")}
        if "status" not in columns:
            connection.execute("ALTER TABLE schedules ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")
        if "daily_limit" not in columns:
            connection.execute(
                "ALTER TABLE schedules ADD COLUMN daily_limit INTEGER CHECK(daily_limit BETWEEN 1 AND 1440)"
            )


def create_active_schedule_index() -> None:
    """Гарантирует одно активное расписание на проект."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_one_active_schedule_per_project
            ON schedules(project_id)
            WHERE status = 'active'
            """
        )

        connection.commit()

    finally:
        connection.close()


def occupied_minutes(project_id: int, connection: sqlite3.Connection | None = None) -> dict[date, int]:
    """Сумма по активным планам того же владельца без заменяемого проекта."""
    if connection is None:
        with closing(get_connection()) as reader:
            return occupied_minutes(project_id, reader)
    rows = connection.execute("""
        SELECT i.scheduled_date, SUM(i.planned_minutes)
        FROM projects current
        JOIN projects other ON other.user_id = current.user_id AND other.id != current.id
        JOIN schedules s ON s.project_id = other.id AND s.status = 'active'
        JOIN schedule_items i ON i.schedule_id = s.id
        WHERE current.id = ?
        GROUP BY i.scheduled_date
    """, (project_id,))
    return {date.fromisoformat(day): minutes for day, minutes in rows}


def _check_activation(connection: sqlite3.Connection, schedule_id: int) -> None:
    """Защита прямых операций записи, выполняемых в обход сервиса расписаний."""
    project_id, limit = connection.execute("""
        SELECT s.project_id, COALESCE(s.daily_limit, p.daily_available_minutes)
        FROM schedules s JOIN projects p ON p.id = s.project_id WHERE s.id = ?
    """, (schedule_id,)).fetchone()
    occupied = occupied_minutes(project_id, connection)
    rows = connection.execute("""
        SELECT scheduled_date, SUM(planned_minutes) FROM schedule_items
        WHERE schedule_id = ? GROUP BY scheduled_date
    """, (schedule_id,))
    for day, minutes in rows:
        if minutes > limit or minutes + occupied.get(date.fromisoformat(day), 0) > MINUTES_PER_DAY:
            raise ValueError(f"{day}: превышен лимит проекта или суммарная нагрузка в 24 часа.")


def save_schedule(schedule: Schedule) -> None:
    """Сохраняет расписание и его записи в базе данных."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Архивируем другие активные расписания этого проекта.
        if schedule.status == "active":
            cursor.execute(
                """
                UPDATE schedules
                SET status = 'archived'
                WHERE project_id = ?
                AND status = 'active'
                AND id != ?
                """,
                (schedule.project_id, schedule.id),
            )

        # Сохраняем основную информацию о расписании.
        cursor.execute(
            """
            INSERT INTO schedules (id, project_id, status, daily_limit)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                project_id = excluded.project_id,
                status = excluded.status,
                daily_limit = excluded.daily_limit
            """,
            (
                schedule.id,
                schedule.project_id,
                schedule.status,
                schedule.daily_limit,
            ),
        )

        # Удаляем старые записи этого расписания.
        cursor.execute(
            "DELETE FROM schedule_items WHERE schedule_id = ?",
            (schedule.id,),
        )

        # Сохраняем актуальные записи.
        for item in schedule.items:
            cursor.execute(
                """
                INSERT INTO schedule_items (
                    schedule_id,
                    task_id,
                    scheduled_date,
                    planned_minutes
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    schedule.id,
                    item.task_id,
                    item.scheduled_date.isoformat(),
                    item.planned_minutes,
                ),
            )

        if schedule.status == "active":
            _check_activation(connection, schedule.id)
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_schedule(schedule_id: int) -> Schedule | None:
    """Находит расписание по ID и восстанавливает объект Pydantic."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            "SELECT * FROM schedules WHERE id = ?",
            (schedule_id,),
        )

        schedule_row = cursor.fetchone()

        if schedule_row is None:
            return None

        cursor.execute(
            """
            SELECT task_id, scheduled_date, planned_minutes
            FROM schedule_items
            WHERE schedule_id = ?
            ORDER BY scheduled_date
            """,
            (schedule_id,),
        )

        item_rows = cursor.fetchall()

    finally:
        connection.close()

    items = []

    for row in item_rows:
        item_data = dict(row)

        item_data["scheduled_date"] = date.fromisoformat(
            item_data["scheduled_date"]
        )

        item = ScheduleItem.model_validate(item_data)
        items.append(item)

    schedule_data = dict(schedule_row)
    schedule_data["items"] = items

    return Schedule.model_validate(schedule_data)


def get_schedules_by_project(project_id: int) -> list[Schedule]:
    """Возвращает все расписания указанного проекта."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT id
            FROM schedules
            WHERE project_id = ?
            ORDER BY id
            """,
            (project_id,),
        )

        rows = cursor.fetchall()

    finally:
        connection.close()

    schedules = []

    for row in rows:
        schedule = get_schedule(row["id"])

        if schedule is not None:
            schedules.append(schedule)

    return schedules


def get_next_schedule_id() -> int:
    """Возвращает следующий свободный ID расписания."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT COALESCE(MAX(id), 0) + 1
            AS next_id
            FROM schedules
            """
        )

        row = cursor.fetchone()

        return row[0]

    finally:
        connection.close()


def get_active_schedule(project_id: int) -> Schedule | None:
    """Возвращает активное расписание указанного проекта."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT id
            FROM schedules
            WHERE project_id = ? AND status = 'active'
            """,
            (project_id,),
        )

        row = cursor.fetchone()

    finally:
        connection.close()

    if row is None:
        return None

    return get_schedule(row["id"])


def archive_active_schedule(project_id: int) -> bool:
    """Архивирует активное расписание проекта."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE schedules
            SET status = 'archived'
            WHERE project_id = ? AND status = 'active'
            """,
            (project_id,),
        )

        archived = cursor.rowcount > 0
        connection.commit()

        return archived

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def activate_schedule(schedule_id: int) -> bool:
    """Активирует выбранное расписание проекта."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT project_id
            FROM schedules
            WHERE id = ?
            """,
            (schedule_id,),
        )

        row = cursor.fetchone()

        if row is None:
            return False

        project_id = row[0]
        _check_activation(connection, schedule_id)

        cursor.execute(
            """
            UPDATE schedules
            SET status = 'archived'
            WHERE project_id = ? AND status = 'active'
            """,
            (project_id,),
        )

        cursor.execute(
            """
            UPDATE schedules
            SET status = 'active'
            WHERE id = ?
            """,
            (schedule_id,),
        )

        connection.commit()

        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def confirm_schedule(schedule_id: int) -> bool:
    """Подтверждает ожидающее расписание и делает его активным."""

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT project_id
            FROM schedules
            WHERE id = ? AND status = 'pending'
            """,
            (schedule_id,),
        )

        row = cursor.fetchone()

        if row is None:
            return False

        project_id = row[0]
        _check_activation(connection, schedule_id)

        cursor.execute(
            """
            UPDATE schedules
            SET status = 'archived'
            WHERE project_id = ? AND status = 'active'
            """,
            (project_id,),
        )

        cursor.execute(
            """
            UPDATE schedules
            SET status = 'active'
            WHERE id = ?
            """,
            (schedule_id,),
        )

        connection.commit()

        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def reject_schedule(schedule_id: int) -> bool:
    """Отклоняет ожидающее подтверждения расписание."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE schedules
            SET status = 'rejected'
            WHERE id = ? AND status = 'pending'
            """,
            (schedule_id,),
        )

        connection.commit()

        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# --------------------------------------------------------
# ------------------- Schedule_items ---------------------
# --------------------------------------------------------

def create_schedule_items_table() -> None:
    """Создаёт таблицу записей расписания."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS schedule_items (
                id INTEGER PRIMARY KEY,
                schedule_id INTEGER NOT NULL,
                task_id INTEGER NOT NULL,
                scheduled_date TEXT NOT NULL,
                planned_minutes INTEGER NOT NULL,

                FOREIGN KEY (schedule_id) REFERENCES schedules(id),
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
            """
        )

        connection.commit()

    finally:
        connection.close()


# --------------------------------------------------------
# -------------------- Conversations ---------------------
# --------------------------------------------------------

def create_project_drafts_table() -> None:
    with closing(get_connection()) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS project_drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                collected_data_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


def create_conversations_table() -> None:
    """Создаёт таблицу или переносит существующие диалоги."""
    with closing(get_connection()) as connection:
        columns = connection.execute("PRAGMA table_info(conversations)").fetchall()
        if any(row[1] == "draft_id" for row in columns):
            return
        connection.execute("PRAGMA foreign_keys = OFF")
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                name = "conversations_new" if columns else "conversations"
                connection.execute(f"""
                    CREATE TABLE {name} (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        project_id INTEGER REFERENCES projects(id),
                        draft_id INTEGER UNIQUE REFERENCES project_drafts(id),
                        user_id INTEGER NOT NULL,
                        status TEXT NOT NULL DEFAULT 'collecting',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        CHECK ((project_id IS NULL) != (draft_id IS NULL))
                    )
                """)
                if columns:
                    connection.execute("""
                        INSERT INTO conversations_new
                            (id, project_id, user_id, status, created_at, updated_at)
                        SELECT id, project_id, user_id, status, created_at, updated_at
                        FROM conversations
                    """)
                    connection.execute("DROP TABLE conversations")
                    connection.execute("ALTER TABLE conversations_new RENAME TO conversations")
                if connection.execute("PRAGMA foreign_key_check").fetchall():
                    raise RuntimeError("Нарушение внешних ключей при миграции.")
        finally:
            connection.execute("PRAGMA foreign_keys = ON")


def create_conversation_messages_table() -> None:
    """Создаёт таблицу сообщений внутри диалогов."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_messages (
                id INTEGER PRIMARY KEY,
                conversation_id INTEGER NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,

                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
            )
            """
        )

        connection.commit()

    finally:
        connection.close()


def create_conversation(
    project_id: int,
    user_id: int,
) -> int:
    """Создаёт диалог для проекта, принадлежащего пользователю."""

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Проверяем, существует ли проект и принадлежит ли он пользователю.
        cursor.execute(
            """
            SELECT id
            FROM projects
            WHERE id = ? AND user_id = ?
            """,
            (project_id, user_id),
        )

        if cursor.fetchone() is None:
            raise ValueError(
                "Проект не найден или у пользователя нет к нему доступа."
            )

        current_time = datetime.now(timezone.utc).isoformat()

        cursor.execute(
            """
            INSERT INTO conversations (
                project_id,
                user_id,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                project_id,
                user_id,
                "collecting",
                current_time,
                current_time,
            ),
        )

        conversation_id = cursor.lastrowid

        connection.commit()

        return conversation_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_conversation(
    conversation_id: int,
    user_id: int,
) -> Conversation | None:
    """Получает диалог, если он принадлежит указанному пользователю."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT *
            FROM conversations
            WHERE id = ? AND user_id = ?
            """,
            (conversation_id, user_id),
        )

        row = cursor.fetchone()

    finally:
        connection.close()

    if row is None:
        return None

    conversation_data = dict(row)

    conversation_data["created_at"] = datetime.fromisoformat(
        conversation_data["created_at"]
    )

    conversation_data["updated_at"] = datetime.fromisoformat(
        conversation_data["updated_at"]
    )

    return Conversation.model_validate(conversation_data)


def save_conversation_message(
    conversation_id: int,
    user_id: int,
    role: str,
    content: str,
) -> int:
    """Сохраняет сообщение в диалоге и обновляет время его изменения."""

    if role not in ("user", "assistant"):
        raise ValueError(
            "Роль сообщения должна быть 'user' или 'assistant'."
        )

    if not content or not content.strip():
        raise ValueError("Текст сообщения не должен быть пустым.")

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Проверяем, принадлежит ли диалог пользователю.
        cursor.execute(
            """
            SELECT id
            FROM conversations
            WHERE id = ? AND user_id = ?
            """,
            (conversation_id, user_id),
        )

        if cursor.fetchone() is None:
            raise ValueError(
                "Диалог не найден или у пользователя нет к нему доступа."
            )

        current_time = datetime.now(timezone.utc).isoformat()

        # Сохраняем сообщение.
        cursor.execute(
            """
            INSERT INTO conversation_messages (
                conversation_id,
                role,
                content,
                created_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                conversation_id,
                role,
                content.strip(),
                current_time,
            ),
        )

        message_id = cursor.lastrowid

        # Обновляем время последнего изменения диалога.
        cursor.execute(
            """
            UPDATE conversations
            SET updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                current_time,
                conversation_id,
                user_id,
            ),
        )

        connection.commit()

        return message_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_conversation_messages(
    conversation_id: int,
    user_id: int,
) -> list[ConversationMessage]:
    """Возвращает историю сообщений принадлежащего пользователю диалога."""

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()

        # Сначала проверяем владельца диалога.
        cursor.execute(
            """
            SELECT id
            FROM conversations
            WHERE id = ? AND user_id = ?
            """,
            (conversation_id, user_id),
        )

        if cursor.fetchone() is None:
            raise ValueError(
                "Диалог не найден или у пользователя нет к нему доступа."
            )

        # Получаем сообщения в порядке их создания.
        cursor.execute(
            """
            SELECT *
            FROM conversation_messages
            WHERE conversation_id = ?
            ORDER BY id
            """,
            (conversation_id,),
        )

        rows = cursor.fetchall()

    finally:
        connection.close()

    messages = []

    for row in rows:
        message_data = dict(row)

        message_data["created_at"] = datetime.fromisoformat(
            message_data["created_at"]
        )

        message = ConversationMessage.model_validate(message_data)
        messages.append(message)

    return messages


def update_conversation_status(
    conversation_id: int,
    user_id: int,
    status: str,
) -> bool:
    """Изменяет статус диалога только для его владельца."""

    allowed_statuses = {
        "collecting",
        "ready_for_confirmation",
        "confirmed",
        "cancelled",
    }

    if status not in allowed_statuses:
        raise ValueError(
            "Недопустимый статус диалога."
        )

    connection = get_connection()

    try:
        cursor = connection.cursor()

        current_time = datetime.now(timezone.utc).isoformat()

        cursor.execute(
            """
            UPDATE conversations
            SET
                status = ?,
                updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                status,
                current_time,
                conversation_id,
                user_id,
            ),
        )

        updated = cursor.rowcount > 0

        connection.commit()

        return updated

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# --------------------------------------------------------
# ------------------ Initialization -----------------------
# --------------------------------------------------------

def draft_from_row(row: sqlite3.Row) -> ProjectDraft:
    data = dict(row)
    data["collected_data"] = json.loads(data.pop("collected_data_json"))
    return ProjectDraft.model_validate(data)


def create_project_draft(user_id: int, collected_data: dict | None = None) -> ProjectDraft:
    draft = ProjectDraft(id=0, user_id=user_id, collected_data=collected_data or {})
    now = datetime.now(timezone.utc).isoformat()
    with closing(get_connection()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT id FROM project_drafts WHERE user_id = ?", (user_id,)).fetchone():
            raise ValueError("У пользователя уже есть черновик.")
        cursor = connection.execute("""
            INSERT INTO project_drafts (user_id, collected_data_json, created_at, updated_at)
            VALUES (?, ?, ?, ?)
        """, (user_id, json.dumps(draft.collected_data, ensure_ascii=False), now, now))
        draft_id = cursor.lastrowid
        connection.execute("""
            INSERT INTO conversations (draft_id, user_id, status, created_at, updated_at)
            VALUES (?, ?, 'collecting', ?, ?)
        """, (draft_id, user_id, now, now))
        return ProjectDraft(id=draft_id, user_id=user_id, collected_data=draft.collected_data,
                            created_at=now, updated_at=now)


def get_project_draft(user_id: int) -> ProjectDraft | None:
    with closing(get_connection()) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("SELECT * FROM project_drafts WHERE user_id = ?", (user_id,)).fetchone()
        return draft_from_row(row) if row else None


def get_draft_conversation(draft_id: int, user_id: int) -> Conversation | None:
    with closing(get_connection()) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("""
            SELECT c.* FROM conversations c JOIN project_drafts d ON d.id = c.draft_id
            WHERE d.id = ? AND d.user_id = ? AND c.user_id = ?
        """, (draft_id, user_id, user_id)).fetchone()
        return Conversation.model_validate(dict(row)) if row else None


def save_draft_dialog_step(draft_id: int, user_id: int, collected_data: dict,
                           messages: list[dict], status: str | None = None) -> None:
    if status not in (None, "collecting", "ready_for_confirmation"):
        raise ValueError("Недопустимый статус диалога.")
    draft = ProjectDraft(id=draft_id, user_id=user_id, collected_data=collected_data)
    now = datetime.now(timezone.utc).isoformat()
    with closing(get_connection()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("""
            SELECT c.id FROM conversations c JOIN project_drafts d ON d.id = c.draft_id
            WHERE d.id = ? AND d.user_id = ? AND c.user_id = ?
        """, (draft_id, user_id, user_id)).fetchone()
        if row is None:
            raise ValueError("Черновик не найден или недоступен.")
        for message in messages:
            msg = ConversationMessage(id=0, conversation_id=row[0], role=message["role"],
                                      content=message["content"].strip())
            connection.execute("""
                INSERT INTO conversation_messages (conversation_id, role, content, created_at)
                VALUES (?, ?, ?, ?)
            """, (row[0], msg.role, msg.content, now))
        connection.execute("UPDATE project_drafts SET collected_data_json = ?, updated_at = ? WHERE id = ?",
                           (json.dumps(draft.collected_data, ensure_ascii=False), now, draft_id))
        connection.execute("UPDATE conversations SET status = COALESCE(?, status), updated_at = ? WHERE id = ?",
                           (status, now, row[0]))


def update_project_draft(draft_id: int, user_id: int, collected_data: dict) -> ProjectDraft:
    save_draft_dialog_step(draft_id, user_id, collected_data, [])
    return get_project_draft(user_id)


def delete_project_draft(draft_id: int, user_id: int) -> bool:
    with closing(get_connection()) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if not connection.execute("SELECT id FROM project_drafts WHERE id = ? AND user_id = ?",
                                  (draft_id, user_id)).fetchone():
            return False
        connection.execute("DELETE FROM conversation_messages WHERE conversation_id IN (SELECT id FROM conversations WHERE draft_id = ?)", (draft_id,))
        connection.execute("DELETE FROM conversations WHERE draft_id = ?", (draft_id,))
        connection.execute("DELETE FROM project_drafts WHERE id = ?", (draft_id,))
        return True


def confirm_project_draft(draft_id: int, user_id: int) -> Project:
    with closing(get_connection()) as connection, connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("""
            SELECT d.*, c.id AS conversation_id, c.status AS conversation_status
            FROM project_drafts d JOIN conversations c ON c.draft_id = d.id
            WHERE d.id = ? AND d.user_id = ? AND c.user_id = ?
        """, (draft_id, user_id, user_id)).fetchone()
        if row is None or row["conversation_status"] != "ready_for_confirmation":
            raise ValueError("Черновик недоступен или не готов к подтверждению.")
        data = json.loads(row["collected_data_json"])
        project = Project(id=0, user_id=user_id, title=data.get("title"),
                          description=data.get("description"), domain=data.get("domain"),
                          deadline=data.get("deadline"), daily_available_minutes=data.get("daily_available_minutes"),
                          available_weekdays=data.get("available_weekdays"),
                          user_context=json.dumps(data.get("user_context") or {}, ensure_ascii=False), status="draft")
        cursor = connection.execute("""
            INSERT INTO projects (user_id, title, description, domain, deadline,
                daily_available_minutes, available_weekdays, user_context, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, project.title, project.description, project.domain, project.deadline.isoformat(),
              project.daily_available_minutes, json.dumps(project.available_weekdays), project.user_context, project.status))
        project.id = cursor.lastrowid
        connection.execute("""
            UPDATE conversations SET project_id = ?, draft_id = NULL, status = 'confirmed', updated_at = ?
            WHERE id = ?
        """, (project.id, datetime.now(timezone.utc).isoformat(), row["conversation_id"]))
        connection.execute("DELETE FROM project_drafts WHERE id = ?", (draft_id,))
        return project


def init_database() -> None:
    """Создаёт и подготавливает базу данных."""

    create_projects_table()
    with closing(get_connection()) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS project_analyses (
                project_id INTEGER PRIMARY KEY REFERENCES projects(id) ON DELETE CASCADE,
                result_json TEXT NOT NULL
            )
        """)
    create_tasks_table()

    create_schedules_table()
    migrate_schedule_columns()

    create_schedule_items_table()

    create_active_schedule_index()

    # Создаём таблицы для хранения диалогов.
    create_project_drafts_table()
    create_conversations_table()
    create_conversation_messages_table()


def store_project_progress(connection: sqlite3.Connection, project: Project,
                           task: Task | None, schedule: Schedule | None) -> None:
    """Сохраняет изменения в транзакции вызывающего сервиса."""
    if task is not None:
        connection.execute("""
            UPDATE tasks SET remaining_estimated_minutes = ?, status = ?, completed_at = ?
            WHERE id = ? AND project_id = ?
        """, (task.remaining_estimated_minutes, task.status,
              task.completed_at.isoformat() if task.completed_at else None, task.id, project.id))
    connection.execute("UPDATE projects SET status = ? WHERE id = ? AND user_id = ?",
                       (project.status, project.id, project.user_id))
    # Старая версия больше не отражает оставшуюся работу.
    connection.execute("""
        UPDATE schedules SET status = 'archived'
        WHERE project_id = ? AND status IN ('active', 'pending')
    """, (project.id,))
    if schedule is not None:
        cursor = connection.execute(
            "INSERT INTO schedules (project_id, status, daily_limit) VALUES (?, 'active', ?)",
            (project.id, project.daily_available_minutes)
        )
        schedule.daily_limit = project.daily_available_minutes
        schedule.id = cursor.lastrowid
        schedule.status = "active"
        connection.executemany("""
            INSERT INTO schedule_items (schedule_id, task_id, scheduled_date, planned_minutes)
            VALUES (?, ?, ?, ?)
        """, [(schedule.id, item.task_id, item.scheduled_date.isoformat(), item.planned_minutes)
              for item in schedule.items])
