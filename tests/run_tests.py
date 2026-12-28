"""Zero-dependency test runner for tools/pcb_optimize.py.

pytest is not present in the KiCad-bundled python, so this runner implements
just enough: import the module, discover test_* functions in Test* classes and
at module level, run them, report pass/fail, exit non-zero on failure.

    "C:\\Users\\Darsh Gupta\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" tests\\run_tests.py
"""

import importlib.util
import inspect
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect(mod):
    out = []
    for name, obj in vars(mod).items():
        if name.startswith("test_") and inspect.isfunction(obj):
            out.append((f"{name}", None, obj))
        elif name.startswith("Test") and inspect.isclass(obj):
            inst = obj()
            for m in dir(inst):
                if m.startswith("test_"):
                    out.append((f"{name}.{m}", inst, getattr(inst, m)))
    return out


def main():
    test_file = os.path.join(HERE, "test_pcb_optimize.py")
    if not os.path.exists(test_file):
        print("no test file found")
        return 1
    mod = load(test_file, "test_pcb_optimize")
    tests = collect(mod)
    passed = failed = skipped = 0
    failures = []
    for label, inst, fn in tests:
        try:
            fn() if inst is None else fn()
            passed += 1
            print(f"  PASS  {label}")
        except AssertionError as e:
            failed += 1
            failures.append((label, f"AssertionError: {e}"))
            print(f"  FAIL  {label}  <- {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            failures.append((label, traceback.format_exc()))
            print(f"  ERROR {label}  <- {type(e).__name__}: {e}")
    print("\n" + "=" * 70)
    print(f" {passed} passed, {failed} failed, {len(tests)} total")
    if failures:
        print("\nFAILURES:")
        for label, tb in failures:
            print(f"\n--- {label} ---\n{tb}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
