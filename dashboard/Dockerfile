FROM node:22-alpine AS build
WORKDIR /dashboard
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_BASE=http://localhost:8000
ARG VITE_API_TOKEN=local-dev-token
ENV VITE_API_BASE=${VITE_API_BASE}
ENV VITE_API_TOKEN=${VITE_API_TOKEN}
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /dashboard/dist /usr/share/nginx/html
EXPOSE 80
