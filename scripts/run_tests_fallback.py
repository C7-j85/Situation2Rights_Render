"""Runs the test-suite. Uses pytest when it is installed (the supported way: it provides fixtures such as `monkeypatch`);
otherwise falls back to a minimal runner that skips tests needing fixtures. Prefer: python -m pytest"""
import importlib, inspect, pathlib, sys, traceback

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    import pytest
except ImportError:
    pytest = None
if pytest is not None:
    sys.exit(pytest.main(["-q", str(ROOT / "tests")]))

passed = failed = skipped = 0
for f in sorted((ROOT / "tests").glob("test_*.py")):
    mod = importlib.import_module(f"tests.{f.stem}")
    for name in sorted(n for n in dir(mod) if n.startswith("test_")):
        fn = getattr(mod, name)
        if inspect.signature(fn).parameters:        # needs pytest fixtures
            skipped += 1; print("SKIP (needs pytest)", f.stem, name); continue
        try:
            fn(); passed += 1; print("PASS", f.stem, name)
        except Exception:
            failed += 1; print("FAIL", f.stem, name); traceback.print_exc()
print(f"\n{passed} passed, {failed} failed, {skipped} skipped (install pytest to run those)"); sys.exit(1 if failed else 0)
