"""Local task panel and API."""
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from jarvis_reminders import connect

router = APIRouter()


def local_request(request):
    origin = request.headers.get("origin")
    if origin and origin != f"{request.url.scheme}://{request.url.netloc}":
        raise HTTPException(403, "请从本机任务面板访问。")


@router.get("/jarvis/tasks", response_class=HTMLResponse)
def panel():
    return HTMLResponse(
        Path(__file__).with_name("task-panel.html").read_text(encoding="utf-8"),
        headers={"Content-Security-Policy": "frame-ancestors 'self' file:"},
    )


@router.get("/jarvis/api/tasks")
def list_tasks(request: Request):
    local_request(request)
    with closing(connect()) as db:
        rows = db.execute(
            "SELECT id,title,due,daily,completed,announced FROM reminders ORDER BY due='',due,id"
        ).fetchall()
    return [dict(zip(("id", "title", "due", "daily", "completed", "announced"), row))
            for row in rows]


class NewTask(BaseModel):
    title: str = Field(min_length=1, max_length=200)


@router.post("/jarvis/api/tasks", status_code=201)
def add_task(task: NewTask, request: Request):
    local_request(request)
    title = task.title.strip()
    if not title:
        raise HTTPException(422, "请输入任务名称。")
    with closing(connect()) as db, db:
        task_id = db.execute("INSERT INTO reminders(due,title,daily) VALUES('',?,0)", (title,)).lastrowid
    return {"id": task_id}


class Completion(BaseModel):
    completed: bool


@router.patch("/jarvis/api/tasks/{task_id}")
def complete_task(task_id: int, change: Completion, request: Request):
    local_request(request)
    with closing(connect()) as db, db:
        if not db.execute("UPDATE reminders SET completed=? WHERE id=?",
                          (change.completed, task_id)).rowcount:
            raise HTTPException(404, "任务不存在。")
    return {"completed": change.completed}
