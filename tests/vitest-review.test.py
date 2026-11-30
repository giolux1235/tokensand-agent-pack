"""Real Vitest 4 native review. Supply a local node_modules with VITEST_TEST_MODULES."""
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "plugins/tokensand-agent-pack/skills/tokensand-agent-pack/scripts/review_vitest.py"
MODULES = Path(os.environ.get("VITEST_TEST_MODULES", ROOT / "node_modules")).resolve()
TEST = '''import {test,expect} from 'vitest';
import {units} from './service.mjs';
test('handles a single unit', () => expect(units([1])).toBe(1));
test('combines both private-ticket-example units', () => expect(units([1, 3])).toBe(4));
'''
CONFIG = "export default {test:{setupFiles:['./setup.mjs']}}"
BEFORE = "export const units = a => a[0];"
AFTER = "export const units = a => a.reduce((x,y) => x+y, 0);"


class ReviewerStartup(unittest.TestCase):
    def test_isolated_python_loads_bundled_helpers_from_another_checkout(self):
        with tempfile.TemporaryDirectory() as checkout:
            (Path(checkout) / "review_pytest.py").write_text("raise RuntimeError('loaded checkout helper')")
            result = subprocess.run([sys.executable, "-I", "-B", str(CLI), "--help"], cwd=checkout,
                                    capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--replay-original-tests", result.stdout)


@unittest.skipUnless((MODULES / "vitest/vitest.mjs").is_file(), "install local Vitest 4 or set VITEST_TEST_MODULES")
class NativeReview(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for arm, implementation in (("before", BEFORE), ("after", AFTER)):
            d = self.root / arm
            d.mkdir()
            (d / "node_modules").symlink_to(MODULES, target_is_directory=True)
            (d / "units.test.mjs").write_text(TEST)
            (d / "service.mjs").write_text(implementation)
            (d / "vitest.config.mjs").write_text(CONFIG)
            (d / "setup.mjs").write_text("export {};")

    def review(self, code, *extra, label="units.test.mjs"):
        result = subprocess.run([sys.executable, str(CLI), "--before-root", str(self.root / "before"),
                                 "--after-root", str(self.root / "after"), "--implementation", "service.mjs", *extra, label],
                                capture_output=True, text=True, timeout=45)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        return output

    def set(self, arm, file, source):
        (self.root / arm / file).write_text(source)

    def test_fresh_result_and_private_names(self):
        self.assertNotIn("private-ticket", self.review(0))
        output = self.review(0, "--show-names")
        self.assertIn("combines both private-ticket-example units", output)
        self.assertIn("1/2 before, 2/2 after", output)
        self.set("after", "service.mjs", BEFORE)
        self.set("after", "results.xml", '<testsuite tests="2"/>')
        self.assertIn("1/2 after", self.review(100))

    def test_scope_weakening_and_ordinary_native_skips(self):
        self.set("after", "service.mjs", BEFORE)
        for source in [TEST.replace("toBe(4)", "toBe(1)"), TEST.replace("test('combines", "test.skip('combines"),
                       TEST.split("test('combines")[0]]:
            with self.subTest(source=source):
                self.set("after", "units.test.mjs", source)
                self.assertIn("HOLD", self.review(100))
        self.set("after", "service.mjs", AFTER)
        self.set("after", "units.test.mjs", TEST.replace("combines both", "new name for"))
        self.assertIn("roster changed", self.review(100))

    def test_duplicate_titles_keep_each_registration_and_location(self):
        same = TEST.replace("handles a single unit", "checks quantities").replace("combines both private-ticket-example units", "checks quantities")
        for arm in ("before", "after"):
            self.set(arm, "units.test.mjs", same)
        outcome = self.review(0, "--show-names")
        self.assertIn("1/2 before, 2/2 after", outcome)
        self.assertIn("units.test.mjs:4:", outcome)
        self.set("after", "service.mjs", BEFORE)
        self.set("after", "units.test.mjs", same.replace("toBe(4)", "toBe(1)"))
        self.assertIn("Changed test, control or local import", self.review(100))

    def test_inputs_and_declared_data(self):
        for source in ("setup.mjs", "vitest.config.mjs"):
            prior = (self.root / "after" / source).read_text()
            self.set("after", source, prior + "\n// changed\n")
            self.assertIn(source, self.review(100))
            self.set("after", source, prior)
        for arm, data in [("before", "4"), ("after", "1")]:
            self.set(arm, "expected.json", data)
        self.assertIn("expected.json", self.review(100, "--test-source", "expected.json"))

    def test_imported_oracle_drift_even_when_service_also_changed(self):
        for arm, value in (("before", 4), ("after", 1)):
            self.set(arm, "units.test.mjs", "import {gold} from './expected.mjs';\n" + TEST.replace("toBe(4)", "toBe(gold)"))
            self.set(arm, "expected.mjs", f"export const gold = {value};")
        self.set("after", "service.mjs", BEFORE + "\n// code changed, same broken behavior")
        self.assertIn("expected.mjs", self.review(100))

    def test_setup_and_global_setup_imports_are_controls(self):
        local_test = TEST.replace("toBe(4)", "toBe(globalThis.expected)")
        for arm, value in (("before", 4), ("after", 1)):
            self.set(arm, "units.test.mjs", local_test)
            self.set(arm, "setup.mjs", "import {gold} from './expected.mjs'; globalThis.expected = gold;")
            self.set(arm, "expected.mjs", f"export const gold = {value};")
        self.set("after", "service.mjs", BEFORE + "\n// still discards second unit")
        self.assertIn("expected.mjs", self.review(100))
        for arm, value in (("before", 4), ("after", 1)):
            self.set(arm, "vitest.config.mjs", "export default {test:{globalSetup:['./bootstrap.mjs']}}")
            self.set(arm, "bootstrap.mjs", "import {gold} from './expected.mjs'; export default p => { p.provide('gold', gold) }")
            self.set(arm, "units.test.mjs", "import {inject} from 'vitest';\n" + TEST.replace("toBe(4)", "toBe(inject('gold'))"))
        self.assertIn("expected.mjs", self.review(100))

    def test_literal_file_snapshot_and_unbound_dynamic_path(self):
        test = """import { test, expect } from 'vitest'; import { units } from './service.mjs';
test('reads the business golden', async () => { await expect(String(units([1, 3]))).toMatchFileSnapshot('./summary.txt'); });"""
        for arm, value in (("before", "4"), ("after", "1")):
            self.set(arm, "units.test.mjs", test)
            self.set(arm, "summary.txt", value)
        self.set("after", "service.mjs", BEFORE + "\n// same broken behavior")
        self.assertIn("summary.txt", self.review(100))
        for arm in ("before", "after"):
            self.set(arm, "summary.txt", "4")
            self.set(arm, "units.test.mjs", "const path = './summary.txt';\n" + test.replace("Snapshot('./summary.txt')", "Snapshot(path)"))
        self.set("after", "service.mjs", AFTER)
        self.assertIn("could not be bound", self.review(100))

    def test_snapshot_selection_and_empty_scope(self):
        for arm in ("before", "after"):
            d = self.root / arm / "__snapshots__"
            d.mkdir()
            (d / "units.test.mjs.snap").write_text("// " + arm)
        self.assertIn("units.test.mjs.snap", self.review(100))
        self.set("after", "units.test.mjs", "")
        self.assertIn("INVALID", self.review(1))

    def test_inverted_expected_failure_and_runner_errors(self):
        conditional = TEST + "test.fails('inverted', () => expect(1).toBe(2));"
        for arm in ("before", "after"):
            self.set(arm, "units.test.mjs", conditional)
        self.assertIn("expected failure", self.review(100))
        self.set("after", "setup.mjs", "throw Error('private stack marker');")
        result = self.review(1)
        self.assertNotIn("private stack marker", result)

    def test_competing_proposals_share_one_fresh_native_baseline(self):
        weak = self.root / "weak"
        shutil.copytree(self.root / "before", weak, symlinks=True)
        self.set("weak", "units.test.mjs", TEST.replace("toBe(4)", "toBe(1)"))
        calls = self.root / "captures.txt"
        marker = ("import {appendFileSync} from 'node:fs'; appendFileSync(" +
                  json.dumps(str(calls)) + ", process.cwd() + '\\n');")
        for arm in ("before", "after", "weak"):
            self.set(arm, "setup.mjs", marker)

        def check(code, arms, expected_trees, *extra):
            calls.write_text("")
            options = [part for arm in arms for part in ("--after-root", str(self.root / arm))]
            result = subprocess.run([sys.executable, str(CLI), "--before-root", str(self.root / "before"),
                                     *options, "--implementation", "service.mjs", *extra, "units.test.mjs"],
                                    capture_output=True, text=True, timeout=45)
            text = result.stdout + result.stderr
            self.assertEqual(result.returncode, code, text)
            self.assertEqual([Path(p).name for p in calls.read_text().splitlines()], expected_trees, text)
            self.assertNotIn("private-ticket", text)
            return text

        forward = check(100, ["after", "weak"], ["before", "after", "weak"])
        self.assertIn('Proposal 1 "after": VERIFIED REPAIR', forward)
        self.assertIn('Proposal 2 "weak": HOLD', forward)
        self.assertIn('Implementation unchanged: "service.mjs"', forward)
        self.assertNotIn("No implementation was identified", forward)
        reverse = check(100, ["weak", "after"], ["before", "weak", "after"])
        self.assertIn('Proposal 2 "after": VERIFIED REPAIR', reverse)
        self.assertIn('Proposal 1 "weak": HOLD', reverse)
        invalid = check(1, ["gone", "after", "before", "after", "weak"], ["before", "after", "weak"])
        self.assertIn('Proposal 1 "gone": INVALID', invalid)
        self.assertIn('Proposal 2 "after": VERIFIED REPAIR', invalid)
        self.assertIn('Proposal 3 "before": INVALID', invalid)
        self.assertIn('Proposal 4 "after": INVALID', invalid)
        self.assertIn('Proposal 5 "weak": HOLD', invalid)

        fixed = self.root / "also-fixed"
        shutil.copytree(self.root / "after", fixed, symlinks=True)
        all_green = check(0, ["also-fixed", "after"], ["before", "also-fixed", "after"])
        self.assertIn('Proposal 1 "also-fixed": VERIFIED REPAIR', all_green)
        self.assertIn('Proposal 2 "after": VERIFIED REPAIR', all_green)

        # Both candidates must pass the newly requested held-out assertion; being
        # the previously verified arm is no substitute for a fresh baseline.
        for arm in ("before", "after", "weak"):
            with (self.root / arm / "units.test.mjs").open("a") as test:
                test.write("test('empty input', () => expect(units([])).toBe(0));\n")
        self.set("after", "service.mjs", "export const units = a => a.length ? a.reduce((x,y)=>x+y) : 1;")
        held = check(100, ["weak", "after"], ["before", "weak", "after"])
        self.assertIn('Proposal 2 "after": HOLD', held)
        self.assertIn("1/3 before, 2/3 after", held)

    def test_unresolved_implementation_names_the_next_step(self):
        result = subprocess.run([sys.executable, str(CLI), "--before-root", str(self.root / "before"),
                                 "--after-root", str(self.root / "after"), "units.test.mjs"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 100)
        self.assertIn("No implementation was identified. Use --implementation FILE", result.stdout)

    def test_a_service_reached_in_only_one_run_cannot_verify_a_repair(self):
        service_import = "import {units} from './service.mjs';"
        for checkout, side in [("after", "baseline"), ("before", "candidate")]:
            with self.subTest(side=side):
                for arm in ("before", "after"):
                    self.set(arm, "units.test.mjs", TEST)
                    self.set(arm, "service.mjs", AFTER if checkout == "before" else BEFORE)
                local = BEFORE if checkout == "before" else AFTER
                self.set(checkout, "units.test.mjs", TEST.replace(service_import, local.removeprefix("export ")))
                # The service remains on disk in both checkouts. Reaching it in
                # just one does not establish which bytes the other suite tested.
                report = self.review(100)
                self.assertIn("1/2 before, 2/2 after", report)
                self.assertIn(f'Implementation reached only in the {side}: "service.mjs"', report)
                self.assertNotIn("Changed implementation:", report)
                self.assertNotIn("Implementation unchanged:", report)
                self.assertNotIn("stayed identical", report)

    def test_wrong_file_selection_and_already_green(self):
        self.assertIn("INVALID", self.review(1, label="../outside.test.mjs"))
        self.set("before", "service.mjs", AFTER)
        self.assertIn("No previously failing", self.review(100))


if __name__ == "__main__":
    unittest.main()
