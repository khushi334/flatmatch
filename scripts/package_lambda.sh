#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

python3 "${SCRIPT_DIR}/package_lambda.py"
echo "Lambda deployment package built at ${ROOT_DIR}/backend/dist/flatmatch_backend.zip"
