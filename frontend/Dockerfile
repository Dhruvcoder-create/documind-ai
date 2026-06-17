# Multi-stage Dockerfile for React Vite production builds
# Stage 1: Build compilation
FROM node:18-alpine AS build

WORKDIR /workspace

COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

# Stage 2: Serve files via lightweight Nginx
FROM nginx:1.25-alpine

# Copy built artifacts from Stage 1
COPY --from=build /workspace/dist /usr/share/nginx/html

# Copy custom Nginx configuration to support HTML5 History Routing API
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
