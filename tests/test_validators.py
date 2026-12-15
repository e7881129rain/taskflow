"""測試輸入驗證與防呆規則"""

import unittest

from taskflow.exceptions import InvalidInputError, InvalidStateTransitionError
from taskflow.validators import (
    validate_description,
    validate_due_date,
    validate_priority,
    validate_state_transition,
    validate_status,
    validate_title,
    validate_user_id,
)


class TestValidateTitle(unittest.TestCase):
    def test_valid_title(self):
        self.assertEqual(validate_title("Hello"), "Hello")

    def test_title_with_surrounding_whitespace(self):
        self.assertEqual(validate_title("  Hello  "), "Hello")

    def test_empty_title_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_title("")

    def test_whitespace_only_title_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_title("   ")

    def test_none_title_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_title(None)

    def test_title_too_long_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_title("x" * 101)

    def test_title_exactly_100_chars_ok(self):
        self.assertEqual(len(validate_title("x" * 100)), 100)


class TestValidateDescription(unittest.TestCase):
    def test_none_description_returns_none(self):
        self.assertIsNone(validate_description(None))

    def test_empty_description_returns_none(self):
        self.assertIsNone(validate_description(""))

    def test_valid_description(self):
        self.assertEqual(validate_description("OK"), "OK")


class TestValidateDueDate(unittest.TestCase):
    def test_valid_date(self):
        self.assertEqual(validate_due_date("2025-12-31"), "2025-12-31")

    def test_none_date_returns_none(self):
        self.assertIsNone(validate_due_date(None))

    def test_invalid_date_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_due_date("not-a-date")

    def test_wrong_format_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_due_date("31-12-2025")

    def test_compact_date_format_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_due_date("20251231")

    def test_due_date_type_error_raises(self):
        # 傳入非字串（例如整數）應轉拋 InvalidInputError，不應原始 TypeError 外洩
        with self.assertRaises(InvalidInputError):
            validate_due_date(12345)


class TestValidateStateTransition(unittest.TestCase):
    def test_todo_to_in_progress_ok(self):
        validate_state_transition("todo", "in_progress")

    def test_in_progress_to_done_ok(self):
        validate_state_transition("in_progress", "done")

    def test_done_to_archived_ok(self):
        validate_state_transition("done", "archived")

    def test_done_to_in_progress_ok(self):
        # done 可轉回 in_progress（符合 todo ↔ in_progress ↔ done）
        validate_state_transition("done", "in_progress")

    def test_todo_to_done_ok(self):
        validate_state_transition("todo", "done")

    def test_archived_cannot_transition_anywhere(self):
        with self.assertRaises(InvalidStateTransitionError):
            validate_state_transition("archived", "todo")

    def test_invalid_transition_raises(self):
        with self.assertRaises(InvalidStateTransitionError):
            validate_state_transition("done", "todo")


class TestValidatePriority(unittest.TestCase):
    def test_valid_priorities(self):
        for p in ("low", "medium", "high"):
            self.assertEqual(validate_priority(p), p)

    def test_invalid_priority_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_priority("urgent")

    def test_non_string_priority_raises(self):
        for value in (None, 1, []):
            with self.subTest(value=value):
                with self.assertRaises(InvalidInputError):
                    validate_priority(value)  # type: ignore[arg-type]


class TestValidateStatus(unittest.TestCase):
    def test_valid_statuses(self):
        for status in ("todo", "in_progress", "done", "archived"):
            self.assertEqual(validate_status(status), status)

    def test_invalid_status_raises(self):
        with self.assertRaises(InvalidInputError):
            validate_status("unknown")

    def test_non_string_status_raises(self):
        for value in (None, 1, []):
            with self.subTest(value=value):
                with self.assertRaises(InvalidInputError):
                    validate_status(value)  # type: ignore[arg-type]


class TestValidateUserId(unittest.TestCase):
    def test_none_returns_none(self):
        self.assertIsNone(validate_user_id(None))

    def test_empty_returns_none(self):
        self.assertIsNone(validate_user_id(""))

    def test_valid_id(self):
        self.assertEqual(validate_user_id("u1"), "u1")


if __name__ == "__main__":
    unittest.main()