"""TaskFlow 自訂例外"""


class TaskFlowError(Exception):
    """TaskFlow 基礎例外"""


class InvalidInputError(TaskFlowError):
    """輸入驗證失敗"""


class TaskNotFoundError(TaskFlowError):
    """找不到指定任務"""


class InvalidStateTransitionError(TaskFlowError):
    """非法狀態流轉"""


class StorageError(TaskFlowError):
    """資料儲存/讀取失敗"""