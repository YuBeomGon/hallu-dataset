# Zeroth 내보내기 가이드

Zeroth Korean(Hugging Face `kresnik/zeroth_korean`) 음성을 로컬 WAV + JSONL 메타로 덤프하는 방법을 정리했습니다. 목적은 후속 환각 파이프라인에서 사용할 **raw 샘플**과 **무음 통계** 확보입니다.

## 1. 선행 조건
- Python 3.10+
- 필수 패키지: `datasets`, `soundfile`, `tqdm`, `numpy`
- Hugging Face Hub 토큰이 필요한 경우 `huggingface-cli login`

## 2. 빠른 실행 (기본 버전)
```bash
python scripts/datasets/export_zeroth_raw_samples.py \
  --split train \
  --audio-dir assets/zeroth \
  --output data/zeroth/raw_samples_train.jsonl \
  --limit 10
```
- WAV 저장 경로: `assets/zeroth/<split>/<split>_000000.wav`
- JSONL 필드: `sample_id`, `audio_path`, `text`, `language`, `split`, `sr_hz`, `channels`, `dataset`, `index`

## 3. 확장 실행 (무음 통계 포함)
```bash
python scripts/datasets/export_zeroth_v2.py \
  --dataset kresnik/zeroth_korean \
  --splits train test \
  --audio-dir assets/zeroth_v2 \
  --raw-samples-dir data/zeroth_v2 \
  --vad-backend silero \
  --vad-window 0.03 \
  --limit 10
```
- 디렉터리 구조: `assets/zeroth_v2/<split>/spk_xxx/chap_xxx/<source_id>.wav`
- JSONL 필드: `sample_id`, `audio_path`, `text`, `speaker_id`, `chapter_id`, `split`, `sr_hz`, `channels`, `duration_sec`, `dataset`, `index`, `source_id`, `leading_silence_sec`, `trailing_silence_sec`, `leading_silence_samples`, `trailing_silence_samples`, `vad_backend`

## 4. 후속 파이프라인으로 전달
- `audio_path`는 위 경로 기준 상대 경로이므로, 최종 매니페스트에서는 `audio` 필드로 치환하거나 `meta.source.audio_rel` 등으로 보존합니다.
- 무음 통계는 `meta.vad` 블록에 매핑(예: `leading_sec`, `trailing_sec`, `backend`).
- `speaker_id`, `chapter_id`, `source_id`는 `meta.source`로 이동하여 추적 가능성을 확보합니다.

## 5. 자주 보는 오류
- `datasets` 캐시 부족: `HF_DATASETS_CACHE` 환경 변수를 넓은 디스크로 설정
- `soundfile` import 에러: 시스템에 libsndfile 설치 필요(Linux `sudo apt install libsndfile1` 등)
- Silero VAD 미구현: `src/modules/vad/compute_silence_stats`가 준비되기 전까지는 `--vad-backend energy` 옵션 사용

필요시 추가 예제나 파라미터 튜닝은 `scripts/datasets/export_zeroth_v2.py` 소스 주석을 참고하세요.
