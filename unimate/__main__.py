"""English CLI for sessions, one-shot requests and deterministic operations."""
import argparse
import json
import logging
import os
import sqlite3
import sys
from pathlib import Path

from .agent import Agent, render
from .attachments import load_file
from .knowledge import DEFAULT_CORPUS, Knowledge
from .runtime import Ollama, Settings, UniMateError
from .reliability import database_report, verified_backup, verified_restore
from .skills import Skills, TOOLS
from .store import Store
from . import student_cli
from .ui import TerminalUI, configure_memory_history, probe_ollama


def interactive_chat(agent, skills, store, settings):
    """Run the human-facing shell without changing deterministic CLI output."""
    ui = TerminalUI()
    configure_memory_history()
    ui.banner(settings, probe_ollama(settings))
    while True:
        try:
            line = ui.prompt().strip()
            command = line.casefold()
            if command == "/quit":
                ui.goodbye()
                return 0
            if command in {"/help", "/?"} or command.startswith("/help "):
                ui.help(line.partition(" ")[2].strip() or None)
            elif command == "/skills":
                ui.skills()
            elif command == "/clear":
                agent.clear()
                ui.notice("Temporary conversation and attachment cleared.")
            elif command == "/attach":
                ui.command_help("attach")
            elif command.startswith("/attach "):
                with ui.processing("Reading attachment…"):
                    agent.attachment = load_file(line[8:].strip().strip('"'))
                ui.notice(f"Attached {agent.attachment.name}.")
            elif command.startswith("/analytics"):
                period = line.partition(" ")[2].strip() or "weekly"
                if period.casefold() in {"help", "?"}:
                    ui.command_help("analytics")
                else:
                    with ui.processing("Calculating recorded student analytics…"):
                        result = skills.execute("student_analytics", {"period":period})
                    ui.assistant(result)
            elif line.startswith("/") and line.partition(" ")[0][1:] in student_cli.ACTIONS:
                group, _, rest = line[1:].partition(" ")
                action, _, raw = rest.strip().partition(" ")
                if not action:
                    ui.command_help(group)
                    continue
                with ui.processing("Running deterministic student workflow…"):
                    result = student_cli.execute(
                        store.student, group, action, raw, store.productivity, skills.learning)
                if group == "profile" and action == "delete":
                    agent.clear()
                ui.data(result, group.title())
            elif line:
                with ui.processing("Understanding request and running the selected skills…"):
                    answer = agent.ask(line)
                ui.assistant(answer)
                ui.plan_summary(agent.last_plan)
        except EOFError:
            ui.goodbye()
            return 0
        except KeyboardInterrupt:
            ui.write()
            ui.goodbye()
            return 130
        except (UniMateError, OSError, UnicodeError, sqlite3.Error, ValueError) as exc:
            ui.error(str(exc))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="unimate", description="Your local Python and Java study assistant")
    sub = parser.add_subparsers(dest="command")
    student_cli.register(sub)
    sub.add_parser("doctor", help="check the local Ollama server and configured models")
    sub.add_parser("seed-demo", help="add the two original example tasks once")
    ingest = sub.add_parser("ingest", help="index educational notes")
    ingest.add_argument("--root", type=Path, default=DEFAULT_CORPUS)
    ingest.add_argument("--force", action="store_true", help="re-embed unchanged notes as well")
    ask = sub.add_parser("ask", help="ask one question")
    ask.add_argument("question")
    ask.add_argument("--file", type=Path)
    tool = sub.add_parser("tool", help="call a named skill directly; read a JSON object from stdin")
    tool.add_argument("name", choices=sorted(TOOLS))
    tool.add_argument("--file", type=Path)
    tool.add_argument("--request-id", help="stable key for retrying the same add_task operation")
    analytics = sub.add_parser("analytics", help="show deterministic student analytics")
    analytics.add_argument("--period", choices=("weekly","monthly","custom","lifetime"), default="weekly")
    analytics.add_argument("--start")
    analytics.add_argument("--end")
    analytics.add_argument("--year", type=int)
    analytics.add_argument("--month", type=int)
    analytics.add_argument("--language", choices=("python","java"))
    analytics.add_argument("--focus", choices=("overview","tasks","learning","goals","recommendations"), default="overview")
    database = sub.add_parser("database", help="check, back up, or restore SQLite data")
    database.add_argument("action", choices=("check", "backup", "restore"))
    database.add_argument("path", nargs="?", type=Path, help="backup file for backup/restore")
    database.add_argument("--to", type=Path, help="new data directory for restore")
    sub.add_parser("chat", help="start an interactive session")
    args = parser.parse_args(argv)
    store = None
    try:
        logging.basicConfig(level=os.getenv("UNIMATE_LOG_LEVEL", "WARNING").upper())
        settings = Settings.load()
        runtime = Ollama(settings)
        if args.command == "doctor":
            models = runtime.models()
            absent = {settings.model, settings.embedding} - models
            if absent:
                raise UniMateError("Missing Ollama models: " + ", ".join(sorted(absent)))
            print(f"Ollama ready: {settings.model}, {settings.embedding}")
            return 0
        if args.command == "database" and args.action == "restore":
            if args.path is None or args.to is None:
                raise UniMateError("Restore requires BACKUP and --to NEW_DATA_DIRECTORY.")
            print(json.dumps(verified_restore(args.path, args.to), ensure_ascii=False, indent=2))
            return 0
        store = Store(settings.data)
        knowledge = Knowledge(store, runtime)
        skills = Skills(store, knowledge, runtime)
        if args.command in student_cli.ACTIONS:
            raw = args.json
            if raw is None:
                raw = "" if sys.stdin.isatty() else sys.stdin.read(20001).strip()
            result = student_cli.execute(store.student, args.command, args.action, raw, store.productivity, skills.learning)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "database":
            if args.action == "check":
                if args.path is not None or args.to is not None:
                    raise UniMateError("Database check does not accept a path.")
                result = database_report(store.db)
            elif args.action == "backup":
                if args.path is None or args.to is not None:
                    raise UniMateError("Backup requires a destination file and no --to option.")
                result = verified_backup(store.db, args.path)
            else:  # Restore returns before opening the active data store.
                raise UniMateError("Invalid database operation.")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == "seed-demo":
            from task import tasks
            for task in tasks:
                store.add(task["title"], task["scheduled_date"], task["due_date"],
                          request_id=f"prototype:{task['id']}", origin="demo")
            print("Demo tasks ready.")
            return 0
        if args.command == "ingest":
            print(json.dumps(knowledge.ingest(args.root, force=args.force)))
            return 0
        if args.command == "analytics":
            values = {key:getattr(args,key) for key in ("period","start","end","year","month","language","focus")
                      if getattr(args,key) is not None}
            print(skills.execute("student_analytics", values))
            return 0
        agent = Agent(skills)
        if getattr(args, "file", None):
            agent.attachment = load_file(args.file)
        if args.command == "ask":
            print(agent.ask(args.question))
        elif args.command == "tool":
            raw = sys.stdin.read(20001)
            if len(raw) > 20000:
                raise UniMateError("Tool arguments too large.")
            if args.request_id and (args.name != "add_task" or len(args.request_id) > 128):
                raise UniMateError("Use a request ID of at most 128 characters with add_task.")
            key = "cli:" + args.request_id if args.request_id else None
            result = skills.execute(args.name, json.loads(raw or "{}"), agent.attachment, key)
            print(render(args.name, result))
        else:
            return interactive_chat(agent, skills, store, settings)
        return 0
    except (UniMateError, OSError, ValueError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if store:
            store.db.close()


if __name__ == "__main__":
    raise SystemExit(main())
