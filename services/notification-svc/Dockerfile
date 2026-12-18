# Build stage: install the service and its exact dependency versions into a venv.
FROM python:3.14.11-slim-trixie AS build
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
WORKDIR /src
COPY pyproject.toml constraints.txt ./
COPY src ./src
# Not editable (-e): the package is copied into the venv and its .pyc files are
# compiled now, so nothing needs to be written at runtime. constraints.txt pins
# the transitive dependencies too (ADR-042).
RUN pip install --no-cache-dir --disable-pip-version-check -c constraints.txt . \
 && pip uninstall -y --disable-pip-version-check pip

# Runtime stage: the same Python, the venv, and a non-root user. No compiler, no source tree.
FROM python:3.14.11-slim-trixie
# Security fixes (ADR-066): Debian 13 updates newer than the base image
# (e.g. passwd), and no pip at runtime, in the venv (build stage) or in the
# system Python: nothing installs packages in the container, and pip's
# bundled copies of urllib3, msgpack and setuptools had HIGH findings.
# Jenkins passes today's date: a new value makes Docker run the upgrade again
# instead of reusing a cached layer with older packages.
ARG SECURITY_UPDATES_DATE
RUN apt-get update \
 && apt-get upgrade -y \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
 && python -m pip uninstall -y --disable-pip-version-check --root-user-action=ignore pip
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
# No curl in the slim image; Python's own urllib asks /readyz (a non-200 raises, exit 1).
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/readyz', timeout=2)"]
CMD ["python", "-m", "notification_svc"]