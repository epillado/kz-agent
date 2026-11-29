#!/usr/bin/env bash
# kz-ocr.sh — Extrae texto de capturas de pantalla usando tesseract (0 VRAM).
#
# Uso:
#   kz-ocr.sh [--raw]                # Procesa la captura más reciente en ~/Pictures/Screenshots
#   kz-ocr.sh [--raw] <ruta_imagen>  # Procesa una imagen específica
#   kz-ocr.sh [--raw] --clip         # Procesa la imagen actual del portapapeles (wl-paste)
#
# Si la salida tiene >= 40 líneas y kz-local-llm (:8081) está arriba (y no se pasa --raw),
# resume localmente para ahorrar tokens; por debajo de 40 líneas pasa el OCR directo.
set -euo pipefail

KZ_HOME="$(cd "$(dirname "$0")/.." && pwd)"
SCREENSHOT_DIR="${KZ_SCREENSHOT_DIR:-${HOME}/Pictures/Screenshots}"
THRESHOLD="${KZ_OCR_SUMMARIZE_LINES:-40}"
RAW=0
MODE="latest"
ARG_PATH=""
TARGET=""
TMP_CLIP=""

cleanup() {
  if [[ -n "${TMP_CLIP}" && -f "${TMP_CLIP}" ]]; then
    rm -f "${TMP_CLIP}"
  fi
}
trap cleanup EXIT

if ! command -v tesseract >/dev/null 2>&1; then
  echo "Error: tesseract no está instalado." >&2
  exit 1
fi

while [[ $# -gt 0 ]]; do
  case "$1" in
    --help|-h)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    --raw)
      RAW=1
      shift
      ;;
    --clip)
      MODE="clip"
      shift
      ;;
    -*)
      echo "Error: opción desconocida: $1" >&2
      exit 1
      ;;
    *)
      MODE="file"
      ARG_PATH="$1"
      shift
      ;;
  esac
done

case "${MODE}" in
  clip)
    if ! command -v wl-paste >/dev/null 2>&1; then
      echo "Error: wl-paste no está instalado." >&2
      exit 1
    fi
    TMP_CLIP="$(mktemp --suffix=.png)"
    if ! wl-paste --type image/png > "${TMP_CLIP}" 2>/dev/null || [[ ! -s "${TMP_CLIP}" ]]; then
      echo "Error: no hay una imagen PNG en el portapapeles." >&2
      exit 1
    fi
    TARGET="${TMP_CLIP}"
    SOURCE_LABEL="portapapeles (wl-paste)"
    ;;
  latest)
    if [[ ! -d "${SCREENSHOT_DIR}" ]]; then
      echo "Error: no existe el directorio ${SCREENSHOT_DIR}" >&2
      exit 1
    fi
    TARGET="$(find "${SCREENSHOT_DIR}" -maxdepth 1 -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.webp' \) -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -n1 | cut -d' ' -f2-)"
    if [[ -z "${TARGET}" ]]; then
      echo "Error: no hay capturas en ${SCREENSHOT_DIR}" >&2
      exit 1
    fi
    SOURCE_LABEL="${TARGET}"
    ;;
  file)
    TARGET="${ARG_PATH}"
    if [[ ! -f "${TARGET}" ]]; then
      echo "Error: no existe el archivo ${TARGET}" >&2
      exit 1
    fi
    SOURCE_LABEL="${TARGET}"
    ;;
esac

LANGS="eng"
if tesseract --list-langs 2>/dev/null | grep -qx 'spa'; then
  LANGS="spa+eng"
fi

OCR_TEXT="$(tesseract "${TARGET}" stdout -l "${LANGS}" --psm 6 2>/dev/null | sed '/^[[:space:]]*$/d')"
LINE_COUNT="$(printf '%s\n' "${OCR_TEXT}" | grep -c . || true)"

echo "=== kz-ocr (${LANGS}, ${LINE_COUNT} líneas) ==="
echo "Fuente: ${SOURCE_LABEL}"
if command -v stat >/dev/null 2>&1 && [[ -z "${TMP_CLIP}" ]]; then
  echo "Fecha:  $(stat -c '%y' "${TARGET}" | cut -d'.' -f1)"
fi

LOCAL_LLM="${KZ_HOME}/scripts/kz-local-llm.sh"
LOCAL_URL="http://${KZ_LOCAL_HOST:-127.0.0.1}:${KZ_LOCAL_PORT:-8081}"
if [[ "${RAW}" == "0" && "${LINE_COUNT}" -ge "${THRESHOLD}" && -x "${LOCAL_LLM}" ]]; then
  if curl -sf -m 0.2 "${LOCAL_URL}/health" 2>/dev/null | grep -q '"ok"'; then
    SUMMARY="$("${LOCAL_LLM}" ask \
      "Resume en español de forma fiel y concisa los puntos clave, errores o valores exactos de este texto extraído por OCR (sin inventar nada):\n\n${OCR_TEXT}" \
      "Eres un extractor técnico conciso. Conserva rutas, códigos de error, números y nombres exactos." 2>/dev/null || true)"
    if [[ -n "${SUMMARY}" ]]; then
      echo "Modo:   resumen local (>= ${THRESHOLD} líneas; usa --raw para texto completo)"
      echo "---"
      printf '%s\n' "${SUMMARY}"
      exit 0
    fi
  fi
fi

echo "---"
printf '%s\n' "${OCR_TEXT}"
