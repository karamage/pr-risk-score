"""Regression tests for the composite action's shell steps."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestLabelStep(unittest.TestCase):
    def test_all_levels_update_labels_under_runner_shell(self):
        action = (ROOT / "action.yml").read_text()
        step = action.split("    - if: inputs.labels == 'true'\n", 1)[1]
        script = step.split("      run: |\n", 1)[1].split("\n    - shell: bash", 1)[0]
        script = "\n".join(line[8:] for line in script.splitlines())

        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            (temp / "jq").write_text("#!/bin/bash\nprintf '%s\\n' 'https://github.com/o/r/pull/1'\n")
            (temp / "gh").write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> "$GH_LOG"\n')
            (temp / "jq").chmod(0o755)
            (temp / "gh").chmod(0o755)
            for level in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
                for human in ("true", "false"):
                    with self.subTest(level=level, human=human):
                        log = temp / "gh.log"
                        log.write_text("")
                        env = dict(os.environ, PATH=f"{temp}:{os.environ['PATH']}",
                                   RUNNER_TEMP=directory, GH_LOG=str(log),
                                   LEVEL=level, HUMAN=human)
                        result = subprocess.run(
                            ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", script],
                            env=env, capture_output=True, text=True,
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        calls = log.read_text().splitlines()
                        want = "risk:" + level.lower()
                        add = want + (",needs-human-review" if human == "true" else "")
                        remove = ["risk:" + item for item in ("low", "medium", "high", "critical")
                                  if "risk:" + item != want]
                        if human == "false":
                            remove.append("needs-human-review")
                        self.assertIn(
                            f"pr edit https://github.com/o/r/pull/1 --add-label {add} --remove-label {','.join(remove)}",
                            calls,
                        )
