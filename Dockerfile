FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY tpm_mcp_core ./tpm_mcp_core
COPY skills ./skills
COPY swarms ./swarms
COPY scripts ./scripts
COPY docs/full_registry.json ./docs/full_registry.json
COPY claude-native-skills/skills_bundle.json ./claude-native-skills/skills_bundle.json

ARG SKILL_SLUG=skill-discovery-server
ENV SKILL_SLUG=${SKILL_SLUG}

CMD ["sh", "-c", "python3 /app/skills/${SKILL_SLUG}/server.py"]
