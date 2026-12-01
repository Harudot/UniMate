import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from unimate.__main__ import main
from unimate import student_cli
from unimate.ui import COMMAND_HELP, TerminalUI, probe_ollama


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TerminalUITests(unittest.TestCase):
    settings = SimpleNamespace(
        url="http://127.0.0.1:11434", model="qwen3.5:4b",
        embedding="qwen3-embedding:4b")

    def test_plain_banner_and_task_table(self):
        stream = io.StringIO()
        ui = TerminalUI(stream=stream)
        self.assertFalse(ui.rich)
        ui.banner(self.settings, ("success", "Connected · both models ready"))
        ui.data([{"id": 2, "title": "Practice Python", "status": "pending",
                  "scheduled_date": "2026-12-02"}], "Tasks")
        output = stream.getvalue()
        self.assertIn("UniMate  v2.0", output)
        self.assertIn("Ready · qwen3.5:4b", output)
        self.assertIn("Practice Python", output)
        self.assertNotIn("{'id':", output)

    def test_approval_panel_discloses_no_write(self):
        stream = io.StringIO()
        ui = TerminalUI(stream=stream)
        ui.data({"approval_required": True, "title": "Study Java inheritance",
                 "target_date": "2026-12-03", "estimated_minutes": 30,
                 "criteria": "Explain superclass and subclass",
                 "confirmation": "CREATE Study Java inheritance ON 2026-12-03"})
        output = stream.getvalue()
        self.assertIn("Approval required", output)
        self.assertIn("I approve CREATE Study Java inheritance ON 2026-12-03", output)
        self.assertIn("No records have been created before approval", output)
        self.assertIn("cancel", output)

    def test_no_color_forces_plain_fallback(self):
        with patch.dict("os.environ", {"NO_COLOR": "1"}):
            ui = TerminalUI(stream=io.StringIO(), force_rich=True)
        self.assertFalse(ui.rich)

    def test_rich_help_and_skills_render(self):
        stream = io.StringIO()
        with patch.dict("os.environ", {}, clear=True):
            ui = TerminalUI(stream=stream, force_rich=True)
        if not ui.rich:
            self.skipTest("Rich is not installed")
        ui.banner(self.settings, ("success", "Connected · both models ready"))
        ui.help()
        ui.skills()
        output = stream.getvalue()
        self.assertIn("Quick commands", output)
        self.assertIn("One agent. Six skills.", output)
        self.assertIn("Career Development", output)

    def test_banner_is_compact_and_horizontal_at_reference_widths(self):
        for width in (60, 80, 120):
            with self.subTest(width=width):
                stream = io.StringIO()
                with patch.dict("os.environ", {}, clear=True):
                    ui = TerminalUI(stream=stream, force_rich=True, width=width)
                ui.banner(self.settings, ("success", "Connected · both models ready"))
                lines = stream.getvalue().splitlines()
                self.assertLessEqual(max(map(len, lines)), min(76, width))
                self.assertTrue(any("▄██████▄" in line and "UniMate" in line for line in lines))

    def test_prompt_and_sources_have_distinct_compact_rendering(self):
        stream = io.StringIO()
        with patch.dict("os.environ", {}, clear=True):
            ui = TerminalUI(stream=stream, force_rich=True, width=120)
        with patch.object(ui.console, "input", return_value="hello") as prompt:
            self.assertEqual(ui.prompt(), "hello")
        prompt.assert_called_once_with("[accent.bold]❯[/] ")
        ui.assistant("A grounded answer.\nSources consulted: python/lists.md#1")
        output = stream.getvalue()
        self.assertIn("✦ UniMate", output)
        self.assertIn("↳ python/lists.md#1", output)
        self.assertNotIn("Sources consulted:", output)

    def test_approval_panel_stays_compact_on_wide_terminal(self):
        stream = io.StringIO()
        with patch.dict("os.environ", {}, clear=True):
            ui = TerminalUI(stream=stream, force_rich=True, width=120)
        ui.approval({"approval_required": True, "title": "Study Java",
                     "target_date": "2026-12-03", "estimated_minutes": 30,
                     "confirmation": "CREATE Study Java ON 2026-12-03"})
        self.assertLessEqual(max(map(len, stream.getvalue().splitlines())), 76)

    def test_probe_reports_actual_model_inventory(self):
        payload = {"models": [{"name": "qwen3.5:4b"}, {"name": "qwen3-embedding:4b"}]}
        response = FakeResponse()
        response.read = lambda *args: json.dumps(payload).encode()
        with patch("unimate.ui.urlopen", return_value=response):
            self.assertEqual(probe_ollama(self.settings), ("success", "Connected · both models ready"))

    def test_noninteractive_profile_output_stays_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            with patch.dict("os.environ", {"UNIMATE_DATA": directory}), redirect_stdout(output):
                result = main(["profile", "show", "--json", "{}"])
        self.assertEqual(result, 0)
        self.assertIsInstance(json.loads(output.getvalue()), dict)

    def test_detailed_help_has_descriptions_syntax_and_natural_examples(self):
        stream = io.StringIO()
        ui = TerminalUI(stream=stream, width=60)
        ui.command_help("tasks")
        output = stream.getvalue()
        self.assertIn("Create, inspect and update study tasks", output)
        self.assertIn("/tasks add", output)
        self.assertIn("Show my tasks for tomorrow", output)
        self.assertNotIn("Available actions:", output)

    def test_help_metadata_covers_every_deterministic_action(self):
        for group, actions in student_cli.ACTIONS.items():
            with self.subTest(group=group):
                displayed = " ".join(cell for row in COMMAND_HELP[group]["actions"] for cell in row)
                for action in actions:
                    self.assertIn(action, displayed)

    def test_skills_are_compact_and_descriptive(self):
        stream = io.StringIO()
        ui = TerminalUI(stream=stream, width=60)
        ui.skills()
        output = stream.getvalue()
        self.assertIn("One agent. Six skills.", output)
        self.assertIn("[T] Task & Time Management", output)
        self.assertIn("Ask naturally", output)
        self.assertLessEqual(max(map(len, output.splitlines())), 60)

    def test_rich_help_and_tables_respect_terminal_width(self):
        stream = io.StringIO()
        with patch.dict("os.environ", {}, clear=True):
            ui = TerminalUI(stream=stream, force_rich=True, width=60)
        if not ui.rich:
            self.skipTest("Rich is not installed")
        ui.command_help("learn")
        ui.data([{"id": 1, "title": "A very long learning task title that must fold safely",
                  "status": "pending", "scheduled_date": "2026-12-03"}], "Tasks")
        self.assertLessEqual(max(map(len, stream.getvalue().splitlines())), 60)


if __name__ == "__main__":
    unittest.main()
