#!/bin/bash
# Build script for creating Docker image

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
source "$SCRIPT_DIR/image_defaults.sh"
IMAGE_NAME="${1:-$DEFAULT_IMAGE_NAME}"
IMAGE_TAG="${2:-$DEFAULT_IMAGE_TAG}"
THERMO_UI_APP_CONFIG_NAME="${THERMO_UI_APP_CONFIG_NAME:-local.toml}"
CONFIG_SUFFIX="${THERMO_UI_APP_CONFIG_NAME%.toml}"
DIST_CONFIG_PATH="$ROOT_DIR/build/.dist/src/config/$THERMO_UI_APP_CONFIG_NAME"

if [[ "$THERMO_UI_APP_CONFIG_NAME" == */* || "$THERMO_UI_APP_CONFIG_NAME" != *.toml ]]; then
    echo "Error: THERMO_UI_APP_CONFIG_NAME must be a TOML filename in src/config." >&2
    exit 1
fi

IMAGE_NAME="${IMAGE_NAME}-${CONFIG_SUFFIX}"

echo "📦 Radio Thermostat UI - Docker Build"
echo "======================================"
echo " "
echo "🔍 Step 1: Analyzing dependencies..."
cd "$ROOT_DIR"
THERMO_UI_APP_CONFIG_NAME="$THERMO_UI_APP_CONFIG_NAME" python tools/copy_app_dependencies.py

if [[ ! -f "$DIST_CONFIG_PATH" ]]; then
    echo "Error: config file was not included in the Docker build context: $DIST_CONFIG_PATH" >&2
    exit 1
fi

echo " "
echo "🐳 Step 2: Building Docker image, get list of dependency versions..."
DOCKER_BUILDKIT=1 docker build \
    -f build/Dockerfile \
    --target freeze-export \
    --output type=local,dest=./build/out \
    .

echo " "
echo "🐳 Step 3: Audit installed dependencies..."
pip-audit --disable-pip --no-deps -r ./build/out/freeze.txt

echo " "
echo "🐳 Step 3: Building final Docker image..."
docker build \
    -f build/Dockerfile \
    --build-arg "THERMO_UI_APP_CONFIG_NAME=$THERMO_UI_APP_CONFIG_NAME" \
    -t "$IMAGE_NAME:$IMAGE_TAG" \
    .

echo " "
echo "✅ Build complete!"
echo " "
echo "Image details:"
docker images "$IMAGE_NAME:$IMAGE_TAG" --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}"
echo " "
echo "To run the container:"
echo "  docker run -p 8080:8080 \\"
echo "  -v <your_gcp_secret_location>:/run/secrets/firestore-key.json:ro \\"
echo "  -e GOOGLE_APPLICATION_CREDENTIALS=/run/secrets/firestore-key.json \\"
echo "   $IMAGE_NAME:$IMAGE_TAG"
echo " "
echo "To run with environment variable for thermostat IP:"
echo "To run the container:"
echo "  docker run -p 8080:8080 \\"
echo "  -e THERMOSTAT_HOST=192.168.1.100 \\"
echo "  -v <your_gcp_secret_location>:/run/secrets/firestore-key.json:ro \\"
echo "  -e GOOGLE_APPLICATION_CREDENTIALS=/run/secrets/firestore-key.json \\"
echo "   $IMAGE_NAME:$IMAGE_TAG"
