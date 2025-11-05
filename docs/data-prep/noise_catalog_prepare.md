# 노이즈 카탈로그 구축 가이드

`scripts/noise/` 폴더에는 노이즈 데이터를 수집·전처리·카탈로그화하기 위한 유틸 스크립트가 포함되어 있습니다. 아래 절차는 AI Hub 등 외부 소스에서 받은 WAV를 프로젝트 규약(`data/raw/noises/`)에 맞게 정리하고, JSONL 메타(`noise_catalog_*.jsonl`)를 생성하는 방법을 설명합니다.

## 0. 준비
- Python 3.10+
- 필수 패키지(예시): `soundfile`, `numpy`, `tqdm`
- 시스템 라이브러리: `libsndfile` (Linux `sudo apt install libsndfile1`)
- 노이즈 원본 폴더 구조(권장): `data/raw/noises/<category>/filename.wav`

## 1. 데이터 수집 & 정리
```bash
bash scripts/noise/download_aihub_noises.sh \
  --target data/raw/noises/aihub
```
- 스크립트는 사용자 계정/토큰이 필요할 수 있으므로 주석을 참고해 수정.
- 결과물을 `data/raw/noises/` 하위에 카테고리별로 정리합니다.

## 2. 리샘플 & 노멀라이즈
```bash
python scripts/noise/preprocess_noise_resample.py \
  --input-dir data/raw/noises \
  --output-dir data/processed/noises_16k \
  --sr 16000 \
  --norm true
```
- 모든 파일을 16 kHz mono로 변환하고 RMS 기준으로 정규화합니다.
- 출력은 `data/processed/noises_16k/<category>/...` 구조.
- 옵션은 스크립트 내 argparse 참고(`--channels`, `--target-rms` 등).

## 3. 카탈로그(JSONL) 생성
```bash
python scripts/noise/build_noise_catalog.py \
  --input-dir data/processed/noises_16k \
  --output data/processed/noises_16k/noise_catalog.jsonl \
  --min-duration 0.5 \
  --max-duration 120.0
```
- 각 WAV에 대해 길이, RMS, 샘플레이트, 태그(폴더 경로 기반) 등을 추출.
- 기본 필드 예시:
  ```json
  {
    "path": "data/processed/noises_16k/office/keyboard01.wav",
    "sr": 16000,
    "dur_s": 7.42,
    "rms_dbfs": -28.5,
    "tags": ["office", "keyboard"],
    "rms_peak_db": -6.1
  }
  ```
- 태그 전략: 폴더명/파일명에서 키워드를 추출하거나, 수동으로 `tags`를 덮어쓰는 옵션을 사용.

## 4. QA & 활용
- 생성된 JSONL을 무작위 샘플링해 길이·태그·볼륨이 기대 범위인지 확인.
- `docs/pipeline/noise_mixing_policy.md`의 혼합 정책을 참고해 간극 삽입 모듈에 연결.
- 외부 공유 시 라이선스 조건을 다시 확인합니다.

## 5. Silero VAD 기반 음성 비율 추가 (선택)
```bash
python scripts/noise/add_vad_metadata.py \
  --catalog data/processed/noise_catalog.jsonl \
  --audio-root data/processed/noises_16k \
  --output data/processed/noise_catalog_with_vad.jsonl
```
- `speech_ratio_vad`: Silero VAD로 계산한 음성 프레임 비율(0.0~1.0).  
- 노이즈 선택 시 `max_speech_ratio` 조건으로 말소리가 섞인 샘플을 제외할 수 있습니다.

## 6. 자주 보는 오류
- `soundfile` ImportError → `libsndfile` 설치 필요.
- 비정상/0길이 파일 → `--min-duration`으로 필터링하거나 소스에서 제거.
- 태그 누락 → 입력 폴더 구조 재검토 또는 스크립트 옵션(`--tag-map`) 활용.

필요시 스크립트에 추가 파라미터를 정의하고 이 문서에 업데이트하세요.
