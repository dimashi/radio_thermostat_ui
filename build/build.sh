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

# Step 1: Analyze dependencies
echo ""
echo "🔍 Step 1: Analyzing dependencies..."
cd "$ROOT_DIR"
THERMO_UI_APP_CONFIG_NAME="$THERMO_UI_APP_CONFIG_NAME" python tools/copy_app_dependencies.py

if [[ ! -f "$DIST_CONFIG_PATH" ]]; then
    echo "Error: config file was not included in the Docker build context: $DIST_CONFIG_PATH" >&2
    exit 1
fi

# Step 2: Build Docker image
echo ""
echo "🐳 Step 2: Building Docker image..."
docker build \
    --build-arg "THERMO_UI_APP_CONFIG_NAME=$THERMO_UI_APP_CONFIG_NAME" \
    -f build/Dockerfile \
    -t "$IMAGE_NAME:$IMAGE_TAG" \
    .

# Step 3: Display results
echo ""
echo "✅ Build complete!"
echo ""
echo "Image details:"
docker images "$IMAGE_NAME:$IMAGE_TAG" --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}"
echo ""
echo "To run the container:"
echo "  docker run -p 8080:8080 $IMAGE_NAME:$IMAGE_TAG"
echo ""
echo "To run with environment variable for thermostat IP:"
echo "  docker run -p 8080:8080 -e THERMOSTAT_HOST=192.168.1.100 $IMAGE_NAME:$IMAGE_TAG"
