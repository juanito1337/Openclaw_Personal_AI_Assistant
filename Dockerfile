# syntax=docker/dockerfile:1.7

# M7 supply-chain inputs. Human-readable tags document upstream versions while
# the digest is the immutable build input. Keep these values synchronized with
# docker/supply-chain.lock.json and tests/test_m7_supply_chain.py.
ARG OPENCLAW_BASE_IMAGE=ghcr.io/openclaw/openclaw:2026.7.1-2@sha256:8789721d2e9b24b780a1504b56deb4c6bd5c7dbf96a1dd117e7c45c2ed72c8ac
ARG NODE_BASE_IMAGE=node:24-alpine3.22@sha256:191c9f0080fcbbc6547a85dc0ff7988072214a355aabdc1d2ec55a7dae5eea8a
ARG PYTHON_BASE_IMAGE=python:3.11-alpine3.22@sha256:a4fc589b32e824f3f02ed9d7e7be19518aa47e105b80416336af9f202275a489
ARG CADDY_BASE_IMAGE=docker.io/library/caddy:2.11.7-alpine@sha256:d8542f48d34a9cf4e4c11a478865229840e87e4c96ea3f439101f31a5d35f75f
ARG HIMALAYA_VERSION=1.2.0
ARG HIMALAYA_ARCHIVE_SHA256=e04e6382e3e664ef34b01afa1a2216113194a2975d2859727647b22d9b36d4e4
ARG HIMALAYA_SHA256=9529d2584add1c4343f32524e6f985e7c98d491f3b854747318020eb1ec1df7f
ARG OPENCLAW_SOURCE_REVISION=local
ARG OPENCLAW_BUILD_CREATED=1970-01-01T00:00:00Z
ARG SOURCE_DATE_EPOCH=0
# Every supported build path passes the version from RELEASE.json explicitly.
# A direct unversioned docker build must not accidentally claim a product release.
ARG OPENCLAW_VERSION=unreleased
ARG OPENCLAW_SOURCE_URL=https://github.com/juanito1337/Openclaw_Personal_AI_Assistant

FROM scratch AS agent-source
COPY VERSION RELEASE.json AGENTS.md HEARTBEAT.md README.md CHANGELOG.md /
COPY mail_agent /mail_agent
COPY personal_assistant /personal_assistant
COPY skills/personal-assistant /skills/personal-assistant
COPY scripts/assistant.sh scripts/mail-agent.sh scripts/ollama-priority-proxy.sh /scripts/
COPY docker/entrypoint.sh docker/healthcheck.sh docker/job_loop.py docker/clamav-update.sh \
     docker/clamd.sh docker/clamav-socket-init.sh \
     docker/himalaya-agent-guard.sh /docker/
COPY docker/scripts/nextcloud-talk-config.py /docker/
COPY docker/patch-control-ui-setup.py /docker/

FROM ${OPENCLAW_BASE_IMAGE} AS openclaw-source

# The official static binary is immutable. Remove the upstream low-port file
# capability: our non-root service binds 8443 with ALL capabilities dropped.
FROM ${CADDY_BASE_IMAGE} AS caddy-source
RUN setcap -r /usr/bin/caddy

FROM ${NODE_BASE_IMAGE} AS openclaw-plugin-builder
WORKDIR /plugins
COPY docker/openclaw-plugins/package.json docker/openclaw-plugins/package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --legacy-peer-deps --no-audit --no-fund \
    && test "$(node -p 'require("./node_modules/@openclaw/brave-plugin/package.json").version')" = "2026.7.1" \
    && test "$(node -p 'require("./node_modules/@openclaw/nextcloud-talk/package.json").version')" = "2026.7.1" \
    && test "$(node -p 'require("./node_modules/@openclaw/signal/package.json").version')" = "2026.7.1" \
    && test -s node_modules/@openclaw/brave-plugin/openclaw.plugin.json \
    && test -s node_modules/@openclaw/nextcloud-talk/openclaw.plugin.json \
    && test -s node_modules/@openclaw/signal/openclaw.plugin.json

# The upstream OpenClaw image is immutable, so security fixes released between
# upstream image revisions are overlaid from a separate integrity-locked tree.
FROM ${NODE_BASE_IMAGE} AS openclaw-security-override-builder
WORKDIR /overrides
COPY docker/openclaw-security-overrides/package.json \
     docker/openclaw-security-overrides/package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund \
    && test "$(node -p 'require("./node_modules/cross-spawn/package.json").version')" = "7.1.1" \
    && test "$(node -p 'require("./node_modules/dompurify/package.json").version')" = "3.4.17" \
    && test "$(node -p 'require("./node_modules/proxy-addr/package.json").version')" = "2.0.8" \
    && test "$(node -p 'require("./node_modules/forwarded/package.json").version')" = "0.2.0" \
    && test "$(node -p 'require("./node_modules/ipaddr.js/package.json").version')" = "1.9.1"

FROM ${NODE_BASE_IMAGE} AS himalaya-builder
ARG HIMALAYA_VERSION
ARG HIMALAYA_ARCHIVE_SHA256
ARG HIMALAYA_SHA256
SHELL ["/bin/ash", "-o", "pipefail", "-c"]
ADD --checksum=sha256:e04e6382e3e664ef34b01afa1a2216113194a2975d2859727647b22d9b36d4e4 \
    https://github.com/pimalaya/himalaya/releases/download/v1.2.0/himalaya.x86_64-linux.tgz \
    /tmp/himalaya.tgz
RUN test "$HIMALAYA_ARCHIVE_SHA256" = "e04e6382e3e664ef34b01afa1a2216113194a2975d2859727647b22d9b36d4e4" \
    && mkdir -p /opt/himalaya/bin \
    && tar --extract --gzip --file /tmp/himalaya.tgz --directory /opt/himalaya/bin himalaya \
    && rm /tmp/himalaya.tgz \
    && chmod 0555 /opt/himalaya/bin/himalaya \
    && touch --date=@0 /opt/himalaya/bin/himalaya \
    && actual=$(sha256sum /opt/himalaya/bin/himalaya | cut -d' ' -f1) \
    && printf 'himalaya-sha256=%s\n' "$actual" \
    && test "$actual" = "$HIMALAYA_SHA256" \
    && test "$(/opt/himalaya/bin/himalaya --version | sed -n '1s/^himalaya v\([^ ]*\).*/\1/p')" = "${HIMALAYA_VERSION}"

FROM ${NODE_BASE_IMAGE} AS runtime
ARG OPENCLAW_SOURCE_REVISION
ARG OPENCLAW_BUILD_CREATED
ARG OPENCLAW_VERSION
ARG OPENCLAW_SOURCE_URL
ARG HIMALAYA_SHA256
LABEL org.opencontainers.image.title="OpenClaw Personal Assistant runtime" \
      org.opencontainers.image.description="Gateway and workers with verified mail, OCR and antivirus dependencies" \
      org.opencontainers.image.version="${OPENCLAW_VERSION}" \
      org.opencontainers.image.created="${OPENCLAW_BUILD_CREATED}" \
      org.opencontainers.image.source="${OPENCLAW_SOURCE_URL}" \
      org.opencontainers.image.revision="${OPENCLAW_SOURCE_REVISION}" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="node:24-alpine3.22" \
      org.opencontainers.image.base.digest="sha256:191c9f0080fcbbc6547a85dc0ff7988072214a355aabdc1d2ec55a7dae5eea8a" \
      org.opencontainers.image.openclaw.role="runtime" \
      org.opencontainers.image.openclaw.nextcloud-access="1" \
      org.opencontainers.image.openclaw.setup-owner="1" \
      org.opencontainers.image.openclaw.layout-min="1" \
      org.opencontainers.image.openclaw.layout-max="3" \
      org.opencontainers.image.openclaw.layout-current="3"

USER 0
SHELL ["/bin/ash", "-o", "pipefail", "-c"]
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Every direct package and every external image is immutable. The upstream
# OpenClaw filesystem is used only as the verified source for /app; the runtime
# OS is the substantially smaller Alpine base measured for M7.
RUN apk add --no-cache \
       bash=5.2.37-r0 \
       ca-certificates=20261020-r0 \
       curl=8.14.1-r4 \
       jq=1.8.2-r0 \
       rsync=3.5.2-r1 \
       sqlite=3.49.2-r1 \
       zstd=1.6.0-r1 \
       procps-ng=4.0.4-r3 \
       tini=0.19.0-r3 \
       python3=3.12.16-r0 \
       poppler-utils=25.04.0-r0 \
       tesseract-ocr=5.5.0-r2 \
       tesseract-ocr-data-deu=5.5.0-r2 \
       tesseract-ocr-data-eng=5.5.0-r2 \
       tzdata=2026f-r0 \
       clamav=1.4.3-r0 \
       freshclam=1.4.3-r0

COPY --from=openclaw-source /app /app
RUN rm -rf /app/node_modules/proxy-addr /app/node_modules/forwarded /app/node_modules/dompurify \
           /app/node_modules/cross-spawn
COPY --from=openclaw-security-override-builder /overrides/node_modules/cross-spawn \
     /app/node_modules/cross-spawn
COPY --from=openclaw-security-override-builder /overrides/node_modules/path-key \
     /app/node_modules/cross-spawn/node_modules/path-key
COPY --from=openclaw-security-override-builder /overrides/node_modules/shebang-command \
     /app/node_modules/cross-spawn/node_modules/shebang-command
COPY --from=openclaw-security-override-builder /overrides/node_modules/shebang-regex \
     /app/node_modules/cross-spawn/node_modules/shebang-regex
COPY --from=openclaw-security-override-builder /overrides/node_modules/which \
     /app/node_modules/cross-spawn/node_modules/which
COPY --from=openclaw-security-override-builder /overrides/node_modules/isexe \
     /app/node_modules/cross-spawn/node_modules/isexe
COPY --from=openclaw-security-override-builder /overrides/node_modules/dompurify \
     /app/node_modules/dompurify
COPY --from=openclaw-security-override-builder /overrides/node_modules/proxy-addr \
     /app/node_modules/proxy-addr
COPY --from=openclaw-security-override-builder /overrides/node_modules/forwarded \
     /app/node_modules/forwarded
COPY --from=openclaw-security-override-builder /overrides/node_modules/ipaddr.js \
     /app/node_modules/proxy-addr/node_modules/ipaddr.js
COPY --from=openclaw-plugin-builder /plugins/node_modules /opt/openclaw-plugins/node_modules
RUN rm -rf /app/node_modules/@vitest/browser \
       /usr/local/share/corepack \
       /usr/local/lib/node_modules/npm/node_modules/tar \
    && cp -a /app/node_modules/tar /usr/local/lib/node_modules/npm/node_modules/tar \
    && ln -s /app /opt/openclaw-plugins/node_modules/openclaw \
    && mkdir -p /opt/openclaw-plugins/node_modules/@openclaw/brave-plugin/node_modules \
                /opt/openclaw-plugins/node_modules/@openclaw/nextcloud-talk/node_modules \
                /opt/openclaw-plugins/node_modules/@openclaw/signal/node_modules \
    && ln -s /app /opt/openclaw-plugins/node_modules/@openclaw/brave-plugin/node_modules/openclaw \
    && ln -s /app /opt/openclaw-plugins/node_modules/@openclaw/nextcloud-talk/node_modules/openclaw \
    && ln -s /app /opt/openclaw-plugins/node_modules/@openclaw/signal/node_modules/openclaw \
    && ln -s /app/openclaw.mjs /usr/local/bin/openclaw \
    && test "$(node -p 'require("/opt/openclaw-plugins/node_modules/@openclaw/brave-plugin/package.json").version')" = "2026.7.1" \
    && test "$(node -p 'require("/opt/openclaw-plugins/node_modules/@openclaw/nextcloud-talk/package.json").version')" = "2026.7.1" \
    && test "$(node -p 'require("/opt/openclaw-plugins/node_modules/@openclaw/signal/package.json").version')" = "2026.7.1" \
    && test "$(node -p 'require("/app/node_modules/cross-spawn/package.json").version')" = "7.1.1" \
    && test "$(node -p 'require("/app/node_modules/proxy-addr/package.json").version')" = "2.0.8" \
    && test "$(node -p 'require("/app/node_modules/dompurify/package.json").version')" = "3.4.17" \
    && test "$(node -p 'require("/app/node_modules/proxy-addr/node_modules/ipaddr.js/package.json").version')" = "1.9.1" \
    && test "$(node -p 'require("/usr/local/lib/node_modules/npm/node_modules/tar/package.json").version')" = "7.5.19" \
    && test "$(openclaw --version)" = "OpenClaw 2026.7.1"

COPY --from=himalaya-builder /opt/himalaya/bin/himalaya /usr/local/libexec/openclaw/himalaya
COPY --from=agent-source / /opt/openclaw-agent
COPY docker/openclaw-personal-assistant-plugin /opt/openclaw-plugins/personal-assistant-tools
COPY --from=agent-source /docker/himalaya-agent-guard.sh /usr/local/bin/himalaya
COPY docker/supply-chain.lock.json /usr/share/openclaw/supply-chain.lock.json
COPY docker/openclaw-plugins/contract.json /usr/share/openclaw/immutable-plugins.json
WORKDIR /opt/openclaw-agent
RUN python3 -P docker/patch-control-ui-setup.py /app/dist/control-ui \
      --lock /usr/share/openclaw/supply-chain.lock.json \
      --dompurify-module /app/node_modules/dompurify/dist/purify.es.mjs \
    && printf '%s\n' "${OPENCLAW_SOURCE_REVISION}" > /opt/openclaw-agent/SOURCE_REVISION \
    && chmod 0444 /opt/openclaw-agent/SOURCE_REVISION \
    && chmod 0555 /opt/openclaw-agent/scripts/*.sh /opt/openclaw-agent/docker/*.sh \
       /opt/openclaw-agent/docker/nextcloud-talk-config.py \
       /usr/local/bin/himalaya /usr/local/libexec/openclaw/himalaya \
    && chmod -R a-w /opt/openclaw-agent \
    && chmod -R a-w /opt/openclaw-plugins/personal-assistant-tools \
    && test -s /opt/openclaw-plugins/personal-assistant-tools/generated-tools.json \
    && test -s /opt/openclaw-plugins/personal-assistant-tools/openclaw.plugin.json \
    && node --check /opt/openclaw-plugins/personal-assistant-tools/runtime.js \
    && node --check /opt/openclaw-plugins/personal-assistant-tools/index.js \
    && mkdir -p /home/node/.openclaw/workspace /home/node/.config/himalaya /var/lib/clamav \
    && chown -R node:node /home/node/.openclaw /home/node/.config \
    && mkdir -p /run/openclaw-setup \
    && chown node:node /run/openclaw-setup \
    && chmod 0700 /run/openclaw-setup \
    && chown -R clamav:clamav /var/lib/clamav \
    && ln -sf /opt/openclaw-agent/scripts/assistant.sh /usr/local/bin/personal-assistant \
    && ln -sf /opt/openclaw-agent/scripts/mail-agent.sh /usr/local/bin/mail-agent \
    && test "$(sha256sum /usr/local/libexec/openclaw/himalaya | cut -d' ' -f1)" = "${HIMALAYA_SHA256}" \
    && test "$(/usr/local/bin/himalaya --version)" = "$(/usr/local/libexec/openclaw/himalaya --version)"

COPY docker/scripts/check-cross-spawn.mjs /tmp/check-cross-spawn.mjs
RUN node /tmp/check-cross-spawn.mjs 7.1.1 /app /opt/openclaw-plugins /opt/openclaw-agent /usr/local/lib/node_modules \
    && rm /tmp/check-cross-spawn.mjs

ENV HOME=/home/node \
    OPENCLAW_RUNTIME=container \
    OPENCLAW_NIX_MODE=1 \
    OPENCLAW_IMAGE_ROOT=/opt/openclaw-agent \
    OPENCLAW_CODE_ROOT=/opt/openclaw-agent \
    OPENCLAW_RELEASE_ROOT=/opt/openclaw-agent \
    OPENCLAW_STATE_ROOT=/home/node/.openclaw \
    OPENCLAW_WORKSPACE=/home/node/.openclaw/workspace \
    OPENCLAW_IMAGE_REVISION=${OPENCLAW_SOURCE_REVISION} \
    MAIL_AGENT_CONFIG=/home/node/.openclaw/workspace/mail_agent/config.toml \
    PERSONAL_ASSISTANT_CONFIG=/home/node/.openclaw/workspace/personal_assistant/config.toml \
    OPENCLAW_TOOLS_CONFIG=/home/node/.openclaw/workspace/personal_assistant/tools.toml \
    OPENCLAW_TOOL_DEFAULTS_CONFIG=/opt/openclaw-agent/personal_assistant/tool_defaults.toml \
    OPENCLAW_POLICY_DEFAULTS_CONFIG=/opt/openclaw-agent/personal_assistant/policy_defaults.toml \
    OPENCLAW_HIMALAYA_BINARY=/usr/local/libexec/openclaw/himalaya \
    OPENCLAW_LOG_DIR=/home/node/.openclaw/workspace/personal_assistant/data/container_logs \
    OPENCLAW_JOB_STATUS_DIR=/home/node/.openclaw/workspace/personal_assistant/data/container_jobs \
    OLLAMA_PRIORITY_ENV_FILE=/etc/openclaw-agent/ollama-priority.env \
    PYTHONPATH=/opt/openclaw-agent \
    PYTHONSAFEPATH=1 \
    PATH=/opt/openclaw-agent/scripts:/usr/local/bin:/usr/bin:/bin

USER 1000:1000
ENTRYPOINT ["/sbin/tini", "--", "/opt/openclaw-agent/docker/entrypoint.sh"]
CMD ["openclaw", "gateway", "--bind", "lan", "--port", "18789"]

FROM ${PYTHON_BASE_IMAGE} AS proxy-runtime
ARG OPENCLAW_SOURCE_REVISION
ARG OPENCLAW_BUILD_CREATED
ARG OPENCLAW_VERSION
ARG OPENCLAW_SOURCE_URL
LABEL org.opencontainers.image.title="OpenClaw Ollama priority proxy" \
      org.opencontainers.image.description="Minimal Python runtime for the Ollama coordination proxy" \
      org.opencontainers.image.version="${OPENCLAW_VERSION}" \
      org.opencontainers.image.created="${OPENCLAW_BUILD_CREATED}" \
      org.opencontainers.image.source="${OPENCLAW_SOURCE_URL}" \
      org.opencontainers.image.revision="${OPENCLAW_SOURCE_REVISION}" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="python:3.11-alpine3.22" \
      org.opencontainers.image.base.digest="sha256:a4fc589b32e824f3f02ed9d7e7be19518aa47e105b80416336af9f202275a489" \
      org.opencontainers.image.openclaw.role="proxy" \
      org.opencontainers.image.openclaw.talk-proxy="1" \
      org.opencontainers.image.openclaw.layout-min="1" \
      org.opencontainers.image.openclaw.layout-max="3" \
      org.opencontainers.image.openclaw.layout-current="3"
USER 0
RUN apk add --no-cache \
       bash=5.2.37-r0 \
       ca-certificates=20261020-r0 \
       curl=8.14.1-r4 \
       tini=0.19.0-r3 \
    && addgroup -g 1000 -S node \
    && adduser -u 1000 -S -D -G node -h /home/node -s /sbin/nologin node
COPY VERSION RELEASE.json /opt/openclaw-agent/
COPY personal_assistant/__init__.py personal_assistant/container_entrypoint.py personal_assistant/ollama_priority_proxy.py /opt/openclaw-agent/personal_assistant/
COPY personal_assistant/talk_proxy_runtime.py personal_assistant/talk_proxy_guard.py /opt/openclaw-agent/personal_assistant/
COPY --from=caddy-source /usr/bin/caddy /usr/bin/caddy
RUN caddy version > /tmp/caddy-version \
    && grep '^v2.11.7 ' /tmp/caddy-version \
    && rm /tmp/caddy-version
COPY scripts/assistant.sh scripts/mail-agent.sh scripts/ollama-priority-proxy.sh /opt/openclaw-agent/scripts/
COPY docker/entrypoint.sh docker/healthcheck.sh /opt/openclaw-agent/docker/
COPY docker/supply-chain.lock.json /usr/share/openclaw/supply-chain.lock.json
WORKDIR /opt/openclaw-agent
RUN printf '%s\n' "${OPENCLAW_SOURCE_REVISION}" > SOURCE_REVISION \
    && chmod 0444 SOURCE_REVISION VERSION RELEASE.json \
    && chmod 0555 scripts/*.sh docker/*.sh \
    && chmod -R a-w /opt/openclaw-agent \
    && install -d -m 0700 -o node -g node /home/node/.openclaw/workspace
ENV HOME=/home/node \
    OPENCLAW_RUNTIME=container \
    OPENCLAW_IMAGE_ROOT=/opt/openclaw-agent \
    OPENCLAW_CODE_ROOT=/opt/openclaw-agent \
    OPENCLAW_RELEASE_ROOT=/opt/openclaw-agent \
    OPENCLAW_STATE_ROOT=/home/node/.openclaw \
    OPENCLAW_WORKSPACE=/home/node/.openclaw/workspace \
    OPENCLAW_IMAGE_REVISION=${OPENCLAW_SOURCE_REVISION} \
    PYTHONPATH=/opt/openclaw-agent \
    PYTHONSAFEPATH=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/openclaw-agent/scripts:/usr/local/bin:/usr/bin:/bin
USER 1000:1000
ENTRYPOINT ["/sbin/tini", "--", "/opt/openclaw-agent/docker/entrypoint.sh"]
CMD ["/opt/openclaw-agent/scripts/ollama-priority-proxy.sh", "serve"]

FROM ${PYTHON_BASE_IMAGE} AS maintenance-runtime
ARG OPENCLAW_SOURCE_REVISION
ARG OPENCLAW_BUILD_CREATED
ARG OPENCLAW_VERSION
ARG OPENCLAW_SOURCE_URL
LABEL org.opencontainers.image.title="OpenClaw ClamAV maintenance" \
      org.opencontainers.image.description="Minimal ClamAV signature updater and freshness verifier" \
      org.opencontainers.image.version="${OPENCLAW_VERSION}" \
      org.opencontainers.image.created="${OPENCLAW_BUILD_CREATED}" \
      org.opencontainers.image.source="${OPENCLAW_SOURCE_URL}" \
      org.opencontainers.image.revision="${OPENCLAW_SOURCE_REVISION}" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.base.name="python:3.11-alpine3.22" \
      org.opencontainers.image.base.digest="sha256:a4fc589b32e824f3f02ed9d7e7be19518aa47e105b80416336af9f202275a489" \
      org.opencontainers.image.openclaw.role="maintenance" \
      org.opencontainers.image.openclaw.clamav-policy="vendor-v1" \
      org.opencontainers.image.openclaw.layout-min="1" \
      org.opencontainers.image.openclaw.layout-max="3" \
      org.opencontainers.image.openclaw.layout-current="3"
USER 0
RUN apk add --no-cache \
       bash=5.2.37-r0 \
       ca-certificates=20261020-r0 \
       clamav=1.4.3-r0 \
       freshclam=1.4.3-r0 \
       tini=0.19.0-r3
COPY VERSION RELEASE.json /opt/openclaw-agent/
COPY personal_assistant/__init__.py personal_assistant/clamav_health.py \
     personal_assistant/clamav_transport.py personal_assistant/clamav_update.py \
     personal_assistant/clamav_vendor.py personal_assistant/clamav_verify.py personal_assistant/clamd_client.py \
     personal_assistant/clamd_health.py personal_assistant/clamd_runner.py /opt/openclaw-agent/personal_assistant/
COPY docker/clamav-update.sh docker/clamd.sh docker/clamav-socket-init.sh \
     /opt/openclaw-agent/docker/
COPY docker/supply-chain.lock.json /usr/share/openclaw/supply-chain.lock.json
WORKDIR /opt/openclaw-agent
RUN printf '%s\n' "${OPENCLAW_SOURCE_REVISION}" > SOURCE_REVISION \
    && chmod 0444 SOURCE_REVISION VERSION RELEASE.json \
    && chmod 0555 docker/clamav-update.sh docker/clamd.sh docker/clamav-socket-init.sh \
    && chmod -R a-w /opt/openclaw-agent \
    && install -d -m 0750 -o clamav -g clamav /var/lib/clamav /var/log/clamav
ENV OPENCLAW_RUNTIME=container \
    OPENCLAW_IMAGE_ROOT=/opt/openclaw-agent \
    OPENCLAW_RELEASE_ROOT=/opt/openclaw-agent \
    OPENCLAW_IMAGE_REVISION=${OPENCLAW_SOURCE_REVISION} \
    PYTHONPATH=/opt/openclaw-agent \
    PYTHONSAFEPATH=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 100:101
ENTRYPOINT ["/sbin/tini", "--", "/opt/openclaw-agent/docker/clamav-update.sh"]

# Preserve the historical default: an unqualified `docker build .` produces the
# complete runtime, while Compose selects the measured smaller role targets.
FROM runtime AS final
