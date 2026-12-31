FROM node:24.24.0-bookworm@sha256:94e2ee3f505eff24c7ce2b866a6df9285f9652c42c9beefd1070ec3effc13e1f
RUN npm install -g --no-audit --no-fund n8n@2.50.21 \
 && npm cache clean --force && rm -rf /root/.npm \
 && mkdir -p /home/node/.n8n && chown node:node /home/node/.n8n
USER node
CMD ["n8n", "start"]
