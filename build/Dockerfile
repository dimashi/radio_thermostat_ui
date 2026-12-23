FROM python:3.12-slim

WORKDIR /app

# Copy requirements from build/.dist folder
COPY build/.dist/requirements-minimal.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements-minimal.txt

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

CMD ["uvicorn", "thermo_ui_app:app", "--host", "0.0.0.0", "--port", "8080"]
