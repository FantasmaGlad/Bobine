#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
DIST_DIR="${BOBINE_DIST_DIR:-${REPO_DIR}/backend/dist/Bobine}"

if [ ! -f "${DIST_DIR}/BobineBackend" ] || [ ! -f "${DIST_DIR}/BobineTray" ]; then
    if [ "${BOBINE_BUILD_DIST:-0}" != "1" ]; then
        echo "Erreur: arbre PyInstaller introuvable dans ${DIST_DIR}." >&2
        echo "  - fournir BOBINE_DIST_DIR (arbre dist/Bobine deja construit par PyInstaller),"  >&2
        echo "  - ou lancer avec BOBINE_BUILD_DIST=1 pour le construire ici (frontend + PyInstaller)." >&2
        exit 1
    fi
    PYTHON_BIN="${REPO_DIR}/backend/.venv/bin/python"
    if [ -x "${PYTHON_BIN}" ]; then
        PYINSTALLER_CMD=("${PYTHON_BIN}" -m PyInstaller)
    elif command -v pyinstaller >/dev/null 2>&1; then
        PYINSTALLER_CMD=("$(command -v pyinstaller)")
    else
        echo "Erreur: pyinstaller est introuvable." >&2
        exit 1
    fi
    if [ ! -f "${REPO_DIR}/frontend/out/fr/index.html" ] || [ ! -f "${REPO_DIR}/frontend/out/en/index.html" ]; then
        (cd "${REPO_DIR}/frontend" && npm run build) >&2
    fi
    (cd "${REPO_DIR}/backend" && "${PYINSTALLER_CMD[@]}" --noconfirm "${REPO_DIR}/packaging/linux/bobine.spec") >&2
    DIST_DIR="${REPO_DIR}/backend/dist/Bobine"
    MEDIA_BINARY="${BOBINE_MEDIA_BINARY:-${REPO_DIR}/native/target/release/bobine-media}"
    if [ -x "${MEDIA_BINARY}" ]; then
        cp "${MEDIA_BINARY}" "${DIST_DIR}/bobine-media"
        chmod 0755 "${DIST_DIR}/bobine-media"
    fi
    DEVICES_BINARY="${BOBINE_DEVICES_BINARY:-${REPO_DIR}/native/target/release-size/bobine-devices}"
    if [ -x "${DEVICES_BINARY}" ]; then
        cp "${DEVICES_BINARY}" "${DIST_DIR}/bobine-devices"
        chmod 0755 "${DIST_DIR}/bobine-devices"
    fi
fi
echo "${DIST_DIR}"
