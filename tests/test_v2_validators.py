import unittest

from taskflow.exceptions import InvalidInputError
from taskflow.validators import (
    validate_due_state,
    validate_sort_by,
    validate_sort_order,
)


class TestV2Validators(unittest.TestCase):
    """Unit 1：TaskFlow v2 查詢、排序與到期日狀態參數驗證（TDD 骨架）。"""

    def test_valid_due_states(self) -> None:
        """合法到期日狀態應通過驗證且回傳標準化值。"""
        for state in ("overdue", "today", "upcoming", "none"):
            with self.subTest(state=state):
                result = validate_due_state(state)
                self.assertEqual(result, state)

    def test_invalid_due_states_raise(self) -> None:
        """非法或非字串到期日狀態應拋出 InvalidInputError。"""
        invalid_values = ["", "   ", "tomorrow", "OVERDUE", None, 123]
        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(InvalidInputError):
                    validate_due_state(value)  # type: ignore[arg-type]

    def test_valid_sort_fields(self) -> None:
        """合法排序欄位應通過驗證。"""
        for field in ("due", "priority", "created", "updated"):
            with self.subTest(field=field):
                result = validate_sort_by(field)
                self.assertEqual(result, field)

    def test_invalid_sort_fields_raise(self) -> None:
        """非法排序欄位應拋出 InvalidInputError。"""
        invalid_values = ["", "title", "status", "DUE", None, ["due"]]
        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(InvalidInputError):
                    validate_sort_by(value)  # type: ignore[arg-type]

    def test_valid_sort_orders(self) -> None:
        """合法排序方向應通過驗證。"""
        for order in ("asc", "desc"):
            with self.subTest(order=order):
                result = validate_sort_order(order)
                self.assertEqual(result, order)

    def test_invalid_sort_orders_raise(self) -> None:
        """非法排序方向應拋出 InvalidInputError。"""
        invalid_values = ["", "ascending", "DESC", None, 0]
        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(InvalidInputError):
                    validate_sort_order(value)  # type: ignore[arg-type]

    # ---- 空白與不可見字元：不得自動 strip 放行 ----

    def test_due_state_rejects_whitespace_and_invisible_chars(self) -> None:
        """帶前後空白或不可見字元的到期日狀態應被拒絕，不得自動 strip。"""
        invalid_values = [
            " overdue", "overdue ", "\toverdue", "overdue\t",
            " overdue\n", "\n overdue", "   ", "\t", "\n", "\r",
        ]
        for value in invalid_values:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_due_state(value)

    def test_sort_by_rejects_whitespace_and_invisible_chars(self) -> None:
        """帶前後空白或不可見字元的排序欄位應被拒絕，不得自動 strip。"""
        invalid_values = [
            " due", "due ", "\tdue", "due\t",
            " due\n", "\n due", "   ", "\t", "\n", "\r",
        ]
        for value in invalid_values:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_sort_by(value)

    def test_sort_order_rejects_whitespace_and_invisible_chars(self) -> None:
        """帶前後空白或不可見字元的排序方向應被拒絕，不得自動 strip。"""
        invalid_values = [
            " asc", "asc ", "\tasc", "asc\t",
            " asc\n", "\n asc", "   ", "\t", "\n", "\r",
        ]
        for value in invalid_values:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_sort_order(value)

    # ---- 混合大小寫：不得自動 lower 放行 ----

    def test_due_state_rejects_mixed_case(self) -> None:
        """大小寫不同的到期日狀態應被拒絕，不得自動 lower。"""
        invalid_values = ["OVERDUE", "Overdue", "oVerDue", "TODAY", "Today", "NONE", "None"]
        for value in invalid_values:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_due_state(value)

    def test_sort_by_rejects_mixed_case(self) -> None:
        """大小寫不同的排序欄位應被拒絕，不得自動 lower。"""
        invalid_values = ["DUE", "Due", "CREATED", "Created", "UPDATED", "Updated"]
        for value in invalid_values:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_sort_by(value)

    def test_sort_order_rejects_mixed_case(self) -> None:
        """大小寫不同的排序方向應被拒絕，不得自動 lower。"""
        invalid_values = ["ASC", "Asc", "DESC", "DeSc"]
        for value in invalid_values:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_sort_order(value)

    # ---- 非字串與容器型別：全部拒絕 ----

    _NON_STRING_INVALID = [None, 123, 3.14, True, False, ["overdue"], ("overdue",), {"overdue"}, {"key": "overdue"}]

    def test_due_state_rejects_non_string_and_containers(self) -> None:
        """非字串與容器型別的到期日狀態皆應被拒絕。"""
        for value in self._NON_STRING_INVALID:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_due_state(value)  # type: ignore[arg-type]

    def test_sort_by_rejects_non_string_and_containers(self) -> None:
        """非字串與容器型別的排序欄位皆應被拒絕。"""
        for value in self._NON_STRING_INVALID:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_sort_by(value)  # type: ignore[arg-type]

    def test_sort_order_rejects_non_string_and_containers(self) -> None:
        """非字串與容器型別的排序方向皆應被拒絕。"""
        for value in self._NON_STRING_INVALID:
            with self.subTest(value=repr(value)):
                with self.assertRaises(InvalidInputError):
                    validate_sort_order(value)  # type: ignore[arg-type]

    # ---- 合法值回傳保真度：原樣回傳，不被修飾 ----

    def test_due_state_returns_exact_value_fidelity(self) -> None:
        """合法到期日狀態應原樣回傳，不被 strip 或 lower 修飾。"""
        for state in ("overdue", "today", "upcoming", "none"):
            with self.subTest(state=state):
                result = validate_due_state(state)
                self.assertEqual(result, state)

    def test_sort_by_returns_exact_value_fidelity(self) -> None:
        """合法排序欄位應原樣回傳，不被 strip 或 lower 修飾。"""
        for field in ("due", "priority", "created", "updated"):
            with self.subTest(field=field):
                result = validate_sort_by(field)
                self.assertEqual(result, field)

    def test_sort_order_returns_exact_value_fidelity(self) -> None:
        """合法排序方向應原樣回傳，不被 strip 或 lower 修飾。"""
        for order in ("asc", "desc"):
            with self.subTest(order=order):
                result = validate_sort_order(order)
                self.assertEqual(result, order)


if __name__ == "__main__":
    unittest.main()