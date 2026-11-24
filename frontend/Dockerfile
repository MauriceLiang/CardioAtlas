FROM node:24.22.1-alpine AS build

WORKDIR /workspace
COPY frontend/package.json frontend/package-lock.json ./frontend/
COPY data/assets/model_asset_manifest.json data/assets/mesh_map.json ./data/assets/
COPY data/assets/hra_heart_flow_manifest.json ./data/assets/
WORKDIR /workspace/frontend
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM nginx:1.28.0-alpine3.21
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /workspace/frontend/dist /usr/share/nginx/html
EXPOSE 80
