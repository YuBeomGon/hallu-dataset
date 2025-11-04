#!/usr/bin/env bash
set -euo pipefail

OUTDIR="${1:-data/raw/noises}"
FNAME="musan.tar.gz"
URLS=(
  "https://openslr.trmal.net/resources/17/${FNAME}"
  "https://openslr.elda.org/resources/17/${FNAME}"
  "https://openslr.magicdatatech.com/resources/17/${FNAME}"
)

mkdir -p "${OUTDIR}"
cd "${OUTDIR}"

echo "[*] Target: ${PWD}/${FNAME}"

download() {
  local url="$1"
  if command -v aria2c >/dev/null 2>&1; then
    echo "[*] aria2c download: ${url}"
    aria2c -x 16 -s 16 -k 1M --file-allocation=none -c -o "${FNAME}" "${url}"
  else
    echo "[*] wget download: ${url}"
    wget -c --tries=3 --timeout=30 "${url}"
  fi
}

success=false
for u in "${URLS[@]}"; do
  if [ -f "${FNAME}" ]; then
    echo "[*] Attempting resume for existing ${FNAME}"
  fi
  if download "${u}"; then
    echo "[+] Download succeeded: ${u}"
    success=true
    break
  else
    echo "[!] Failed: ${u}"
  fi
 done

if [ "${success}" != true ]; then
  echo "[!] All download attempts failed" >&2
  exit 1
fi

echo "[*] Extracting..."
tar -xzf "${FNAME}"

echo "[*] Recording hashes and size..."
sha256sum "${FNAME}" > "${FNAME}.sha256"
du -h "${FNAME}" > "${FNAME}.size.txt"

echo "[*] Done. Top-level contents:"
ls -1
