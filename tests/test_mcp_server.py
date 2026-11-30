"""MCP server（最小版）：看今天的題目、打勾。

工具本體只吃 session，大部分直接呼叫；最後兩個測試透過真的 MCP client（in-process）
確認工具有註冊、唯讀標記正確、錯誤會變成 Claude 讀得到的訊息而不是整個連線掛掉。
"""

from __future__ import annotations

import asyncio
import datetime as _dt

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from sqlalchemy import func, select

from core import clock
from core.planner import build_plan
from core.scoring import JDStats, UserContext
from db import repositories as repo
from db.models import ActiveAdventure, PlanItem, Task, TaskCompletion
from mcp_server.server import mark_task_done, resolve_task, today_overview


def _plan(session, *, start: _dt.date | None = None, days: int = 2):
    repo.ensure_user(session, 1)
    start = start or repo.user_today(session, 1)
    core_plan = build_plan(
        topics=repo.load_topic_nodes(session), tasks=repo.load_task_inputs(session),
        start_date=start, days=days, daily_minutes=60, user=UserContext(), jd=JDStats(),
    )
    return repo.create_plan(session, user_id=1, goal_text="t", parsed_goal={}, start_date=start,
                            days=days, daily_minutes=60, core_plan=core_plan)


def _todays_items(session, plan) -> list[PlanItem]:
    today = repo.user_today(session, 1)
    return [i for i in plan.items if i.scheduled_date == today]


def _task_not_in(plan, session) -> Task:
    planned = {i.task_id for i in plan.items}
    return next(t for t in session.scalars(select(Task).order_by(Task.id)) if t.id not in planned)


# ---------------------------------------------------------------------------
# get_today
# ---------------------------------------------------------------------------


def test_no_plan_says_so(db_session) -> None:
    repo.ensure_user(db_session, 1)
    out = today_overview(db_session, 1)
    assert out["has_plan"] is False and "今日任務" in out["message"]


def test_lists_todays_tasks_and_progress(db_session) -> None:
    plan = _plan(db_session)
    todays = _todays_items(db_session, plan)
    out = today_overview(db_session, 1)
    assert [t["task_id"] for t in out["today"]] == [i.task_id for i in todays]
    assert out["today"][0]["title"] == todays[0].task.title
    assert out["overdue"] == []
    assert out["progress"]["today_total"] == len(todays) and out["progress"]["today_done"] == 0
    assert out["timer"] is None


def test_reading_does_not_replan(db_session) -> None:
    """過期沒做的題目要列出來，而且讀取不能把它們挪到今天（重排是寫入，留給網頁）。"""
    yesterday = repo.user_today(db_session, 1) - _dt.timedelta(days=1)
    plan = _plan(db_session, start=yesterday, days=3)
    late = [i for i in plan.items if i.scheduled_date == yesterday]
    out = today_overview(db_session, 1)
    assert {t["task_id"] for t in out["overdue"]} == {i.task_id for i in late}
    db_session.expire_all()
    assert all(i.scheduled_date == yesterday for i in late)
    assert plan.last_replanned_on is None


def test_shows_the_running_timer(db_session) -> None:
    item = _plan(db_session).items[0]
    repo.start_adventure(db_session, 1, item.task_id)
    db_session.get(ActiveAdventure, 1).started_at = clock.utc_now() - _dt.timedelta(minutes=9.5)
    timer = today_overview(db_session, 1)["timer"]
    assert timer == {"task_id": item.task_id, "title": item.task.title, "minutes_so_far": 10, "paused": False}


# ---------------------------------------------------------------------------
# mark_done
# ---------------------------------------------------------------------------


def test_marks_a_plan_item_by_title_with_minutes(db_session) -> None:
    item = _todays_items(db_session, _plan(db_session))[0]
    out = mark_task_done(db_session, 1, f"  {item.task.title.upper()} ", 25)
    assert out["result"] == "plan" and out["recorded_minutes"] == 25
    assert item.status == "done" and item.actual_minutes == 25


def test_marking_twice_does_not_double_count(db_session) -> None:
    item = _plan(db_session).items[0]
    mark_task_done(db_session, 1, str(item.task_id), 20)
    again = mark_task_done(db_session, 1, str(item.task_id), 30)
    assert again["result"] == "already"
    assert item.actual_minutes == 20
    assert db_session.scalar(select(func.count()).select_from(TaskCompletion)) == 0


def test_task_outside_the_plan_is_recorded_as_extra(db_session) -> None:
    plan = _plan(db_session)
    other = _task_not_in(plan, db_session)
    out = mark_task_done(db_session, 1, str(other.id), 12)
    assert out["result"] == "extra" and out["recorded_minutes"] == 12
    assert other.id in repo.load_map_done_task_ids(db_session, 1)


def test_without_minutes_the_timer_is_used(db_session) -> None:
    item = _plan(db_session).items[0]
    repo.start_adventure(db_session, 1, item.task_id)
    db_session.get(ActiveAdventure, 1).started_at = clock.utc_now() - _dt.timedelta(minutes=17.5)
    out = mark_task_done(db_session, 1, str(item.task_id))
    assert out["recorded_minutes"] == 18
    assert repo.load_adventure(db_session, 1) is None


def test_without_minutes_or_timer_nothing_is_invented(db_session) -> None:
    """沒說花多久就不記，不能拿預估時間頂替：估時校正會把它當成真的。"""
    item = _plan(db_session).items[0]
    assert mark_task_done(db_session, 1, str(item.task_id))["recorded_minutes"] is None
    assert item.actual_minutes is None


def test_ambiguous_title_lists_candidates_and_writes_nothing(db_session) -> None:
    _plan(db_session)
    with pytest.raises(ToolError, match="對到好幾題"):
        mark_task_done(db_session, 1, "a", 10)
    assert repo.load_completed_task_ids_for_user(db_session, 1) == set()


def test_exact_title_wins_over_partial_matches(db_session) -> None:
    titles = [t.title for t in db_session.scalars(select(Task))]
    # 找一個同時是別題題名一部分的題名，例如某題叫 "X"、另一題叫 "X II"
    title = next((a for a in titles if any(a != b and a.casefold() in b.casefold() for b in titles)), None)
    if title is None:
        pytest.skip("題庫裡沒有題名互相包含的題目")
    assert resolve_task(db_session, title.lower()).title == title


@pytest.mark.parametrize("text", ["", "   ", "999999", "99999999999999999999999", "²", "no such problem zzz"])
def test_unknown_task_is_an_error(db_session, text: str) -> None:
    with pytest.raises(ToolError):
        resolve_task(db_session, text)


@pytest.mark.parametrize("minutes", [-1, repo.ADVENTURE_MAX_MINUTES + 1])
def test_minutes_out_of_range_are_rejected(db_session, minutes: int) -> None:
    item = _plan(db_session).items[0]
    with pytest.raises(ToolError, match="分鐘"):
        mark_task_done(db_session, 1, str(item.task_id), minutes)
    assert item.status == "todo"


def test_true_is_not_one_minute(db_session) -> None:
    item = _plan(db_session).items[0]
    with pytest.raises(ToolError, match="true"):
        mark_task_done(db_session, 1, str(item.task_id), True)
    assert item.status == "todo"


def test_old_minutes_are_not_reported_as_new(db_session) -> None:
    """取消完成會保留舊的分鐘數；這次沒說花多久、也沒計時，就不能回報成「記了 25 分鐘」。"""
    item = _plan(db_session).items[0]
    mark_task_done(db_session, 1, str(item.task_id), 25)
    repo.mark_task_undone_for_user(db_session, 1, item.task_id)
    assert mark_task_done(db_session, 1, str(item.task_id))["recorded_minutes"] is None


# ---------------------------------------------------------------------------
# 透過真的 MCP client
# ---------------------------------------------------------------------------


def test_tools_are_registered_with_the_right_hints(seeded_app_db) -> None:
    from mcp import Client

    from mcp_server.server import server

    async def go():
        async with Client(server) as client:
            return (await client.list_tools()).tools

    tools = {t.name: t for t in asyncio.run(go())}
    assert set(tools) == {"get_today", "mark_done"}
    assert tools["get_today"].annotations.read_only_hint is True
    assert tools["mark_done"].annotations.read_only_hint is False
    assert tools["mark_done"].annotations.destructive_hint is False


def test_tool_errors_reach_claude_as_messages(seeded_app_db) -> None:
    from mcp import Client

    from mcp_server.server import server

    async def go():
        async with Client(server) as client:
            return await client.call_tool("mark_done", {"task": "no such problem zzz"})

    result = asyncio.run(go())
    assert result.is_error
    assert "找不到" in result.content[0].text


def test_ambiguous_call_through_the_client_writes_nothing(seeded_app_db) -> None:
    """走完整的路（session_scope 的 commit／rollback）：對到好幾題的呼叫不能留下任何完成紀錄。"""
    from mcp import Client

    from db.session import session_scope
    from mcp_server.server import server

    def done_ids():
        with session_scope() as session:
            return repo.load_completed_task_ids_for_user(session, 1)

    before = done_ids()

    async def go():
        async with Client(server) as client:
            return await client.call_tool("mark_done", {"task": "a", "actual_minutes": 10})

    result = asyncio.run(go())
    assert result.is_error and "對到好幾題" in result.content[0].text
    assert done_ids() == before
