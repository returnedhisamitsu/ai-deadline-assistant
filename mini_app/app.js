
const tg = window.Telegram?.WebApp;

let projects = [];
let selectedId = null;
const refreshButton = document.getElementById("refresh-button");
refreshButton.addEventListener("click", loadProjects);

const projectsScreen =
    document.getElementById("projects-screen");

const detailsScreen =
    document.getElementById("details-screen");

const projectsList =
    document.getElementById("projects-list");

const progressContainer =
    document.getElementById("project-progress");

const tasksList =
    document.getElementById("tasks-list");

const scheduleList =
    document.getElementById("schedule-list");

const domainLabels = {
    education: "Учёба",
    programming: "Программирование",
    work: "Работа",
    personal: "Личное",
    other: "Другое"
};

const statusLabels = {
    draft: "Черновик",
    active: "В работе",
    completed: "Завершён"
};

function createElement(tag, className = "", text = "") {
    const element = document.createElement(tag);

    element.className = className;
    element.textContent = text;

    return element;
}

function formatDate(value) {
    if (!value) {
        return "Не указан";
    }

    return new Date(
        `${value}T00:00:00`
    ).toLocaleDateString("ru-RU", {
        day: "numeric",
        month: "long",
        year: "numeric"
    });
}

function formatDuration(minutes) {
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;

    if (hours === 0) {
        return `${rest} мин`;
    }

    if (rest === 0) {
        return `${hours} ч`;
    }

    return `${hours} ч ${rest} мин`;
}

function getPercent(progress) {
    const value = Number(progress.progress_percent);

    if (!Number.isFinite(value)) {
        return 0;
    }

    return Math.max(0, Math.min(100, value));
}

async function fetchProjects() {
    const initData = tg?.initData;

    if (!initData) {
        throw new Error("TELEGRAM_REQUIRED");
    }

    const response = await fetch("/api/projects", {
        method: "GET",
        cache: "no-store",
        headers: {
            "Authorization": `tma ${initData}`
        }
    });

    if (response.status === 401) {
        throw new Error("AUTH_FAILED");
    }

    if (!response.ok) {
        throw new Error(
            `HTTP error: ${response.status}`
        );
    }

    const data = await response.json();

    if (!Array.isArray(data.projects)) {
        throw new Error(
            "Некорректный формат ответа сервера"
        );
    }

    return data.projects;
}

async function loadProjects() {
    refreshButton.disabled = true;
    refreshButton.textContent = "Обновляем…";
    projectsList.replaceChildren(
        createElement(
            "p",
            "empty-message",
            "Загрузка проектов..."
        )
    );

    try {
        projects = await fetchProjects();

        renderProjects();
        const selected = projects.find(data => data.project.id === selectedId);
        if (selected) {
            openProject(selected);
        } else if (selectedId !== null) {
            showProjects();
        }
        refreshButton.hidden = false;

    } catch (error) {
        console.error(
            "Ошибка загрузки проектов:",
            error
        );

        projects = [];
        refreshButton.hidden = true;
        showProjects();

        let messageText =
            "Не удалось загрузить проекты.";

        let descriptionText =
            "Проверь подключение к серверу и попробуй снова.";

        let canRetry = true;

        if (error.message === "TELEGRAM_REQUIRED") {
            messageText =
                "Открой приложение через Telegram.";

            descriptionText =
                "Для просмотра проектов необходимо запустить Mini App из бота.";

            canRetry = false;

        } else if (error.message === "AUTH_FAILED") {
            messageText =
                "Не удалось подтвердить авторизацию.";

            descriptionText =
                "Закрой Mini App и открой его заново через Telegram.";

            canRetry = false;
        }

        const card = createElement(
            "article",
            "card center"
        );

        const message = createElement(
            "p",
            "",
            messageText
        );

        const description = createElement(
            "p",
            "meta",
            descriptionText
        );

        card.append(message, description);

        if (canRetry) {
            const retryButton = createElement(
                "button",
                "primary-button",
                "Повторить попытку"
            );

            retryButton.addEventListener(
                "click",
                loadProjects
            );

            card.append(retryButton);
        }

        projectsList.replaceChildren(card);
    } finally {
        refreshButton.disabled = false;
        refreshButton.textContent = "↻ Обновить данные";
    }
}

function createProjectCard(data) {
    const { project, progress } = data;
    const percent = getPercent(progress);

    const card = createElement("article", "card");

    const top = createElement("div", "card-top");

    top.append(
        createElement(
            "span",
            "meta",
            domainLabels[project.domain] ?? "Другое"
        ),

        createElement(
            "span",
            "status",
            statusLabels[project.status] ?? project.status
        )
    );

    const progressInfo = createElement(
        "div",
        "progress-info"
    );

    progressInfo.append(
        createElement(
            "span",
            "meta",
            `Задачи: ${progress.completed_tasks}/${progress.total_tasks}`
        ),

        createElement(
            "span",
            "progress-value",
            `${percent}%`
        )
    );

    const track = createElement("div", "progress-track");
    const fill = createElement("div", "progress-fill");

    fill.style.width = `${percent}%`;

    track.append(fill);

    const button = createElement(
        "button",
        "primary-button",
        "Открыть проект"
    );

    button.addEventListener("click", () => {
        openProject(data);
    });

    card.append(
        top,

        createElement(
            "h3",
            "project-name",
            project.title
        ),

        createElement(
            "p",
            "meta",
            `Дедлайн: ${formatDate(project.deadline)}`
        ),

        progressInfo,
        track,
        button
    );

    return card;
}

function renderProjects() {
    projectsList.replaceChildren();

    if (projects.length === 0) {
        projectsList.append(
            createElement(
                "p",
                "empty-message",
                "У вас пока нет проектов."
            )
        );

        return;
    }

    for (const data of projects) {
        projectsList.append(createProjectCard(data));
    }
}

function renderProgress(project, progress) {
    const percent = getPercent(progress);

    const card = createElement("article", "card center");

    const circle = createElement(
        "div",
        "progress-circle"
    );

    circle.style.setProperty(
        "--progress",
        `${percent}%`
    );

    circle.append(
        createElement(
            "div",
            "progress-circle-inner",
            `${percent}%`
        )
    );

    card.append(
        circle,

        createElement(
            "p",
            "",
            `Выполнено ${progress.completed_tasks} из ${progress.total_tasks} задач`
        ),

        createElement(
            "p",
            "meta",
            `Дедлайн: ${formatDate(project.deadline)}`
        ),

        createElement(
            "p",
            "meta",
            `Доступно: ${formatDuration(project.daily_available_minutes)} в день`
        )
    );

    progressContainer.replaceChildren(card);
}

function renderTasks(tasks) {
    tasksList.replaceChildren();

    if (tasks.length === 0) {
        tasksList.append(
            createElement(
                "p",
                "empty-message",
                "Задач пока нет."
            )
        );

        return;
    }

    for (const task of tasks) {
        const completed = task.status === "completed";

        const card = createElement(
            "article",
            completed
                ? "card task task-completed"
                : "card task"
        );

        const content = createElement("div");

        content.append(
            createElement(
                "p",
                "task-name",
                task.title
            ),

            createElement(
                "p",
                "meta",
                formatDuration(task.estimated_minutes)
            )
        );

        card.append(
            createElement(
                "div",
                "task-icon",
                completed ? "✓" : "○"
            ),

            content
        );

        tasksList.append(card);
    }
}

function renderSchedule(schedule, tasks) {
    scheduleList.replaceChildren();

    if (!schedule || schedule.days.length === 0) {
        scheduleList.append(
            createElement(
                "p",
                "empty-message",
                "Расписание пока отсутствует."
            )
        );

        return;
    }

    const tasksById = new Map(
        tasks.map(task => [task.id, task])
    );

    for (const day of schedule.days) {
        const card = createElement("article", "card");

        card.append(
            createElement(
                "p",
                "schedule-date",
                formatDate(day.date)
            )
        );

        for (const item of day.items) {
            const task = tasksById.get(item.task_id);

            const row = createElement(
                "div",
                "schedule-item"
            );

            row.append(
                createElement(
                    "span",
                    "",
                    task?.title ?? "Неизвестная задача"
                ),

                createElement(
                    "span",
                    "schedule-minutes",
                    formatDuration(item.planned_minutes)
                )
            );

            card.append(row);
        }

        scheduleList.append(card);
    }
}

function openProject(data) {
    selectedId = data.project.id;
    const { project, tasks, schedule, progress } = data;

    document.getElementById("project-title")
        .textContent = project.title;

    document.getElementById("project-description")
        .textContent = project.description;

    renderProgress(project, progress);
    renderTasks(tasks);
    renderSchedule(schedule, tasks);

    projectsScreen.hidden = true;
    detailsScreen.hidden = false;

    tg?.BackButton?.show();

    window.scrollTo(0, 0);
}

function showProjects() {
    selectedId = null;
    detailsScreen.hidden = true;
    projectsScreen.hidden = false;

    tg?.BackButton?.hide();

    window.scrollTo(0, 0);
}

document.getElementById("back-button")
    .addEventListener("click", showProjects);

tg?.BackButton?.onClick(showProjects);

tg?.ready();
tg?.expand();

loadProjects();
