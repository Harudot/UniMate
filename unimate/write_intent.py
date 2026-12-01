"""Bind model-proposed task mutations to explicit clauses of the current turn."""
import re
from datetime import datetime, timedelta

from .runtime import UniMateError

WRITES = {"add_task", "move_task", "complete_task"}
STARTS = {
    "add_task": (r"(?:add|create|schedule)\s+(?=(?:(?:a |the |my )?task\b|[\"'“‘]))"
                 r"|add\s+(?=(?:(?:study|practice|review|attend|learn|read|prepare)\s+|[\w-]+(?:$|\s+(?:for|due|on)\s)))"),
    "move_task": r"(?:move|reschedule)\s+",
    "complete_task": r"(?:complete|finish|mark(?=\s+.+\s+(?:complete|completed|done)$))\s+",
}
READ_STARTS = {
    "list_tasks": r"(?:list|show)\s+.*\btasks?\b",
    "teach": r"teach\s+", "document": r"summari[sz]e\s+",
    "analyze_csv": r"analy[sz]e\s+.*\b(?:csv|spreadsheet|column|dataset)\b",
}
WEEK = ("monday","tuesday","wednesday","thursday","friday","saturday","sunday")
DATE = (r"(?:\d{4}-\d{2}-\d{2}|[A-Za-z]+ \d{1,2},? \d{4}|today|tomorrow|"
        + "|".join(WEEK) + ")")


def normal(text):
    return " ".join(text.strip(" \"'‘’“”").casefold().split())


def requested_date(text, today):
    value = text.lower()
    if value == "today":
        return today.isoformat()
    if value == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    if value in WEEK:
        return (today + timedelta(days=(WEEK.index(value) - today.weekday()) % 7)).isoformat()
    for fmt in ("%Y-%m-%d", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(value.replace(",", ""), fmt).date().isoformat()
        except ValueError:
            continue
    raise UniMateError("Please specify a valid calendar date.")


def requested_steps(question):
    # Quoted text is a title or other data, never a second command.
    spans = re.split(r'("[^"]*"|“[^”]*”|\'[^\']*\')', question.strip())
    if re.search(r"\b(?:if|unless|do not|don't|never|only when)\b", " ".join(spans[::2]), re.I):
        return [], []
    # Require an explicit sequence after a read to distinguish embedded examples.
    first_is_write = re.match(r"^(?:(?:please|can you|could you|would you)\s+)*(?:add|create|schedule|move|reschedule|complete|mark|finish)\b", question.strip(), re.I)
    joiner = r"(?:and then|then|and)" if first_is_write else r"(?:and then|then)"
    parts = [""]
    for i, span in enumerate(spans):
        pieces = [span] if i % 2 else re.split(
            rf"\s*,?\s+\b{joiner}\s+(?=(?:add|create|schedule|move|reschedule|complete|mark|finish|list|show|teach|summari[sz]e|analy[sz]e)\b)",
            span, flags=re.I)
        parts[-1] += pieces[0]
        parts.extend(pieces[1:])
    commands = []
    reads = []
    for index, part in enumerate(parts):
        clause = re.sub(r"^(?:(?:please|can you|could you|would you)\s+)+", "", part.strip(), flags=re.I)
        clause = clause.rstrip(" .?!")
        for name, prefix in STARTS.items():
            match = re.match(prefix, clause, re.I)
            if match:
                # A read request can contain instructional prose. A subsequent
                # write in that prose needs a fresh, explicit user command.
                commands.append((name, clause[match.end():] if first_is_write else None))
                break
        else:
            read = next((key for key, pattern in READ_STARTS.items() if re.match(pattern, clause, re.I)), None)
            if read:
                reads.append(read)
            elif index == 0:
                return [], []
    return commands, reads


def authorize(name, args, clauses, store, selected_id, today):
    """Consume one matching user instruction. Ambiguous writes fail closed."""
    if not clauses or clauses[0][0] != name:
        raise UniMateError("This write is missing an explicit matching task instruction.")
    body = clauses[0][1]
    if body is None:
        raise UniMateError("Send the task change as a separate instruction after reviewing the result.")
    if name == "add_task":
        body = re.sub(r"^(?:(?:a |the |my )?task\b\s*(?:(?:titled|named|called|to)\s+)?)", "", body, flags=re.I)
        due = re.search(rf"[,;]?\s+due(?:\s+on)?\s+({DATE})$", body, re.I)
        if due:
            body = body[:due.start()]
        planned = re.search(rf"\s+(?:for |on )?({DATE})$", body, re.I)
        title = body[:planned.start()] if planned else body
        allowed_day = requested_date(planned[1], today) if planned else today.isoformat()
        if (normal(args.get("title", "")) != normal(title)
                or args.get("scheduled_date", today.isoformat()) != allowed_day
                or args.get("due_date") != (requested_date(due[1], today) if due else None)):
            raise UniMateError("Task details differ from your instruction. Use Add TITLE for YYYY-MM-DD, optionally followed by due YYYY-MM-DD.")
    else:
        if name == "move_task":
            match = re.fullmatch(rf"(.+?)\s+to\s+({DATE})", body, re.I)
            if not match or requested_date(match[2], today) != args.get("scheduled_date"):
                raise UniMateError("Please specify the task ID and the new date, e.g. Move task #2 to 2026-12-01.")
            body = match[1]
        else:
            body = re.sub(r"\s+(?:as )?(?:complete|completed|done)$", "", body, flags=re.I)
        target = normal(body)
        explicit = re.fullmatch(r"(?:task\s+(?:id\s+)?)?#?(\d+)", target)
        if explicit:
            expected = int(explicit[1])
        elif target in {"it", "this task", "that task", "this one", "that one"}:
            expected = selected_id
        else:
            matches = [t["id"] for t in store.list() if normal(t["title"]) == target]
            expected = matches[0] if len(matches) == 1 else None
        if expected is None or args.get("task_id") != expected:
            raise UniMateError("Please specify the task ID. List your tasks to see their IDs.")
    clauses.pop(0)
