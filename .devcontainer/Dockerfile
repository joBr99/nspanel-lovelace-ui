# The commit of https://github.com/nixiewright/nxwright to install (0.6.33).
ARG NXWRIGHT_REF=a37bc32c8d49144fbcef96c4e753aad59547fa85

# nxwright's VS Code extension is not published, so build it from source and
# unpack it where the VS Code Server looks for its extensions.
FROM node:22-bookworm-slim AS nxwright
ARG NXWRIGHT_REF
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git unzip \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git init -q \
    && git remote add origin https://github.com/nixiewright/nxwright \
    && git sparse-checkout set nxwright docs editors/vscode \
    && git fetch -q --depth 1 --filter=blob:none origin "$NXWRIGHT_REF" \
    && git checkout -q FETCH_HEAD
RUN cd editors/vscode \
    && npm ci --no-audit --no-fund \
    && npm run compile \
    && npx --yes @vscode/vsce@4.1.1 package --skip-license -o /nxwright.vsix \
    && unzip -q /nxwright.vsix "extension/*" -d /tmp/vsix \
    && mkdir /extensions \
    && mv /tmp/vsix/extension "/extensions/nxwright.nxwright-language-$(node -p "require('./package.json').version")"

FROM ghcr.io/home-assistant/devcontainer:addons
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip python3-venv \
    && rm -rf /var/lib/apt/lists/*
COPY --from=nxwright /src/pyproject.toml /src/README.md /src/LICENSE /tmp/nxwright/
COPY --from=nxwright /src/nxwright /tmp/nxwright/nxwright
COPY --from=nxwright /src/docs /tmp/nxwright/docs
RUN python3 -m venv /opt/nxwright \
    && /opt/nxwright/bin/pip install --no-cache-dir /tmp/nxwright \
    && ln -s /opt/nxwright/bin/nxwright /usr/local/bin/nxwright \
    && rm -rf /tmp/nxwright
COPY --from=nxwright /extensions/ /root/.vscode-server/extensions/
