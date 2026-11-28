ARG NODE_BASE_IMAGE=node:22-alpine
ARG NGINX_BASE_IMAGE=nginxinc/nginx-unprivileged:stable-alpine
FROM ${NODE_BASE_IMAGE} AS build
WORKDIR /src/apps/console

RUN corepack enable && corepack prepare pnpm@11.25.0 --activate
COPY apps/console/package.json apps/console/pnpm-lock.yaml apps/console/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY apps/console/ ./
RUN pnpm build

FROM ${NGINX_BASE_IMAGE}
COPY --from=build /src/apps/console/dist/ /usr/share/nginx/html/
COPY apps/console/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/healthz >/dev/null || exit 1
