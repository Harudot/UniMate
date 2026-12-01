"""Deterministic validation and state tracking for agent execution plans."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Callable

from .runtime import UniMateError

DEFAULT_MAX_PLAN_STEPS = 4
ABSOLUTE_MAX_PLAN_STEPS = 12
DEFAULT_ACTION_RETRIES = 1
ABSOLUTE_MAX_ACTION_RETRIES = 3
DEFAULT_MAX_REPLANS = 1
ABSOLUTE_MAX_REPLANS = 4
DEFAULT_EXECUTION_TIMEOUT = 240.0
ABSOLUTE_MAX_EXECUTION_TIMEOUT = 900.0
STEP_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
STATUSES = {"pending", "running", "completed", "failed", "blocked"}


def _bounded_number(name: str, value, default, minimum, maximum, cast):
    raw = default if value is None else value
    try:
        result = cast(raw)
    except (TypeError, ValueError) as exc:
        raise UniMateError(f"{name} has an invalid value.") from exc
    if not minimum <= result <= maximum:
        raise UniMateError(f"{name} must be between {minimum} and {maximum}.")
    return result


@dataclass(frozen=True)
class ExecutionLimits:
    retries: int
    replans: int
    timeout_seconds: float

    @classmethod
    def load(cls, retries=None, replans=None, timeout_seconds=None):
        retries = os.getenv("UNIMATE_ACTION_RETRIES", str(DEFAULT_ACTION_RETRIES)) if retries is None else retries
        replans = os.getenv("UNIMATE_MAX_REPLANS", str(DEFAULT_MAX_REPLANS)) if replans is None else replans
        timeout_seconds = os.getenv("UNIMATE_AGENT_TIMEOUT", str(DEFAULT_EXECUTION_TIMEOUT)) if timeout_seconds is None else timeout_seconds
        return cls(
            _bounded_number("Action retry limit", retries, DEFAULT_ACTION_RETRIES,
                            0, ABSOLUTE_MAX_ACTION_RETRIES, int),
            _bounded_number("Replan limit", replans, DEFAULT_MAX_REPLANS,
                            0, ABSOLUTE_MAX_REPLANS, int),
            _bounded_number("Agent timeout", timeout_seconds, DEFAULT_EXECUTION_TIMEOUT,
                            0.001, ABSOLUTE_MAX_EXECUTION_TIMEOUT, float),
        )


def configured_plan_limit(value: int | None = None) -> int:
    """Return a configurable limit while enforcing a hard resource bound."""
    raw = value if value is not None else os.getenv("UNIMATE_MAX_PLAN_STEPS", str(DEFAULT_MAX_PLAN_STEPS))
    try:
        limit = int(raw)
    except (TypeError, ValueError) as exc:
        raise UniMateError("UNIMATE_MAX_PLAN_STEPS must be an integer.") from exc
    if not 1 <= limit <= ABSOLUTE_MAX_PLAN_STEPS:
        raise UniMateError(f"Plan size must be between 1 and {ABSOLUTE_MAX_PLAN_STEPS} steps.")
    return limit


def genuine_multi_step_request(question: str) -> bool:
    """Recognize an explicit sequence without treating ordinary conjunctions as plans."""
    if re.search(r"\b(?:and\s+then|then|after\s+that|afterwards)\b", question, re.I):
        return True
    # Career gap and roadmap are separate deterministic tools. An explicit
    # conjunction between both outcomes must not be mistaken for one terminal call.
    career_gap = re.search(r"\b(?:skill\s+gap|competenc|gap\s+analysis)\w*\b", question, re.I)
    career_roadmap = re.search(r"\b(?:career\s+)?(?:roadmap|learning\s+plan|project\s+recommendation)\w*\b", question, re.I)
    return bool(career_gap and career_roadmap and re.search(r"\band\b", question, re.I))


@dataclass
class PlannedAction:
    step_id: str
    tool: str
    arguments: dict
    dependencies: tuple[str, ...] = ()
    expected_outcome: str = "Tool completes successfully."
    status: str = "pending"
    attempts: int = 0
    observation: dict | None = None
    call: dict | None = field(default=None, repr=False, compare=False)

    def public(self) -> dict:
        return {
            "step_id": self.step_id,
            "tool": self.tool,
            "arguments": dict(self.arguments),
            "dependencies": list(self.dependencies),
            "status": self.status,
            "expected_outcome": self.expected_outcome,
            "attempts": self.attempts,
            "observation": self.observation,
        }


class StructuredPlan:
    """A bounded DAG of validated skill calls for one user turn."""

    def __init__(self, validator: Callable[[str, dict], None], max_steps: int | None = None):
        self.validator = validator
        self.max_steps = configured_plan_limit(max_steps)
        self._steps: dict[str, PlannedAction] = {}

    def add(self, actions: list[PlannedAction]) -> list[PlannedAction]:
        if not isinstance(actions, list) or not actions:
            raise UniMateError("A plan must contain at least one action.")
        if len(self._steps) + len(actions) > self.max_steps:
            raise UniMateError("Action limit reached. Split the request into smaller steps.")
        incoming: dict[str, PlannedAction] = {}
        for action in actions:
            if not isinstance(action, PlannedAction):
                raise UniMateError("Malformed planned action.")
            if not STEP_ID.fullmatch(action.step_id) or action.step_id in self._steps or action.step_id in incoming:
                raise UniMateError("Plan step IDs must be valid and unique.")
            if action.status != "pending" or action.status not in STATUSES:
                raise UniMateError("New plan actions must have pending status.")
            if not isinstance(action.tool, str) or not isinstance(action.arguments, dict):
                raise UniMateError("Malformed tool or arguments in plan.")
            if not isinstance(action.dependencies, tuple) or not all(isinstance(dep, str) for dep in action.dependencies):
                raise UniMateError("Plan dependencies must be step IDs.")
            if len(set(action.dependencies)) != len(action.dependencies):
                raise UniMateError("Plan dependencies must be unique.")
            if not isinstance(action.expected_outcome, str) or not action.expected_outcome.strip():
                raise UniMateError("Each plan action requires an expected outcome.")
            self.validator(action.tool, action.arguments)
            incoming[action.step_id] = action

        known = set(self._steps) | set(incoming)
        for action in incoming.values():
            if action.step_id in action.dependencies or any(dep not in known for dep in action.dependencies):
                raise UniMateError("Plan contains an invalid dependency.")

        combined = {**self._steps, **incoming}
        self._assert_acyclic(combined)
        self._steps.update(incoming)
        for action in incoming.values():
            failed_dependencies = [dep for dep in action.dependencies
                                   if self._steps[dep].status in {"failed", "blocked"}]
            if failed_dependencies:
                action.status = "blocked"
                action.observation = {"outcome": "blocked",
                                      "reason": f"Dependency {failed_dependencies[0]} did not complete."}
        return self._ordered(list(incoming))

    @staticmethod
    def _assert_acyclic(steps: dict[str, PlannedAction]) -> None:
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(step_id: str) -> None:
            if step_id in visiting:
                raise UniMateError("Plan contains a circular dependency.")
            if step_id in visited:
                return
            visiting.add(step_id)
            for dependency in steps[step_id].dependencies:
                visit(dependency)
            visiting.remove(step_id)
            visited.add(step_id)

        for step_id in steps:
            visit(step_id)

    def _ordered(self, selected: list[str]) -> list[PlannedAction]:
        selected_set = set(selected)
        remaining = set(selected)
        ordered: list[PlannedAction] = []
        while remaining:
            ready = [step_id for step_id in selected if step_id in remaining and
                     all(dep not in selected_set or dep not in remaining for dep in self._steps[step_id].dependencies)]
            if not ready:  # Defensive; cycles are rejected before this point.
                raise UniMateError("Plan contains a circular dependency.")
            for step_id in ready:
                ordered.append(self._steps[step_id])
                remaining.remove(step_id)
        return ordered

    def start(self, step_id: str) -> None:
        action = self._steps[step_id]
        if action.status != "pending" or any(self._steps[dep].status != "completed" for dep in action.dependencies):
            raise UniMateError("Plan action dependencies are not complete.")
        action.status = "running"

    def attempt(self, step_id: str) -> None:
        action = self._steps[step_id]
        if action.status != "running":
            raise UniMateError("Only a running plan action can be attempted.")
        action.attempts += 1

    def complete(self, step_id: str, observation=None) -> None:
        action = self._steps[step_id]
        if action.status != "running" or action.attempts < 1:
            raise UniMateError("Only an attempted running plan action can complete.")
        action.status = "completed"
        action.observation = {"outcome": "success", "result": observation}

    def fail(self, step_id: str, error=None) -> None:
        if step_id in self._steps and self._steps[step_id].status in {"pending", "running"}:
            self._steps[step_id].status = "failed"
            self._steps[step_id].observation = {"outcome": "failure", "error": str(error)}

    def block_dependents(self, step_id: str, reason: str) -> None:
        blocked = {step_id}
        changed = True
        while changed:
            changed = False
            for action in self._steps.values():
                if action.status == "pending" and any(dep in blocked for dep in action.dependencies):
                    action.status = "blocked"
                    action.observation = {"outcome": "blocked", "reason": reason}
                    blocked.add(action.step_id)
                    changed = True

    def block_pending(self, reason: str) -> None:
        for action in self._steps.values():
            if action.status == "pending":
                action.status = "blocked"
                action.observation = {"outcome": "blocked", "reason": reason}

    def snapshot(self) -> list[dict]:
        return [action.public() for action in self._steps.values()]

