# Zeroth 내보내기 가이드

Zeroth Korean(Hugging Face `kresnik/zeroth_korean`) 음성을 로컬 WAV + JSONL 메타로 덤프하는 방법을 정리했습니다. 목적은 후속 환각 파이프라인에서 사용할 **raw 샘플**과 **무음 통계** 확보입니다.

## 1. 선행 조건
- Python 3.10+
- 필수 패키지: `datasets`, `soundfile`, `tqdm`, `numpy`
- Hugging Face Hub 토큰이 필요한 경우 `huggingface-cli login`

## 2. 빠른 실행
```bash
python scripts/datasets/export_zeroth.py \
  --dataset kresnik/zeroth_korean \
  --splits train test \
  --audio-dir data/processed/zeroth/wav \
  --manifest-dir data/processed/zeroth/manifests \
  --limit 10
```
- 디렉터리 구조: `data/processed/zeroth/wav/<split>/spk_xxx/chap_xxx/<source_id>.wav`
- JSONL 필드: `sample_id`, `dataset`, `split`, `speaker_id`, `chapter_id`, `source_id`, `text`, `audio_path`, `sr_hz`, `channels`, `duration_sec`, `original_path`
- `--limit`를 제거하면 전체 split을 한 번에 변환합니다.

## 3. 후속 파이프라인으로 전달
- `audio_path`는 출력 루트(`--audio-dir`) 기준 상대 경로입니다. 최종 매니페스트에서는 `audio` 필드에 반영하거나 `meta.source.audio_rel`로 보존합니다.
- `speaker_id`, `chapter_id`, `source_id`는 `meta.source` 블록에 배치하면 추적이 쉽습니다.
- 무음 통계가 필요하면 후속 단계에서 `src/modules/vad` 모듈로 다시 측정해야 합니다(본 스크립트는 순수 변환만 수행).

## 4. 자주 보는 오류
- `datasets` 캐시 부족: `HF_DATASETS_CACHE` 환경 변수를 넓은 디스크로 설정
- `soundfile` import 에러: 시스템에 libsndfile 설치 필요(Linux `sudo apt install libsndfile1` 등)
- NumPy 2.0과 `numexpr`/`bottleneck` 충돌이 발생할 수 있습니다. `pip install \"numpy<2\"` 등으로 호환 버전을 사용하거나, 상세 대응은 `docs/troubleshooting.md` 참고.

- 캐시 경로 변경 예시  
  ```bash
  HF_DATASETS_CACHE=/data/cache/hf \
  python scripts/datasets/export_zeroth.py --splits train --limit 5
  ```

필요 시 `scripts/datasets/export_zeroth.py` 내부 주석을 참고해 추가 파라미터를 확장하세요.
