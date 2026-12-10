#!/bin/bash

set -e

cd "$(dirname "$0")"

echo "Starting YMB deployment"

docker compose up -d --build

echo "Checking application health"

for url in http://localhost/ http://localhost/api/login
do
    curl -f -L --retry 15 --retry-delay 3 \
        --retry-connrefused "$url" -o /dev/null

    echo "$url is working"
done

echo "Checking running containers"

docker compose ps

echo "Saving nginx logs"

docker compose logs nginx > nginx-logs.txt

echo "Deployment completed successfully"
