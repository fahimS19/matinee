# Build stage: install the generator into a venv.
FROM python:3.14.10-slim-trixie AS build
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
WORKDIR /src
COPY pyproject.toml ./
COPY src ./src
# Not editable (-e): the package is copied into the venv and its .pyc files are
# compiled now, so nothing needs to be written at runtime. Standard library only,
# so there is nothing to pin (no constraints.txt).
RUN pip install --no-cache-dir --disable-pip-version-check .

# Runtime stage: the same Python, the venv, and a non-root user. No compiler, no source tree.
FROM python:3.14.10-slim-trixie
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
# A client that runs once and exits: no port, no healthcheck.
CMD ["python", "-m", "data_generator"]