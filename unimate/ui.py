"""Interactive terminal presentation with a dependency-safe plain-text fallback."""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import sys
import textwrap
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

try:
    from rich import box
    from rich.console import Console, Group
    from rich.markdown import Markdown
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    from rich.theme import Theme
except ImportError:  # The CLI must remain usable before optional dependencies are installed.
    Console = None


COMMANDS = (
    "/help", "/skills", "/attach ", "/analytics ", "/profile ", "/memory ",
    "/goals ", "/tasks ", "/schedule ", "/learn ", "/clear", "/quit",
)

SKILLS = (
    ("T", "Task & Time Management", "Plan your day and manage deadlines."),
    ("L", "Adaptive Self-Education", "Learn Python and Java at your own pace."),
    ("i", "Information Assistant", "Get grounded programming explanations."),
    ("D", "Document Assistant", "Learn from PDFs, notes and documents."),
    ("A", "Student Analytics", "Understand your study performance."),
    ("C", "Career Development", "Discover skill gaps and career paths."),
)

# Presentation-only command metadata. The executable contracts remain in student_cli.
COMMAND_HELP = {
    "tasks": {
        "summary": "Create, inspect and update study tasks.",
        "actions": (
            ("list", "List tasks", "/tasks list"),
            ("show", "Show one task", '/tasks show {"id":3}'),
            ("add", "Create a task", '/tasks add {"title":"Review Java","scheduled_date":"2026-12-03"}'),
            ("edit", "Change task details", '/tasks edit {"id":3,"priority":"high"}'),
            ("move", "Reschedule a task", '/tasks move {"id":3,"scheduled_date":"2026-12-04"}'),
            ("complete", "Mark completed", '/tasks complete {"id":3,"actual_minutes":25}'),
            ("cancel", "Cancel a task", '/tasks cancel {"id":3}'),
            ("delete", "Delete with confirmation", '/tasks delete {"id":3,"confirmation":"DELETE 3"}'),
            ("expand", "Create recurring occurrences", '/tasks expand {"through":"2026-12-31"}'),
            ("overdue", "Show overdue tasks", "/tasks overdue"),
        ),
        "examples": ("Show my tasks for tomorrow.",
                     "Add a task called Review Java for December 3.",
                     "Help me plan a Java study session."),
    },
    "goals": {
        "summary": "Manage academic, learning and career goals.",
        "actions": (
            ("list", "List goals", "/goals list"),
            ("show", "Show one goal", '/goals show {"id":2}'),
            ("add", "Create a goal", '/goals add {"title":"Learn Java","category":"learning","target_date":"2026-12-20","criteria":"Pass assessment"}'),
            ("edit", "Change a goal", '/goals edit {"id":2,"target_date":"2026-12-20"}'),
            ("complete", "Complete with evidence", '/goals complete {"id":2,"evidence":"Passed quiz"}'),
            ("link", "Link a task", '/goals link {"id":2,"task_id":3}'),
            ("unlink", "Remove a task link", '/goals unlink {"id":2,"task_id":3}'),
            ("delete", "Delete a goal", '/goals delete {"id":2}'),
        ),
        "examples": ("Show my goal progress.", "What should I focus on next?"),
    },
    "profile": {
        "summary": "Inspect or update your recorded learning preferences.",
        "actions": (
            ("show", "Show your profile", "/profile show"),
            ("set", "Update selected fields", '/profile set {"preferred_language":"java"}'),
            ("delete", "Delete profile fields", "/profile delete"),
        ),
        "examples": ("Show my student profile.",
                     "Explain Java at a beginner level using short examples."),
    },
    "memory": {
        "summary": "Inspect or add persistent student memory.",
        "actions": (
            ("list", "List recorded history", "/memory list"),
            ("add", "Record a memory", '/memory add {"kind":"learning_history","topic":"java.types","note":"Reviewed examples"}'),
        ),
        "examples": ("What do you know about my learning progress?",),
    },
    "learn": {
        "summary": "Use lessons, assessments, practice and spaced review.",
        "actions": (
            ("path", "Show a learning path", '/learn path {"language":"java"}'),
            ("placement", "Start placement assessment", '/learn placement {"language":"python"}'),
            ("practice", "Start topic practice", '/learn practice {"topic":"java.inheritance"}'),
            ("quiz / submit", "Take and submit a quiz", '/learn quiz {"quiz_id":1}'),
            ("feedback", "Review quiz feedback", '/learn feedback {"quiz_id":1}'),
            ("progress", "Show topic progress", '/learn progress {"topic":"python.lists"}'),
            ("next / lesson", "Get the next lesson", '/learn next {"language":"java"}'),
            ("reviews", "Show scheduled reviews", "/learn reviews"),
            ("accept", "Approve a proposed review", '/learn accept {"topic":"python.lists","assessment_id":1,"scheduled_date":"2026-12-03","estimated_minutes":30}'),
            ("objective", "Propose a learning objective", '/learn objective {"title":"Learn lists","language":"python","target_date":"2026-12-10","criteria":"Pass quiz","minutes":30}'),
            ("objective-accept", "Approve the exact objective", '/learn objective-accept {"title":"Learn lists","language":"python","target_date":"2026-12-10","criteria":"Pass quiz","minutes":30,"confirmation":"CREATE Learn lists ON 2026-12-10"}'),
        ),
        "examples": ("Teach me Java inheritance.", "Give me a Python lists exercise.",
                     "What should I learn next in Java?"),
    },
    "schedule": {
        "summary": "Build conflict-free plans from recorded availability.",
        "actions": (
            ("daily", "Propose one day", '/schedule daily {"start":"2026-12-03"}'),
            ("weekly", "Propose one week", '/schedule weekly {"start":"2026-12-01"}'),
            ("replan", "Replan after a delay", '/schedule replan {"start":"2026-12-03","after":"18:00"}'),
            ("apply", "Apply an approved proposal", '/schedule apply {"proposal_id":"..."}'),
            ("conflicts", "Inspect conflicts", "/schedule conflicts"),
        ),
        "examples": ("Plan my study week.", "Reschedule today's unfinished tasks."),
    },
    "analytics": {
        "summary": "Read deterministic reports from recorded student data.",
        "actions": (
            ("weekly", "Current weekly report", "/analytics weekly"),
            ("monthly", "Current monthly report", "/analytics monthly"),
            ("lifetime", "Lifetime summary", "/analytics lifetime"),
        ),
        "examples": ("Show my weekly study progress.",
                     "What are my weakest Java topics?", "What should I study next?"),
    },
    "attach": {
        "summary": "Attach one PDF, TXT, Markdown or CSV file for this session.",
        "actions": (("attach", "Read a local file", '/attach "C:\\path\\to\\notes.pdf"'),),
        "examples": ("After attaching: Summarize this document.",
                     "Generate five practice questions from these notes."),
    },
}

THEME = {
    "accent": "#A99AF8",
    "accent.bold": "bold #A99AF8",
    "success": "#7BD88F",
    "warning": "#F5C26B",
    "warning.bold": "bold #F5C26B",
    "error": "#FF7B72",
    "muted": "#9CA3AF",
    "panel.border": "#7C6BAF",
}


def probe_ollama(settings, timeout: float = 2.0) -> tuple[str, str]:
    """Return a bounded, factual startup status without using the model."""
    try:
        request = Request(settings.url + "/api/tags", headers={"Accept": "application/json"})
        with urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
        rows = payload.get("models") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            return "error", "Ollama returned an invalid model list"
        names = {row.get("name") for row in rows if isinstance(row, dict)}
        missing = sorted({settings.model, settings.embedding} - names)
        if missing:
            return "warning", "Connected · missing " + ", ".join(missing)
        return "success", "Connected · both models ready"
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return "error", "Unavailable · run `unimate doctor`"


def configure_memory_history(commands: Iterable[str] = COMMANDS) -> bool:
    """Enable process-memory completion only; never persist private prompts."""
    try:
        import readline
    except ImportError:
        return False
    values = tuple(commands)

    def complete(text, state):
        matches = [value for value in values if value.startswith(text)]
        return matches[state] if state < len(matches) else None

    try:
        readline.set_completer(complete)
        readline.parse_and_bind("tab: complete")
        return True
    except (AttributeError, RuntimeError):
        return False


def _string(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def _approval_payload(text: str) -> dict | None:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except ValueError:
            continue
        if isinstance(value, dict) and value.get("approval_required") is True:
            return value
    return None


@dataclass
class TerminalUI:
    """Own all human-facing chat rendering; deterministic commands bypass it."""

    stream: Any = None
    force_rich: bool | None = None
    width: int | None = None

    def __post_init__(self):
        self.stream = self.stream or sys.stdout
        is_tty = bool(getattr(self.stream, "isatty", lambda: False)())
        no_color = "NO_COLOR" in os.environ
        requested = is_tty if self.force_rich is None else self.force_rich
        self.rich = bool(Console is not None and requested and not no_color)
        encoding = (getattr(self.stream, "encoding", None) or "utf-8").lower()
        self.unicode = "utf" in encoding or self.force_rich is True
        self.console = (Console(file=self.stream, theme=Theme(THEME), highlight=False,
                                no_color=no_color, width=self.width) if self.rich else None)

    def write(self, text: str = "") -> None:
        if self.rich:
            self.console.print(text)
        else:
            print(text, file=self.stream)

    def banner(self, settings, status: tuple[str, str]) -> None:
        mascot_lines = (
            ("   ▄██████▄   ", "  ██████████  ", "  ██  ▀ ▀ ██  ",
             "  ██   ▄  ██  ", "   ████████   ", "   ██    ██ ▟▙", "   ▀▀    ▀▀ ▀▀")
            if self.unicode else
            ("    .------.  ", "   /--------\\ ", "   |  o  o  | ",
             "   |   --   | ", "    '------'  ", "    ||  || []", "    ''  '' \\/")
        )
        runtime = f"Python {platform.python_version()} · {platform.system()}"
        state, detail = status
        status_summary = f"Ready · {settings.model}" if state == "success" else detail
        info_lines = (
            "UniMate  v2.0",
            "Your intelligent study companion.",
            "Python · Java · Local AI",
            "",
            f"● {status_summary}",
            runtime,
            "/help  /skills  /learn  /tasks",
        )
        if self.rich:
            terminal_width = self.console.width
            banner_width = min(76, terminal_width)
            mascot = Text("\n".join(mascot_lines), style="accent")
            identity = Text()
            identity.append(info_lines[0] + "\n", style="accent.bold")
            identity.append(info_lines[1] + "\n", style="default")
            identity.append(info_lines[2] + "\n\n", style="muted")
            identity.append("● ", style=state)
            identity.append(status_summary + "\n", style=state)
            identity.append(runtime + "\n", style="muted")
            identity.append(info_lines[6], style="accent")
            grid = Table.grid(padding=(0, 2), expand=False)
            grid.add_column(width=16, no_wrap=True, vertical="middle")
            grid.add_column(ratio=1, vertical="middle")
            grid.add_row(mascot, identity)
            self.console.print(Panel(grid, box=box.ROUNDED if self.unicode else box.ASCII,
                                     width=banner_width, border_style="panel.border",
                                     padding=(0, 1)))
            return
        available = self.width or 80
        if available >= 55:
            for left, right in zip(mascot_lines, info_lines):
                self.write(f"{left:<17}  {right}".rstrip())
        else:
            for line in mascot_lines:
                self.write(line.rstrip())
            for line in info_lines:
                self.write(line)

    def prompt(self) -> str:
        if self.rich:
            return self.console.input("[accent.bold]❯[/] ")
        return input("❯ " if self.unicode else "> ")

    def processing(self, message: str = "Processing request…"):
        if self.rich:
            return self.console.status("✦ " + message, spinner="dots", spinner_style="accent")
        return nullcontext()

    def assistant(self, text: str) -> None:
        payload = _approval_payload(text)
        stripped = text.strip()
        if payload is not None and stripped.startswith("{"):
            try:
                if json.loads(stripped) == payload:
                    self.data(payload)
                    return
            except ValueError:
                pass
        body, sources = self._sources(text)
        if self.rich:
            self.console.print(Text("✦ UniMate", style="accent.bold"))
            if body.strip():
                self.console.print(Markdown(body.strip()))
            if sources:
                self.console.print(Text("↳ " + sources, style="muted"))
            if payload is not None:
                self.approval(payload)
        else:
            self.write("* UniMate")
            self.write(body.strip())
            if sources:
                self.write("  Source: " + sources)
            if payload is not None:
                self.approval(payload)

    @staticmethod
    def _sources(text: str) -> tuple[str, str | None]:
        match = re.search(r"\nSources consulted:\s*(.+)$", text, re.I | re.S)
        if not match:
            return text, None
        sources = re.sub(r"\s+", " ", match.group(1)).strip()
        return text[:match.start()].rstrip(), sources

    def data(self, value: Any, title: str | None = None) -> None:
        if isinstance(value, dict) and value.get("approval_required") is True:
            self.approval(value)
            return
        rows = value if isinstance(value, list) else None
        if rows is not None and rows and all(isinstance(row, dict) for row in rows):
            columns = list(dict.fromkeys(key for row in rows for key in row))
            preferred = [key for key in ("id", "title", "category", "status", "scheduled_date",
                                         "due_date", "target_date", "priority", "start", "end")
                         if key in columns]
            columns = preferred or columns[:6]
            self._table(columns, [[_string(row.get(key)) for key in columns] for row in rows],
                        title or "Results")
            return
        if isinstance(value, dict):
            self._table(("Field", "Value"), [[str(key), _string(item)] for key, item in value.items()],
                        title or "Details")
            return
        if isinstance(value, list):
            if value:
                self._table(("#", "Value"), [[str(index), _string(item)]
                                              for index, item in enumerate(value, 1)], title or "Results")
            else:
                self.notice("No matching records.", "muted")
            return
        self.assistant(str(value))

    def _table(self, columns, rows, title) -> None:
        if self.rich:
            available = max(28, min(76, self.console.width))
            count = len(columns)
            inner = max(16, available - (count * 3 + 1))
            if count == 2:
                limits = (min(24, max(10, inner // 3)), max(12, inner - min(24, max(10, inner // 3))))
            elif count == 3:
                first = min(14, max(7, inner // 5))
                second = min(24, max(10, inner // 3))
                limits = (first, second, max(12, inner - first - second))
            else:
                limits = tuple(max(8, inner // max(1, count)) for _ in columns)
            table = Table(title=title, box=box.ROUNDED if self.unicode else box.ASCII,
                          header_style="accent.bold", border_style="panel.border", show_lines=False,
                          expand=False)
            for index, column in enumerate(columns):
                table.add_column(str(column).replace("_", " ").title(),
                                 max_width=limits[min(index, len(limits) - 1)], overflow="fold")
            for row in rows:
                table.add_row(*(str(cell) for cell in row))
            self.console.print(table)
            return
        available = max(28, self.width or shutil.get_terminal_size((80, 24)).columns)
        if len(columns) >= 3 or available < 56:
            self.write(title)
            for row in rows:
                self.write("-")
                for column, cell in zip(columns, row):
                    prefix = f"  {str(column).replace('_', ' ').title()}: "
                    wrapped = textwrap.wrap(str(cell), width=max(10, available - len(prefix))) or [""]
                    self.write(prefix + wrapped[0])
                    for continuation in wrapped[1:]:
                        self.write(" " * len(prefix) + continuation)
            return
        self.write(title[:available])
        widths = [len(str(column)) for column in columns]
        for row in rows:
            widths = [max(widths[i], min(len(str(cell)), 60)) for i, cell in enumerate(row)]
        excess = sum(widths) + 3 * (len(widths) - 1) - available
        while excess > 0:
            widest = max(range(len(widths)), key=widths.__getitem__)
            if widths[widest] <= 10:
                break
            widths[widest] -= 1
            excess -= 1
        self.write(" | ".join(str(column).ljust(widths[i]) for i, column in enumerate(columns)))
        self.write("-+-".join("-" * width for width in widths))
        for row in rows:
            self.write(" | ".join(str(cell)[:widths[i]].ljust(widths[i]) for i, cell in enumerate(row)))

    def approval(self, payload: dict) -> None:
        labels = (
            ("Proposed action", payload.get("action") or payload.get("kind") or "Create approved records"),
            ("Title", payload.get("title") or payload.get("task_title") or payload.get("role")),
            ("Topic", payload.get("topic")),
            ("Date", payload.get("target_date") or payload.get("scheduled_date")),
            ("Time", payload.get("start") or payload.get("suggested_start")),
            ("Duration", f"{payload['estimated_minutes']} minutes" if payload.get("estimated_minutes") else None),
            ("Criteria", payload.get("criteria") or payload.get("completion_criteria")),
        )
        rows = [[label, _string(value)] for label, value in labels if value not in (None, "")]
        confirmation = payload.get("confirmation")
        if confirmation:
            rows.append(["Approve", f"I approve {confirmation}  ·  or: approve"])
        rows.append(["Cancel", "cancel"])
        if self.rich:
            table = Table(box=None, show_header=False, padding=(0, 1))
            table.add_column(style="warning", no_wrap=True)
            table.add_column()
            for row in rows:
                table.add_row(*row)
            content = Group(table, Text("No records have been created before approval.", style="warning.bold"))
            self.console.print(Panel(content, title="Approval required", title_align="left",
                                     border_style="warning", padding=(0, 1),
                                     width=min(76, self.console.width)))
            return
        self.write("Approval required")
        for label, value in rows:
            self.write(f"  {label}: {value}")
        self.write("  No records have been created before approval.")

    def plan_summary(self, plan) -> None:
        completed = [step.get("tool") for step in (plan or []) if step.get("status") == "completed"]
        failures = [step.get("tool") for step in (plan or []) if step.get("status") in {"failed", "blocked"}]
        if not completed and not failures:
            return
        labels = {
            "information": "searched knowledge", "teach": "prepared lesson",
            "learning_lesson": "prepared lesson", "learning_next": "checked prerequisites",
            "document": "read attachment", "document_study": "read attachment",
            "student_analytics": "analyzed progress", "student_summary": "read student profile",
            "propose_schedule": "checked availability", "career_gap": "analyzed skill gaps",
            "career_roadmap": "prepared career roadmap", "analyze_csv": "analyzed CSV",
        }
        completed = list(dict.fromkeys(labels.get(name, name.replace("_", " ")) for name in completed if name))
        failures = list(dict.fromkeys(labels.get(name, name.replace("_", " ")) for name in failures if name))
        parts = []
        if completed:
            parts.append("✓ " + " · ".join(completed))
        if failures:
            parts.append("! not completed: " + ", ".join(failures))
        if self.rich:
            self.console.print(Text("  ".join(parts), style="muted" if not failures else "warning"))
        else:
            self.write("  ".join(parts))

    def command_help(self, command: str) -> None:
        command = command.casefold().lstrip("/")
        metadata = COMMAND_HELP.get(command)
        if metadata is None:
            self.error(f"No help topic named {command!r}. Use /help to list commands.")
            return
        heading = f"/{command} — {metadata['summary']}"
        if self.rich:
            self.console.print(Text(heading, style="accent.bold"))
        else:
            self.write(heading)
        self._table(("Action", "What it does", "Valid usage"), metadata["actions"], "Commands")
        if self.rich:
            examples = Text("Try asking naturally\n", style="muted")
            for example in metadata["examples"]:
                examples.append(f'  ❯ {example}\n', style="accent")
            self.console.print(examples)
        else:
            self.write("Try asking naturally")
            for example in metadata["examples"]:
                self.write(f'  > {example}')

    def help(self, topic: str | None = None) -> None:
        if topic:
            self.command_help(topic)
            return
        rows = [
            ["/help COMMAND", "Show this guide or detailed command help"],
            ["/skills", "Show the six UniMate skills"],
            ["/attach PATH", "Attach PDF, TXT, Markdown or CSV"],
            ["/analytics PERIOD", "Show weekly, monthly or lifetime analytics"],
            ["/profile · /memory · /goals", "Inspect or manage student information"],
            ["/tasks · /schedule · /learn", "Use deterministic student workflows"],
            ["/clear", "Clear temporary conversation and attachment"], ["/quit", "Leave UniMate"],
        ]
        self._table(("Command", "Purpose"), rows, "Quick commands")
        self.notice("Type /tasks, /goals, /profile, /learn, /analytics or /schedule for examples.", "muted")
        self.notice("You can ask in normal English at any time. Tab completion is process-local when supported.", "muted")

    def skills(self) -> None:
        icons = {"T":"✓", "L":"◇", "i":"i", "D":"▤", "A":"▥", "C":"↗"}
        if self.rich:
            self.console.print(Text("One agent. Six skills.", style="accent.bold"))
            table = Table.grid(padding=(0, 1), expand=False)
            table.add_column(width=2, style="accent", no_wrap=True)
            table.add_column(max_width=26, style="accent.bold")
            table.add_column(max_width=max(18, min(40, self.console.width - 34)), style="muted")
            for key, name, description in SKILLS:
                table.add_row(icons[key] if self.unicode else key, name, description)
            self.console.print(table)
            self.console.print(Text("Ask naturally. UniMate selects the appropriate skill.", style="muted"))
            return
        self.write("One agent. Six skills.")
        available = max(28, self.width or shutil.get_terminal_size((80, 24)).columns)
        for key, name, description in SKILLS:
            label = f"[{key}] {name}"
            self.write(label)
            for line in textwrap.wrap(description, width=max(10, available - 4)):
                self.write("    " + line)
        self.write("Ask naturally. UniMate selects the appropriate skill.")

    def notice(self, message: str, style: str = "success") -> None:
        if self.rich:
            symbol = {"success": "✓", "warning": "!", "error": "×", "muted": "·"}.get(style, "·")
            self.console.print(f"[{style}]{symbol} {message}[/{style}]")
        else:
            prefix = {"success": "OK", "warning": "Warning", "error": "Error", "muted": "Info"}.get(style, "Info")
            self.write(f"{prefix}: {message}")

    def error(self, message: str) -> None:
        self.notice(message, "error")

    def goodbye(self) -> None:
        self.notice("Session ended. Keep learning — see you next time.", "muted")
