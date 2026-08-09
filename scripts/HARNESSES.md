# Post-smoke harnesses

The `bridge-smoke` job in `.github/workflows/headless-e2e.yml` runs four checks
against a real headless openDAW instance, in this order. Each one is a separate
step, and each step ends with `exit ${PIPESTATUS[0]}`.

That last detail is the whole reason this file exists. Every step is written as
`python scripts/x.py 2>&1 | tee /tmp/x.log`, and the exit status of a pipeline in
bash is the status of its **last** command -- `tee`, which practically always
succeeds. Without the explicit `exit ${PIPESTATUS[0]}` the three harnesses below
reported success for months while never executing a single line: they all died on
`from server import OpendawServer` because the repository root was not on
`sys.path`. See #66.

| Step | Script | Exits non-zero when |
| --- | --- | --- |
| smoke | `tests/e2e/test_bridge_smoke.py` | any of its 16 checks fails |
| bench | `scripts/bench_bridge.py` | an operation had zero successful iterations, or p95 < p50 |
| eval | `scripts/eval_harness.py` | it raises -- **not** on a low score, see gaps below |
| golden | `scripts/golden_render.py` | the render fingerprint differs from the committed baseline |

## Environment

| Variable | Default | Used by |
| --- | --- | --- |
| `OPENDAW_URL` | `https://localhost:5174` | all |
| `OPENDAW_EXPORT_DIR` | `/tmp/exports` | all |
| `BENCH_ITERATIONS` | `5` | bench |
| `BENCH_OUTPUT` | `/tmp/bench_results.json` | bench |
| `EVAL_OUTPUT` | `/tmp/eval_results.json` | eval |
| `EVAL_HISTORY` | `/tmp/eval_history.json` | eval, keeps the last 50 runs |
| `OPENDAW_REGEN_GOLDEN` | unset | golden, regenerates the baseline instead of comparing |

## What each harness actually asserts

**smoke** creates a synth track, writes a note, adds a Delay, renders, and
analyses the result. It is the only check that has ever been green for real:
16 passed, 0 failed. A healthy render is 245 649 samples with `max_sample`
around 0.37, and `analyze_track` reports about -16.1 LUFS at 120 BPM.

**bench** measures p50/p95 latency of `get_full_project_state`, `set_bpm`,
`create_synth_track`, `create_note` and `render_full`. First real numbers, from
the run that exposed #66: reads about 1.1 ms, `set_bpm` about 0.9 ms, and a full
render between 879 and 1110 ms. Percentiles use nearest-rank on a sorted sample,
so p95 can never drop below p50 -- an earlier off-by-one did exactly that and is
covered by #71.

**eval** runs seven scenarios (techno, dnb, ambient, LUFS target, sidechain,
stereo, fx chain) and scores each one check by check. Individual check failures
are caught and recorded rather than raised, which is why a red eval step means a
real crash, not a low score.

**golden** renders a fixed project and compares a fingerprint over sample count,
sample rate, channel count, peak sample, duration, and finiteness. On a machine
with no baseline it creates one and returns 0.

## Known gaps

- **eval exits 0 no matter how low the score is.** `overall_score` is written to
  the artifact and the history file, and then the script simply ends. A run
  scoring 0.1 is indistinguishable from a perfect one at the CI level. The
  threshold should be set from observed data once a full run has completed, not
  guessed in advance, so this is deliberately not gated yet.
- **Effect parameter names in the eval scenarios are unverified.** The scenarios
  set `drive`, `cutoff`, `time` and `mix` on various effects, and the return
  values are never checked. `mcp_opendaw_set_effect_parameter` reports failure by
  returning `{"error": ...}` rather than raising, so a wrong name is silent.
  Note that `Revamp` is a parametric EQ configured through the dedicated
  `mcp_opendaw_set_revamp_filter` tool, not through a generic `cutoff` parameter.
- **No golden baseline is committed.** `tests/golden/render_golden.json` does not
  exist in the repository, so every CI run takes the create-and-pass path and the
  comparison has never run.

## Running them locally

Start the test host first, then run any harness from the repository root:

```bash
cd tests/e2e/test_host && npm install && npx vite --port 5174 --host 0.0.0.0 &
python scripts/bench_bridge.py
python scripts/eval_harness.py
python scripts/golden_render.py
```

The scripts insert the repository root into `sys.path` themselves, so no
`PYTHONPATH` juggling is required.
