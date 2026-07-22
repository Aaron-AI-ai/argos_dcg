# Build Instructions

## Prerequisites

- **Runtime**: CPython 3.13; verified with 3.13.11
- **Environment and lock tool**: uv; verified with 0.9.5
- **Build backend**: Hatchling through `uv build`
- **Dependency source**: official Python Package Index packages resolved by `uv.lock`
- **System**: macOS or Linux, a writable workspace and enough space for `.venv`, `dist` and encrypted SQLite data

Runtime configuration is not needed to build the package. Running the application requires `ARGOS_ENCRYPTION_KEY`. Production additionally requires a secret-managed Streamlit OIDC file, trusted Caddy ingress and role-separated environment files. The supported names and safe placeholders are in `.env.example`, `deploy/*.env.example` and `.streamlit/secrets.toml.example`.

## Build Steps

### 1. Install locked dependencies

```bash
uv sync --frozen --all-groups
```

Expected interpreter: `.venv/bin/python` at Python 3.13.

### 2. Verify lock consistency

```bash
uv lock --check
```

This must finish without modifying `uv.lock`.

### 3. Run pre-build static gates

```bash
.venv/bin/ruff format --check .
.venv/bin/ruff check .
.venv/bin/mypy src/argos_dcg
git diff --check
```

### 4. Build the source and wheel artifacts

```bash
uv build
```

### 5. Verify build contents

```bash
unzip -l dist/argos_dcg-0.1.0-py3-none-any.whl
```

The wheel must contain `argos_dcg/adapters/storage/schema/001_initial.sql`, all Python packages and both `argos` and `argos-worker` entry points.

### 6. Generate and validate the SBOM

```bash
.venv/bin/cyclonedx-py environment .venv/bin/python \
  --pyproject pyproject.toml \
  --mc-type application \
  --output-reproducible \
  --spec-version 1.6 \
  --output-format JSON \
  --output-file dist/argos-dcg-0.1.0.cdx.json \
  --validate
.venv/bin/python -m json.tool dist/argos-dcg-0.1.0.cdx.json >/dev/null
```

## Successful Build Output

- `dist/argos_dcg-0.1.0-py3-none-any.whl`
- `dist/argos_dcg-0.1.0.tar.gz`
- `dist/argos-dcg-0.1.0.cdx.json`

The build is reproducible at the source and dependency level through `.python-version`, `pyproject.toml` and `uv.lock`. The SBOM uses reproducible CycloneDX output.

## Docker PoC Build

After creating the ignored `.env` described in `README.md`:

```bash
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps proxy -t -c /etc/nginx/nginx.conf
```

Expected images are `argos-dcg-poc:0.1.0` and `argos-dcg-proxy:1.31.3-poc`. The application image is built once by the migration service definition and reused by web and worker, preventing concurrent tag-export races.

## Troubleshooting

### uv cannot access its package cache

The cache is outside some restricted build sandboxes. Run the same `uv sync` or `uv build` command in an approved environment with access to the user's uv cache and official registry. Do not replace the lock file or add an unverified index.

### The migration SQL is absent from the wheel

Stop the release. Confirm the SQL file remains under `src/argos_dcg/adapters/storage/schema/`, rebuild, and repeat the wheel listing check.

### Caddy or systemd validation is unavailable on macOS

Validate `deploy/Caddyfile.example` with the production Caddy version and the files under `deploy/systemd/` with `systemd-analyze verify` on the target Linux host before activation.
