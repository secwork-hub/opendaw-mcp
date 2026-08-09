# 0005-fix-harness-sys-path

Fix #66: the three post-smoke harnesses die on `from server import OpendawServer` because scripts/ is sys.path[0] rather than the repo root. Also point golden_render.py at the tests/golden/ directory its own docstring documents.

Tracked in ##66.

### `_REPO_ROOT`

in `scripts/bench_bridge.py` -- **3** match(es).

```python
       26  # stdout through `tee` without restoring PIPESTATUS, so the job reported success
       27  # while the benchmark produced nothing at all. See issue #66.
>      28  _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
       29  if _REPO_ROOT not in sys.path:
       30      sys.path.insert(0, _REPO_ROOT)
```

```python
       27  # while the benchmark produced nothing at all. See issue #66.
       28  _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
>      29  if _REPO_ROOT not in sys.path:
       30      sys.path.insert(0, _REPO_ROOT)
       31  
```

```python
       28  _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
       29  if _REPO_ROOT not in sys.path:
>      30      sys.path.insert(0, _REPO_ROOT)
       31  
       32  OPENDAW_URL = os.environ.get("OPENDAW_URL", "https://localhost:5174")
```

### `_REPO_ROOT`

in `scripts/eval_harness.py` -- **3** match(es).

```python
       32  # ModuleNotFoundError on every run. All seven scenarios have never executed.
       33  # See issue #66.
>      34  _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
       35  if _REPO_ROOT not in sys.path:
       36      sys.path.insert(0, _REPO_ROOT)
```

```python
       33  # See issue #66.
       34  _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
>      35  if _REPO_ROOT not in sys.path:
       36      sys.path.insert(0, _REPO_ROOT)
       37  
```

```python
       34  _REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
       35  if _REPO_ROOT not in sys.path:
>      36      sys.path.insert(0, _REPO_ROOT)
       37  
       38  OPENDAW_URL = os.environ.get("OPENDAW_URL", "https://localhost:5174")
```

### `_REPO_ROOT`

in `scripts/golden_render.py` -- **4** match(es).

```python
       19  # ModuleNotFoundError on every run. No golden fingerprint has ever been written.
       20  # See issue #66.
>      21  _REPO_ROOT = Path(__file__).resolve().parent.parent
       22  if str(_REPO_ROOT) not in sys.path:
       23      sys.path.insert(0, str(_REPO_ROOT))
```

```python
       20  # See issue #66.
       21  _REPO_ROOT = Path(__file__).resolve().parent.parent
>      22  if str(_REPO_ROOT) not in sys.path:
       23      sys.path.insert(0, str(_REPO_ROOT))
       24  
```

```python
       21  _REPO_ROOT = Path(__file__).resolve().parent.parent
       22  if str(_REPO_ROOT) not in sys.path:
>      23      sys.path.insert(0, str(_REPO_ROOT))
       24  
       25  # The docstring above documents tests/golden/render_golden.json, but
```

```python
       26  # Path(__file__).parent is scripts/, so this resolved to scripts/golden/. The
       27  # mismatch went unnoticed because the script never reached the write.
>      28  GOLDEN_DIR = _REPO_ROOT / "tests" / "golden"
       29  GOLDEN_FILE = GOLDEN_DIR / "render_golden.json"
       30  
```

### `GOLDEN_`

in `scripts/golden_render.py` -- **9** match(es).

```python
       27  # mismatch went unnoticed because the script never reached the write.
>      28  GOLDEN_DIR = _REPO_ROOT / "tests" / "golden"
       29  GOLDEN_FILE = GOLDEN_DIR / "render_golden.json"
```

```python
       28  GOLDEN_DIR = _REPO_ROOT / "tests" / "golden"
>      29  GOLDEN_FILE = GOLDEN_DIR / "render_golden.json"
       30  
```

```python
       59      await server.bridge.start()
>      60      GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
       61  
```

```python
       86      if os.environ.get("OPENDAW_REGEN_GOLDEN"):
>      87          GOLDEN_FILE.write_text(json.dumps(fingerprint, indent=2))
       88          print(f"Golden file regenerated: {GOLDEN_FILE}")
```

```python
       87          GOLDEN_FILE.write_text(json.dumps(fingerprint, indent=2))
>      88          print(f"Golden file regenerated: {GOLDEN_FILE}")
       89          print(json.dumps(fingerprint, indent=2))
```

```python
       91  
>      92      if not GOLDEN_FILE.exists():
       93          GOLDEN_FILE.write_text(json.dumps(fingerprint, indent=2))
```

```python
       92      if not GOLDEN_FILE.exists():
>      93          GOLDEN_FILE.write_text(json.dumps(fingerprint, indent=2))
       94          print(f"Golden file created (first run): {GOLDEN_FILE}")
```

```python
       93          GOLDEN_FILE.write_text(json.dumps(fingerprint, indent=2))
>      94          print(f"Golden file created (first run): {GOLDEN_FILE}")
       95          print(json.dumps(fingerprint, indent=2))
```

```python
       97  
>      98      golden = json.loads(GOLDEN_FILE.read_text())
       99  
```

## Changes

- `scripts/bench_bridge.py`: replaced **1** occurrence(s)
- `scripts/eval_harness.py`: replaced **1** occurrence(s)
- `scripts/golden_render.py`: replaced **1** occurrence(s)
- `scripts/golden_render.py`: replaced **1** occurrence(s)

