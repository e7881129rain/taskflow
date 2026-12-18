"""TaskFlow 命令列介面 (CLI)"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from taskflow.exceptions import TaskFlowError
from taskflow.repository import JsonTaskRepository
from taskflow.service import TaskService

DEFAULT_DATA_PATH = "data/tasks.json"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskflow",
        description="TaskFlow v1 - 輕量級任務管理工具",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ---- add ----
    p_add = sub.add_parser("add", help="新增任務")
    p_add.add_argument("title", help="任務標題")
    p_add.add_argument("-d", "--description", default="", help="任務描述")
    p_add.add_argument(
        "-p",
        "--priority",
        choices=["low", "medium", "high"],
        default="medium",
        help="優先級",
    )
    p_add.add_argument("--due", default=None, help="到期日 YYYY-MM-DD")
    p_add.add_argument("--owner", default="", help="建立者 ID")
    p_add.add_argument("--assignee", default=None, help="指派者 ID")

    # ---- list ----
    p_list = sub.add_parser("list", help="列出任務")
    p_list.add_argument(
        "-s", "--status", choices=["todo", "in_progress", "done", "archived"],
        help="依狀態篩選",
    )
    p_list.add_argument(
        "-p", "--priority", choices=["low", "medium", "high"],
        help="依優先級篩選",
    )
    p_list.add_argument(
        "--keyword", default=None, help="關鍵字，比對標題與描述（由服務層驗證，不區分大小寫）",
    )
    p_list.add_argument(
        "--due-status", default=None, help="到期日狀態：none/overdue/today/upcoming（由服務層驗證）",
    )
    p_list.add_argument(
        "--as-of", default=None, help="基準日期 YYYY-MM-DD，預設為今日（由服務層驗證）",
    )
    p_list.add_argument(
        "--include-archived", "--archived",
        action="store_true", dest="include_archived",
        help="包含已封存任務",
    )
    p_list.add_argument(
        "--sort-by", default=None, help="排序欄位：due/priority/created/updated（由服務層驗證）",
    )
    p_list.add_argument(
        "--sort-order", default=None, help="排序方向：asc/desc（由服務層驗證）",
    )
    p_list.add_argument(
        "--stats",
        action="store_true",
        help="僅顯示統計資訊",
    )
    p_list.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="輸出格式：text（預設）或 json",
    )

    # ---- toggle ----
    p_toggle = sub.add_parser("toggle", help="切換任務狀態")
    p_toggle.add_argument("id", help="任務 ID")

    # ---- status ----
    p_status = sub.add_parser("status", help="直接設定任務狀態")
    p_status.add_argument("id", help="任務 ID")
    p_status.add_argument(
        "to",
        choices=["todo", "in_progress", "done", "archived"],
        help="目標狀態",
    )

    # ---- update ----
    p_update = sub.add_parser("update", help="編輯任務")
    p_update.add_argument("id", help="任務 ID")
    p_update.add_argument("--title", default=None, help="新標題")
    p_update.add_argument("--description", default=None, help="新描述")
    p_update.add_argument(
        "--priority", choices=["low", "medium", "high"], default=None,
        help="新優先級",
    )
    due_group = p_update.add_mutually_exclusive_group()
    due_group.add_argument("--due", default=None, help="新到期日 YYYY-MM-DD")
    due_group.add_argument(
        "--clear-due", action="store_true", help="清除目前的到期日"
    )
    p_update.add_argument("--assignee", default=None, help="新指派者 ID")

    # ---- delete (soft) ----
    p_delete = sub.add_parser("delete", help="封存任務（軟刪除）")
    p_delete.add_argument("id", help="任務 ID")

    # ---- hard-delete ----
    p_hard = sub.add_parser("hard-delete", help="完全刪除任務（需 --confirm）")
    p_hard.add_argument("id", help="任務 ID")
    p_hard.add_argument(
        "--confirm",
        action="store_true",
        help="確認硬刪除",
    )

    return parser


def _format_task(task) -> str:
    due = task.due_date or "-"
    return (
        f"[{task.id}] {task.title} | status={task.status} | priority={task.priority} | "
        f"due={due} | owner={task.owner_id or '-'} | assignee={task.assignee_id or '-'} | "
        f"created={task.created_at} | updated={task.updated_at}"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        repo = JsonTaskRepository(DEFAULT_DATA_PATH)
        service = TaskService(repo)

        if args.command == "add":
            task = service.create_task(
                title=args.title,
                description=args.description,
                priority=args.priority,
                due_date=args.due,
                owner_id=args.owner,
                assignee_id=args.assignee,
            )
            print(f"已建立任務：{_format_task(task)}")
            return 0

        if args.command == "list":
            if args.stats:
                stats = service.get_statistics()
                print(
                    f"總數={stats['total']} | 待辦={stats['todo']} | "
                    f"進行中={stats['in_progress']} | 已完成={stats['done']} | "
                    f"封存={stats['archived']} | 完成率={stats['completion_rate']}%"
                )
                return 0
            tasks = service.list_tasks(
                status=args.status,
                priority=args.priority,
                include_archived=args.include_archived,
                keyword=args.keyword,
                due_status=args.due_status,
                as_of=args.as_of,
                sort_by=args.sort_by,
                sort_order=args.sort_order,
            )
            if args.format == "json":
                print(json.dumps([t.to_dict() for t in tasks], ensure_ascii=False, indent=2))
                return 0
            if not tasks:
                print("無符合條件的任務")
                return 0
            for t in tasks:
                print(_format_task(t))
            print(f"\n共 {len(tasks)} 筆任務")
            return 0

        if args.command == "toggle":
            task = service.toggle_status(args.id)
            print(f"狀態已切換：{_format_task(task)}")
            return 0

        if args.command == "status":
            task = service.set_status(args.id, args.to)
            print(f"狀態已設定：{_format_task(task)}")
            return 0

        if args.command == "update":
            task = service.update_task(
                task_id=args.id,
                title=args.title,
                description=args.description,
                priority=args.priority,
                due_date=args.due,
                assignee_id=args.assignee,
                clear_due_date=args.clear_due,
            )
            print(f"任務已更新：{_format_task(task)}")
            return 0

        if args.command == "delete":
            task = service.soft_delete(args.id)
            print(f"任務已封存（軟刪除）：{_format_task(task)}")
            return 0

        if args.command == "hard-delete":
            ok = service.hard_delete(args.id, confirm=args.confirm)
            if ok:
                print(f"任務已完全刪除：{args.id}")
                return 0
            else:
                print(f"找不到任務：{args.id}", file=sys.stderr)
                return 1

    except TaskFlowError as exc:
        print(f"錯誤：{exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 - CLI 最外層兜底
        print(f"發生未預期錯誤：{exc}", file=sys.stderr)
        return 1

    return 1


if __name__ == "__main__":
    sys.exit(main())