# ADR-042 Python transitive dependencies locked with `constraints.txt`

- **Problem:** `pyproject.toml` pins only the direct dependencies of payment-svc and notification-svc. Their own dependencies (pydantic, starlette, anyio, …) float, so two image builds on different days could contain different code (BUILD_PLAN open item, due with the Dockerfiles).
- **Options:** Leave them unlocked; a `constraints.txt` from `pip freeze`; a hash-checked lock file from pip-tools or uv.
- **Decision:** Each Python service with dependencies commits a `constraints.txt` with every runtime package at an exact version. It is produced by `pip freeze` in a clean Linux `python:3.14.10-slim-trixie` container after `pip install .` (the command is in the file's header). The Dockerfile installs with `pip install -c constraints.txt .`. data-generator has no dependencies, so it has no file.
- **Why:** Plain pip, no extra tool to install or explain. Freezing inside the same Linux image as the runtime gives the Linux package set (a Windows freeze can differ, e.g. `colorama`). `pyproject.toml` stays the place where direct dependencies are chosen.
- **Consequences:**
  - No hashes: integrity relies on PyPI over HTTPS plus the Trivy scan. pip-tools/uv with `--require-hashes` is the upgrade path if that is ever needed.
  - Changing a dependency means regenerating the file in the same commit; a stale file fails the build with a version conflict, which is visible.
  - The developer `.venv` (`pip install -e ".[dev]"`) is not constrained; CI uses the image build.
