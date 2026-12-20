FROM python:3.14.6-slim

ENV PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m pip install --no-cache-dir .
COPY action-entrypoint.py /action-entrypoint.py
WORKDIR /github/workspace
ENTRYPOINT ["python", "/action-entrypoint.py"]
