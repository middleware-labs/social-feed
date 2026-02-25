#!/usr/bin/env bash
set -euo pipefail

REGISTRY="ghcr.io/middleware-labs"
TAG="${1:-latest}"

SERVICES=(
  "user-service"
  "post-service"
  "comment-service"
  "like-service"
  "feed-service"
  "notification-service"
  "data-generator"
)

echo "==> Building and pushing to ${REGISTRY} with tag ${TAG}"

for svc in "${SERVICES[@]}"; do
  IMAGE="${REGISTRY}/social-feed-${svc}:${TAG}"
  echo ""
  echo "--- Building ${svc} -> ${IMAGE}"
  docker build -t "${IMAGE}" "./services/${svc}"
  echo "--- Pushing ${IMAGE}"
  docker push "${IMAGE}"
done

echo ""
echo "==> All images pushed successfully!"
echo "    Tag: ${TAG}"
for svc in "${SERVICES[@]}"; do
  echo "    ${REGISTRY}/social-feed-${svc}:${TAG}"
done
