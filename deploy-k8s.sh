#!/bin/bash

set -e

cd "$(dirname "$0")"

echo "Starting Minikube"
minikube start --driver=docker

minikube addons enable metrics-server

echo "Building images"

docker build -t backend:latest ./backend
docker build -t transactions:latest ./transactions
docker build -t studentportfolio:latest ./studentportfolio

echo "Loading images"

minikube image load backend:latest
minikube image load transactions:latest
minikube image load studentportfolio:latest

echo "Checking Kubernetes Secret"

if ! minikube kubectl -- get secret backend-secret >/dev/null 2>&1; then
    minikube kubectl -- create secret generic backend-secret \
      --from-literal=secret-key="$(openssl rand -hex 32)"
fi

echo "Applying Kubernetes files"

minikube kubectl -- apply -f k8s/

echo "Checking deployments"

for app in backend transactions studentportfolio nginx
do
    minikube kubectl -- rollout status deployment/$app --timeout=300s
done

minikube kubectl -- rollout status statefulset/mongo --timeout=300s

minikube kubectl -- get pods
minikube kubectl -- get services
minikube kubectl -- get hpa

echo "Deployment completed"
