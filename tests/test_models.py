"""測試資料模型：Task 與 User"""

import unittest
from datetime import datetime

from taskflow.models import Task, User


class TestTaskModel(unittest.TestCase):
    def test_create_task_with_defaults(self):
        task = Task(title="測試任務")
        self.assertEqual(task.title, "測試任務")
        self.assertEqual(task.status, "todo")
        self.assertEqual(task.priority, "medium")
        self.assertIsNotNone(task.id)
        self.assertIsNotNone(task.created_at)
        self.assertIsNotNone(task.updated_at)
        # created_at 與 updated_at 在建立時幾乎同時（微秒級差異）
        self.assertIsNotNone(task.created_at)
        self.assertIsNotNone(task.updated_at)
        self.assertLessEqual(abs(
            datetime.fromisoformat(task.created_at).timestamp() -
            datetime.fromisoformat(task.updated_at).timestamp()
        ), 1.0)

    def test_to_dict_and_from_dict_roundtrip(self):
        original = Task(
            title="圓 trip 測試",
            description="描述",
            status="done",
            priority="high",
            owner_id="u1",
            assignee_id="u2",
            due_date="2025-12-31",
        )
        data = original.to_dict()
        restored = Task.from_dict(data)
        self.assertEqual(restored.id, original.id)
        self.assertEqual(restored.title, original.title)
        self.assertEqual(restored.status, original.status)
        self.assertEqual(restored.created_at, original.created_at)

    def test_from_dict_ignores_unknown_fields(self):
        data = {
            "id": "abc123",
            "title": "僅保留已知欄位",
            "status": "todo",
            "malicious_field": "should be ignored",
            "created_at": "2025-01-01T00:00:00+00:00",
        }
        task = Task.from_dict(data)
        self.assertEqual(task.id, "abc123")
        self.assertEqual(task.title, "僅保留已知欄位")
        self.assertFalse(hasattr(task, "malicious_field"))

    def test_touch_updates_updated_at(self):
        task = Task(title="touch 測試")
        before = task.updated_at
        task.touch()
        self.assertNotEqual(task.updated_at, before)

    def test_user_model(self):
        user = User(id="u1", email="a@b.com", name="Alice", role="admin")
        self.assertEqual(user.role, "admin")
        user2 = User(id="u2", email="c@d.com", name="Bob")
        self.assertEqual(user2.role, "member")


if __name__ == "__main__":
    unittest.main()