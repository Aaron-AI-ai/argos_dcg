# Unit and Property Test Execution

## Run Unit Tests

### 1. Execute all example-based unit tests

```bash
.venv/bin/pytest tests/unit -W error::ResourceWarning
```

- Expected: 42 tests pass with no warnings.
- Scope: domain models, anomaly scoring, reporting, resilience, configuration, queries, health, security, CLI and settings.

### 2. Execute property-based tests with a logged fixed seed

```bash
.venv/bin/pytest tests/property \
  --hypothesis-seed=20260721 \
  -W error::ResourceWarning
```

- Expected: 10 tests pass.
- The fixed seed satisfies PBT-08 reproduction for the release gate.
- Hypothesis shrinking remains enabled; no test suppresses shrinking or retries a flaky failure.
- The stateful repository test checks job lease transitions and optimistic configuration versions against a simplified model after every command.

To reproduce a different failing CI run, use the seed printed by that run:

```bash
.venv/bin/pytest tests/property --hypothesis-seed=REPORTED_SEED -vv
```

If Hypothesis prints an `@reproduce_failure` blob, preserve that blob while diagnosing and add the final shrunk example as an example-based regression test.

### 3. Run the coverage release gate

```bash
.venv/bin/pytest \
  -W error::ResourceWarning \
  --hypothesis-seed=20260721 \
  --cov=argos_dcg \
  --cov-branch \
  --cov-report=term \
  --cov-report=xml
```

- Expected: 94 tests pass, including the Docker artifact contract coverage added by the PoC follow-up.
- Required overall branch-aware coverage: at least 85 percent.
- Verified result: 85.27 percent.
- Machine-readable result: `coverage.xml`.

## Failure Handling

1. Preserve the failing command, seed, shrunk input and correlation-safe output.
2. Fix the implementation or test oracle without lowering coverage or suppressing warnings.
3. Add a stable example regression for any new defect.
4. Rerun unit, property and complete coverage gates.
