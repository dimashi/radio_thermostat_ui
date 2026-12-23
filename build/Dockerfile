FROM python:3.12-slim AS builder
WORKDIR /build
# Copy requirements from build/.dist folder
COPY build/.dist/requirements-minimal.txt .

RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
 && /opt/venv/bin/pip install --no-cache-dir -r requirements-minimal.txt \
 && /opt/venv/bin/pip list --format=freeze > /tmp/freeze.txt \
 && /opt/venv/bin/pip uninstall -y pip setuptools wheel

FROM scratch AS freeze-export
COPY --from=builder /tmp/freeze.txt /freeze.txt

FROM python:3.12-slim AS runtime
ENV VIRTUAL_ENV=/opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv

# Set the application config after dependency installation so config-specific
# builds can reuse the requirements layer.
ARG THERMO_UI_APP_CONFIG_NAME=local.toml
ENV THERMO_UI_APP_CONFIG_NAME=${THERMO_UI_APP_CONFIG_NAME}

# Copy all artifacts
COPY build/.dist/src .

# Set timezone to EST
ENV TZ=America/New_York

# Set Python path
ENV PYTHONPATH=/app

EXPOSE 8080
USER 10001:10001
CMD ["uvicorn", "thermo_ui_app:app", "--host", "0.0.0.0", "--port", "8080"]
