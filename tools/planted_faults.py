"""Break the md-viz scripts on purpose, one small fault at a time, and see whether the tests notice.

The faults are in tests/planted_faults.json. All work happens in copies in a temporary folder.
Python 3.9 or later, standard library only.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = "plugins/md-viz/skills/md-viz/scripts"
FAULTS = ROOT / "tests" / "planted_faults.json"
COPIED = ("plugins", "tests", "examples")
# The test modules of each script, the fastest one first.
MODULES = {
    "mdviz_core.py": ("test_mdviz_core", "test_readme_preservation", "test_readme_check", "test_svg_chart"),
    "svg_chart.py": ("test_svg_chart",),
    "svg_canvas.py": ("test_svg_chart",),
    "svg_drawing.py": ("test_svg_drawing", "test_svg_chart", "test_readme_check"),
    "tree_gen.py": ("test_tree_gen",),
    "gif_anim.py": ("test_gif_anim",),
    "badge.py": ("test_badges",),
    "check_env.py": ("test_check_env",),
    "readme_check.py": ("test_svg_drawing", "test_readme_check"),
}
TIME_LIMIT = 180  # Seconds for one run. A fault that makes the tests hang counts as noticed.

# Runs in the copy. The answer goes to a file, because the tests replace stdout.
RUNNER = """
import json, sys, time, unittest
with open("call.json", encoding="utf-8") as stream:
    call = json.load(stream)
seconds = {}
class Result(unittest.TextTestResult):
    def startTest(self, test):
        self.since = time.perf_counter()
        super().startTest(test)
    def stopTest(self, test):
        seconds[test.id()] = time.perf_counter() - self.since
        super().stopTest(test)
def flat(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flat(test)
        else:
            yield test
found = unittest.defaultTestLoader.loadTestsFromNames(call["modules"])
tests = [t for t in flat(found) if t.id() not in call["without"]]
if call["only"]:
    tests = [t for t in tests if t.id() in call["only"]]
tests.sort(key=lambda t: round(call["seconds"].get(t.id(), 0), 1))  # Quick tests first, tests of one class together.
runner = unittest.TextTestRunner(verbosity=0, failfast=call["stop"], resultclass=Result)
result = runner.run(unittest.TestSuite(tests))
failed = [test.id() for test, _ in result.failures + result.errors] + [test.id() for test in result.unexpectedSuccesses]
with open("answer.json", "w", encoding="utf-8") as stream:
    json.dump({"ran": result.testsRun, "failed": sorted(set(failed)), "seconds": seconds}, stream)
"""


def load_faults(path=FAULTS):
    return json.loads(path.read_text(encoding="utf-8"))


def source_of(name, root=ROOT):
    """The text of a script with \\n at the line ends, whatever the settings of git are."""
    return (root / SCRIPTS / name).read_bytes().decode("utf-8").replace("\r\n", "\n")


def problems(faults, root=ROOT, compiled=True):
    """Faults that cannot be planted, as messages."""
    found, seen = [], set()
    for fault in faults:
        name = fault["id"]
        if name in seen:
            found.append(f"{name}: this id is used twice")
        seen.add(name)
        if fault["file"] not in MODULES:
            found.append(f"{name}: unknown script {fault['file']!r}")
            continue
        text = source_of(fault["file"], root)
        times = text.count(fault["old"])
        if times != 1:
            found.append(f"{name}: 'old' occurs {times} times in {fault['file']}, not once")
        elif fault["old"] == fault["new"]:
            found.append(f"{name}: 'old' and 'new' are the same")
        elif compiled:
            try:
                compile(text.replace(fault["old"], fault["new"]), fault["file"], "exec")
            except SyntaxError as exc:  # Every test would notice that.
                found.append(f"{name}: the changed script is not valid Python: {exc}")
    return found


def copy_repository(target):
    leave_out = shutil.ignore_patterns("node_modules", "__pycache__", "output", ".git")
    for part in COPIED:
        shutil.copytree(ROOT / part, target / part, ignore=leave_out)


def run_tests(copy, modules, without=(), only=(), stop=True, seconds=None):
    """Runs test modules in a copy: (names of the failed tests, seconds of each test).

    A failed subtest has its values in the name."""
    answer = copy / "answer.json"
    if answer.exists():
        answer.unlink()
    call = {"modules": [f"tests.{name}" for name in modules], "without": list(without), "only": list(only),
            "stop": stop, "seconds": seconds or {}}
    (copy / "call.json").write_text(json.dumps(call), encoding="utf-8")
    quiet = dict.fromkeys(("stdin", "stdout", "stderr"), subprocess.DEVNULL)
    try:
        subprocess.run([sys.executable, "-B", "-c", RUNNER], cwd=str(copy), timeout=TIME_LIMIT,
                       env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), **quiet)
    except subprocess.TimeoutExpired:
        return ["(time limit)"], {}
    if not answer.exists():
        return ["(the test run ended early)"], {}
    result = json.loads(answer.read_text(encoding="utf-8"))
    return result["failed"] if result["ran"] else ["(no test ran)"], result["seconds"]


def method(name):
    """The name of a test without the values of a subtest."""
    return name.partition(" ")[0]


def plant(copy, fault, failing, seconds):
    """The name of a test that fails because of the fault, or None. failing: the tests that fail without a fault."""
    script, modules = copy / SCRIPTS / fault["file"], MODULES[fault["file"]]
    red = sorted({method(name) for name in failing})
    original = script.read_bytes()
    script.write_bytes(source_of(fault["file"], copy).replace(fault["old"], fault["new"]).encode("utf-8"))
    try:
        failed, _ = run_tests(copy, modules, without=red, seconds=seconds)
        again = [name for name in red if name.split(".")[1] in modules]
        if not failed and again:
            failed = [name for name in run_tests(copy, modules, only=again, stop=False)[0] if name not in failing]
        return " ".join(failed[0].split()) if failed else None
    finally:
        script.write_bytes(original)


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--only", action="append", metavar="ID", help="Plant only this fault. May be repeated")
    parser.add_argument("--list", action="store_true", help="List the faults and run nothing")
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1),
                        help="Runs at the same time (default: %(default)s)")
    parser.add_argument("--verbose", action="store_true", help="Also name the test that noticed each fault")
    parser.add_argument("--despite-failures", action="store_true",
                        help="Go on when tests fail without a fault, and count only new failures. "
                             "The exit code stays 1")
    args = parser.parse_args()
    faults = load_faults()
    if args.only:
        unknown = sorted(set(args.only) - {fault["id"] for fault in faults})
        if unknown:
            parser.error(f"No fault is called {', '.join(unknown)}")
        faults = [fault for fault in faults if fault["id"] in args.only]
    if args.list:
        for fault in faults:
            print(f"{fault['id']}  {fault['file']}  {fault['what']}")
        return 0
    wrong = problems(faults)
    for message in wrong:
        print(f"Error: {message}")
    if wrong:
        return 1

    started, jobs = time.monotonic(), max(1, args.jobs)
    base = Path(tempfile.mkdtemp(prefix="md-viz-faults-")).resolve()
    copies = queue.Queue()
    try:
        for number in range(jobs):
            copy_repository(base / str(number))
            copies.put(base / str(number))

        def in_copy(work, *values):
            copy = copies.get()
            try:
                return work(copy, *values)
            finally:
                copies.put(copy)

        with ThreadPoolExecutor(jobs) as pool:
            needed = sorted({module for fault in faults for module in MODULES[fault["file"]]})
            unchanged = list(pool.map(lambda module: in_copy(run_tests, [module], (), (), False), needed))
            seconds = {name: value for _, times in unchanged for name, value in times.items()}
            failing = sorted({name for names, _ in unchanged for name in names})
            red = sorted({method(name) for name in failing})
            for name in failing:
                print(f"Fails without a fault: {name}")
            if failing and (not args.despite_failures or any(name.startswith("(") for name in failing)):
                print("The unchanged tests must pass first.")
                return 1
            running = {pool.submit(in_copy, plant, fault, failing, seconds): fault for fault in faults}
            missed = 0
            for done in as_completed(running):
                fault, noticed = running[done], done.result()
                if noticed:
                    if args.verbose:
                        print(f"noticed: {fault['id']}: {noticed}", flush=True)
                else:
                    missed += 1
                    print(f"NOT NOTICED: {fault['id']} ({fault['file']}): {fault['what']}", flush=True)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"{len(faults) - missed} of {len(faults)} faults noticed in {time.monotonic() - started:.0f} s")
    if failing:
        print(f"{len(red)} tests fail without a fault.")
    return 1 if missed or failing else 0


if __name__ == "__main__":
    raise SystemExit(main())
