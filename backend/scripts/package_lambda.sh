#!/usr/bin/env bash
# Build a deployable Lambda zip for the FastAPI/Mangum API handler.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${ROOT}/dist"
BUILD_DIR="${OUT_DIR}/lambda-api-build"
ZIP_PATH="${OUT_DIR}/lambda-api.zip"
PYTHON_BIN="${PYTHON_BIN:-python3}"

rm -rf "${BUILD_DIR}" "${ZIP_PATH}"
mkdir -p "${BUILD_DIR}" "${OUT_DIR}"

"${PYTHON_BIN}" -m pip install \
  --upgrade \
  --target "${BUILD_DIR}" \
  "${ROOT}"

# Ensure app package is present (editable installs don't copy source into target).
cp -R "${ROOT}/app" "${BUILD_DIR}/app"

(
  cd "${BUILD_DIR}"
  zip -r9 "${ZIP_PATH}" . \
    -x '*/__pycache__/*' \
    -x '*.pyc' \
    -x '*/tests/*'
)

echo "Wrote ${ZIP_PATH}"
ls -lh "${ZIP_PATH}"
