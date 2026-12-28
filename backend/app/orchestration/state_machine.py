"""Server-enforced task lifecycle state machine."""

from enum import StrEnum


class TaskStatus(StrEnum):
    CREATED = "CREATED"
    DISCOVERING = "DISCOVERING"
    TEAM_FORMED = "TEAM_FORMED"
    RUNNING = "RUNNING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLING = "CANCELLING"
    CANCELLED = "CANCELLED"


ALLOWED_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.CREATED: {TaskStatus.DISCOVERING, TaskStatus.CANCELLING, TaskStatus.FAILED},
    TaskStatus.DISCOVERING: {TaskStatus.TEAM_FORMED, TaskStatus.CANCELLING, TaskStatus.FAILED},
    TaskStatus.TEAM_FORMED: {TaskStatus.RUNNING, TaskStatus.CANCELLING, TaskStatus.FAILED},
    TaskStatus.RUNNING: {TaskStatus.VERIFYING, TaskStatus.CANCELLING, TaskStatus.FAILED},
    TaskStatus.VERIFYING: {TaskStatus.COMPLETED, TaskStatus.CANCELLING, TaskStatus.FAILED},
    TaskStatus.CANCELLING: {TaskStatus.CANCELLED},
    TaskStatus.COMPLETED: set(),
    TaskStatus.FAILED: set(),
    TaskStatus.CANCELLED: set(),
}

TERMINAL_STATES: set[TaskStatus] = {
    TaskStatus.COMPLETED,
    TaskStatus.FAILED,
    TaskStatus.CANCELLED,
}


class InvalidStateTransitionError(Exception):
    """Raised when an invalid task state transition is attempted."""


def transition_status(current: str, target: TaskStatus) -> str:
    """Validate and return the next task status or raise InvalidStateTransitionError."""
    cur_enum = TaskStatus(current)
    if target not in ALLOWED_TRANSITIONS[cur_enum]:
        raise InvalidStateTransitionError(
            f"Invalid task state transition: {cur_enum.value} -> {target.value}"
        )
    return target.value
