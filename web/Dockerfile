FROM node:24-bookworm-slim
WORKDIR /srv
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json .npmrc ./
RUN npm ci
COPY . .
RUN npm run build && chown -R node /srv/.next
ENV NODE_ENV=production
USER node
CMD ["npm","start","--","-H","0.0.0.0"]
