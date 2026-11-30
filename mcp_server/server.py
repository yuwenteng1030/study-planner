"""study-planner 的 MCP server（最小版）：讓 Claude 看今天的題目、幫你打勾。

在 Claude Desktop／Claude Code 裡說「今天要做哪幾題？」或「我做完 Two Sum 了，花 25 分鐘」，
Claude 會呼叫這裡的工具。讀寫的是網頁同一份 ``study.db``，邏輯也走同一個 ``db/repositories.py``：
在這裡打勾，今日任務頁與學習地圖會跟著變。

只有兩個工具：

- ``get_today``：只讀。今天的題目、過期沒做的、進度。**不觸發重排**——重排會改計畫，
  讀取工具不該寫資料；打開今日任務頁時照舊會重排。
- ``mark_done``：寫入。跟地圖上按「我 submit 過了」是同一支函式，按兩次不會變兩筆。
  Claude 呼叫寫入工具前，Claude 那邊會先問你要不要允許。

執行（stdio，由 Claude 自己啟動，不用另外開）::

    /path/to/study-planner/.venv/bin/python /path/to/study-planner/mcp_server/server.py

**stdout 是 MCP 的通訊管道**，這個行程裡任何 ``print`` 都會弄壞連線；要除錯請寫到 stderr。
"""

from __future__ import annotations

import datetime as _dt
import sys
import threading
from pathlib import Path

# 直接用路徑執行時（Claude 的設定就是這樣寫），sys.path 只有 mcp_server/，找不到 core/、db/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402
from mcp_types import ToolAnnotations  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from api.deps import get_current_user, is_demo  # noqa: E402
from db import repositories as repo  # noqa: E402
from db.models import PlanItem, Task, TaskCompletion  # noqa: E402
from db.session import session_scope  # noqa: E402

#: 跟今日任務頁的「實際花了幾分鐘？」同一個範圍
MAX_MINUTES = repo.ADVENTURE_MAX_MINUTES

#: 題名對到太多題時，列出幾個讓 Claude 回頭問你
MAX_CANDIDATES = 8

#: MCP 在背景執行緒跑工具，Claude 可能同時送兩個打勾。「做過了沒」是先讀再寫，
#: 不排隊的話兩個都看到「還沒做」，計畫外完成就記成兩筆。單人用，排隊沒有代價
_WRITE_LOCK = threading.Lock()

_RESULT_TEXT = {
    "plan": "已在進行中的計畫裡打勾（今日任務頁同步）",
    "extra": "不在進行中的計畫裡，記成計畫外完成（學習地圖同步）",
    "already": "這一題之前就做完了，沒有重複記錄",
}


# ---------------------------------------------------------------------------
# 工具的本體：只吃 session，測試直接呼叫
# ---------------------------------------------------------------------------


def _item_dict(item: PlanItem) -> dict:
    task = item.task
    return {
        "task_id": task.id,
        "title": task.title,
        "topic": task.topic.name,
        "difficulty": task.difficulty,
        "est_minutes": task.est_minutes,
        "status": item.status,
        "actual_minutes": item.actual_minutes,
        "scheduled_date": item.scheduled_date.isoformat(),
        "url": task.url,
    }


def today_overview(session: Session, user_id: int) -> dict:
    """今天的題目、過期沒做的、進度、正在計時的題目。不寫任何資料。"""
    today = repo.user_today(session, user_id)
    plan = repo.load_active_plan(session, user_id)
    adventure = repo.load_adventure(session, user_id)
    timer = None
    if adventure is not None:
        timer = {
            "task_id": adventure.task_id,
            "title": session.get(Task, adventure.task_id).title,
            "minutes_so_far": repo.adventure_minutes_of(adventure),
            "paused": adventure.paused_at is not None,
        }
    if plan is None:
        return {"date": today.isoformat(), "has_plan": False, "timer": timer,
                "message": "目前沒有進行中的計畫，請先到網頁的「今日任務」排一份。"}

    items = sorted(
        (i for i in plan.items if i.status != "skipped"),
        key=lambda i: (i.scheduled_date, i.order_in_day),
    )
    progress = repo.progress_summary(plan, today)
    return {
        "date": today.isoformat(),
        "has_plan": True,
        "plan_end_date": (plan.start_date + _dt.timedelta(days=plan.days - 1)).isoformat(),
        "today": [_item_dict(i) for i in items if i.scheduled_date == today],
        # 網頁一打開就會重排，這裡不重排，所以把過期沒做的列出來，不讓它們消失
        "overdue": [_item_dict(i) for i in items if i.scheduled_date < today and i.status == "todo"],
        "progress": {k: progress[k] for k in ("today_done", "today_total", "overall_done", "overall_total")},
        "timer": timer,
    }


def resolve_task(session: Session, task: str) -> Task:
    """把 Claude 給的題號或題名換成一題。對不到或對到好幾題就丟 ``ToolError``，不猜。

    題名比對不分大小寫：先找完全一樣的，沒有才找「包含這段文字」的。
    """
    text = task.strip()
    if not text:
        raise ToolError("請給題號（task_id）或題名。")
    # isascii："²"、"①" 也算 isdigit，int() 卻轉不了；長度：太大的數字 SQLite 會溢位
    if text.isascii() and text.isdigit():
        found = session.get(Task, int(text)) if len(text) <= 9 else None
        if found is None:
            raise ToolError(f"沒有 task_id={text} 這一題。可以先呼叫 get_today 看今天的題號。")
        return found

    needle = text.casefold()
    tasks = session.scalars(select(Task).order_by(Task.id)).all()
    exact = [t for t in tasks if t.title.casefold() == needle]
    matches = exact or [t for t in tasks if needle in t.title.casefold()]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise ToolError(f"題庫裡找不到題名含「{text}」的題目。請確認題名，或改給 task_id。")
    listed = "、".join(f"{t.title}（task_id={t.id}）" for t in matches[:MAX_CANDIDATES])
    more = f" 等 {len(matches)} 題" if len(matches) > MAX_CANDIDATES else ""
    raise ToolError(f"「{text}」對到好幾題：{listed}{more}。請問使用者是哪一題，再用 task_id 打勾。")


def _recorded_minutes(session: Session, user_id: int, task_id: int, result: str) -> int | None:
    """剛剛寫進資料庫的實際分鐘數（讓 Claude 回報的是真的存下來的值）。"""
    if result == "plan":
        plan = repo.load_active_plan(session, user_id)
        item = next((i for i in plan.items if i.task_id == task_id and i.status == "done"), None)
        return item.actual_minutes if item is not None else None
    if result == "extra":
        row = session.scalars(
            select(TaskCompletion)
            .where(TaskCompletion.user_id == user_id, TaskCompletion.task_id == task_id)
            .order_by(TaskCompletion.id.desc())
        ).first()
        return row.actual_minutes if row is not None else None
    return None


def mark_task_done(session: Session, user_id: int, task: str, actual_minutes: int | None = None) -> dict:
    """把一題標成完成。跟地圖的「我 submit 過了」同一支函式，所以跟網頁的行為一致。"""
    # bool 是 int 的子類別：JSON 的 true 會被當成 1 分鐘，弄髒估時校正
    if isinstance(actual_minutes, bool):
        raise ToolError("actual_minutes 要是分鐘數（整數），不是 true／false。")
    if actual_minutes is not None and not 0 <= actual_minutes <= MAX_MINUTES:
        raise ToolError(f"實際分鐘數要在 0～{MAX_MINUTES} 之間，收到 {actual_minutes}。")
    found = resolve_task(session, task)
    repo.ensure_user(session, user_id)
    adventure = repo.load_adventure(session, user_id)
    timed = adventure is not None and adventure.task_id == found.id
    result = repo.mark_task_done_for_user(session, user_id, found.id, actual_minutes)
    session.flush()
    # 這次沒給分鐘數也沒計時：資料庫裡可能還留著取消完成前的舊值（那是觀測值，刻意保留），
    # 但這次沒記任何東西，回報 None，免得 Claude 說「記了 25 分鐘」
    recorded = (
        _recorded_minutes(session, user_id, found.id, result)
        if actual_minutes is not None or timed else None
    )
    return {
        "task_id": found.id,
        "title": found.title,
        "result": result,
        "message": _RESULT_TEXT[result],
        "recorded_minutes": recorded,
    }


# ---------------------------------------------------------------------------
# MCP 包裝
# ---------------------------------------------------------------------------

server = MCPServer(
    name="study-planner",
    title="study-planner 學習計畫",
    instructions=(
        "這是使用者自己的 HackerRank 練習計畫。問今天要做什麼、進度如何時呼叫 get_today。"
        "使用者說做完某一題時呼叫 mark_done；題名對到好幾題時，工具會列出候選，"
        "請問使用者是哪一題，不要自己挑。使用者沒說花了多久就不要填 actual_minutes，"
        "不要用預估時間代替（那會弄髒估時校正的資料）。"
    ),
)


@server.tool(
    title="今天的題目",
    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
)
def get_today() -> dict:
    """看今天排了哪些題目（含題號、主題、難度、預估分鐘、是否完成）、過期還沒做的題目、
    今天與整份計畫的進度，以及目前正在計時的題目。不會改任何資料。"""
    with session_scope() as session:
        return today_overview(session, get_current_user())


@server.tool(
    title="標記題目完成",
    annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
    ),
)
def mark_done(task: str, actual_minutes: int | None = None) -> dict:
    """把一題標成完成（等於在網頁上打勾）。

    Args:
        task: 題號（task_id，例如 "12"）或題名（例如 "Two Sum"，不分大小寫，可只給一部分）。
        actual_minutes: 使用者說實際花了幾分鐘才填（0～600）。沒說就不要填：
            有在網頁上計時會自動用計時的分鐘數，沒計時就不記。
    """
    with _WRITE_LOCK, session_scope() as session:
        return mark_task_done(session, get_current_user(), task, actual_minutes)


def main() -> None:
    if is_demo():
        # 展示版的身分存在瀏覽器分頁裡，MCP 拿不到；硬跑會寫進別的帳號
        sys.exit("STUDY_PLANNER_DEMO 開著：MCP server 只給單人模式用。")
    server.run("stdio")


if __name__ == "__main__":
    main()
