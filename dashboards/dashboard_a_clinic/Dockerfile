# Dashboard A (clinic portal, Next.js). Synthetic data only; state is in memory and reset by POST /api/reset.
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:20-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build /app ./
EXPOSE 3001
HEALTHCHECK --interval=15s --timeout=5s --retries=10 CMD wget -qO- http://localhost:3001/login >/dev/null || exit 1
CMD ["npm", "start"]
