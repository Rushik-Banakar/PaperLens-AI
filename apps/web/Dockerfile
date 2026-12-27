FROM node:24-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

# Install dependencies first, so Docker reuses this layer when only code changes.
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund

# Next.js fixes the address it forwards /api/v1 requests to during the build.
ARG API_INTERNAL_URL
ENV API_INTERNAL_URL=$API_INTERNAL_URL
# "1" builds the website of the online demo.
ARG NEXT_PUBLIC_DEMO=
ENV NEXT_PUBLIC_DEMO=$NEXT_PUBLIC_DEMO
COPY . .
RUN npm run build

# The final image holds only what is needed to run the app.
FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000

COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static

USER node
EXPOSE 3000
CMD ["node", "server.js"]
