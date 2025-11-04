#!/usr/bin/env bash
set -euo pipefail

RECORD_ID="1227121"  # DEMAND Zenodo record (DOI: 10.5281/zenodo.1227121)
API_URL="https://zenodo.org/api/records/${RECORD_ID}"

OUTDIR="${1:-data/raw/noises/demand}"
shift || true

SCENES=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --scenes=*)
            SCENES="${1#--scenes=}"
            shift
            ;;
        --scenes)
            shift
            SCENES="${1:-}"
            [[ $# -gt 0 ]] && shift
            ;;
        *)
            shift
            ;;
    esac
done

mkdir -p "${OUTDIR}"
echo "[*] Output: ${OUTDIR}"
echo "[*] Scenes filter: ${SCENES:-<ALL 16k>}"

python3 - "$API_URL" "$SCENES" >"${OUTDIR}/manifest_16k.tsv" <<'PY'
import sys, json, urllib.request, urllib.error

def main(api_url: str, scenes_raw: str) -> None:
    scenes = []
    if scenes_raw:
        for item in scenes_raw.split(","):
            stripped = item.strip()
            if stripped:
                scenes.append(stripped.upper())
    try:
        with urllib.request.urlopen(api_url) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"ERROR\t{exc}", file=sys.stderr)
        sys.exit(2)

    files = data.get("files", [])
    rows = []
    for entry in files:
        name = entry.get("key") or entry.get("filename") or ""
        if not name.endswith("_16k.zip"):
            continue
        base = name.split("_", 1)[0].upper()
        if scenes and base not in scenes:
            continue
        links = entry.get("links") or {}
        url = links.get("download") or links.get("self")
        if url and "download" not in url:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}download=1"
        rows.append((url or "", name, str(entry.get("size", 0)), entry.get("checksum", "")))
    rows.sort(key=lambda row: row[1])
    for row in rows:
        print("\t".join(row))

if __name__ == "__main__":
    api_url = sys.argv[1]
    scenes_raw = sys.argv[2] if len(sys.argv) > 2 else ""
    main(api_url, scenes_raw)
PY

if [[ ! -s "${OUTDIR}/manifest_16k.tsv" ]]; then
    echo "[!] No 16k files found for the given filter." >&2
    exit 1
fi

downloader=""
if command -v aria2c >/dev/null 2>&1; then
    downloader="aria2c"
elif command -v wget >/dev/null 2>&1; then
    downloader="wget"
elif command -v curl >/dev/null 2>&1; then
    downloader="curl"
else
    echo "[!] aria2c, wget, or curl is required." >&2
    exit 2
fi

echo "[*] Using downloader: ${downloader}"

cd "${OUTDIR}"

while IFS=$'\t' read -r url fname size checksum; do
    [[ -z "${url}" || -z "${fname}" ]] && continue
    echo "[*] Downloading: ${fname} (~$((size / 1024 / 1024)) MB)"
    if [[ ${downloader} == aria2c ]]; then
        aria2c -c -x 16 -s 16 -k 1M -o "${fname}" "${url}"
    elif [[ ${downloader} == wget ]]; then
        wget -c -O "${fname}" "${url}"
    else
        curl -L -C - -o "${fname}" "${url}"
    fi
    if [[ -n ${checksum} && ${checksum} == md5:* ]]; then
        expected="${checksum#md5:}"
        if command -v md5sum >/dev/null 2>&1; then
            got="$(md5sum "${fname}" | awk '{print $1}')"
        elif command -v md5 >/dev/null 2>&1; then
            got="$(md5 -q "${fname}")"
        else
            echo "[!] md5 utility not found; skipping checksum."
            continue
        fi
        if [[ ${got} != ${expected} ]]; then
            echo "[!] MD5 mismatch for ${fname}: got ${got}, expected ${expected}" >&2
            exit 3
        fi
        echo "[✓] MD5 OK: ${fname}"
    fi
done < manifest_16k.tsv

echo "[✓] Download complete. Extract with:"
echo "    find . -name '*_16k.zip' -exec unzip -n {} -d extracted \;"
