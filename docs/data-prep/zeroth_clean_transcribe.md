# Zeroth 클린 전사 가이드

Zeroth 라벨은 순수 한글 텍스트 기반이므로, Whisper 계열 모델과 직접 비교할 때 토큰화/표현 차이로 WER 편차가 발생합니다. 이를 보정하기 위해 동일 모델(faster-whisper large-v3)을 사용해 Zeroth 음성을 다시 전사하고, 추후 합성 샘플 WER 비교 시 기준(reference)으로 사용합니다.

## 1. 스크립트
`scripts/datasets/transcribe_zeroth_clean.py`

### 실행 예시
```bash
# train 전체
python scripts/datasets/transcribe_zeroth_clean.py \
  --manifest data/processed/zeroth/manifests/raw_samples_train.jsonl \
  --device cuda

# test 일부(200개)만 전사 + 출력 지정
python scripts/datasets/transcribe_zeroth_clean.py \
  --manifest data/processed/zeroth/manifests/raw_samples_test.jsonl \
  --limit 200 \
  --device cuda \
  --output data/processed/zeroth/manifests/clean_transcript_test_sample.jsonl
```

옵션 | 설명
---|---
`--manifest` | `export_zeroth.py`가 생성한 raw 샘플 JSONL
`--output` | (선택) 저장할 JSONL 경로. 미지정 시 `clean_transcript_{split}.jsonl`
`--model` | 기본 `deepdml/faster-whisper-large-v3-turbo-ct2`
`--device` / `--compute-type` | `cuda`/`cpu`, `int8`/`float32` 등
`--limit` | 앞에서부터 N개만 처리
`--skip-existing` | 출력 파일이 이미 있으면 스킵

### 출력 JSONL 예시
```json
{
  "sample_id": "114_003_2725",
  "audio_path": "train/spk_114/chap_003/114_003_2725.wav",
  "text_reference": "이게 원본 Zeroth 레이블",
  "transcript": "faster-whisper 결과",
  "avg_logprob": -0.15,
  "compression_ratio": 1.07,
  "no_speech_prob": 0.02,
  "wer_reference": 0.12
}
```
- `text_reference`는 Zeroth 원본 라벨, `transcript`는 faster-whisper 산출물입니다.
- `wer_reference`는 두 텍스트 간 WER이며, 합성 실험에서는 `transcript`를 **클린 레퍼런스**로 사용합니다.

## 2. 활용
- `src/sweep.py` 실행 시 `clean_reference_path`에 이 JSONL을 전달해 합성 결과 WER을 평가합니다.
- `notebooks/08_noise_sum_eda.ipynb` 등에서 `clean_transcript`를 불러와 고 WER 샘플을 필터링/청취합니다.

## 3. 참고 사항
- 모델 휴리스틱은 기본값(beam=5, `vad_filter=True`, `log_prob_threshold=-1.0`)을 사용해 최대한 “실제 Whisper 출력”에 가깝게 맞춥니다.
- 대규모 전사 시 GPU 메모리를 고려해 `--limit`로 나눠 실행하거나, `--device cpu --compute-type float32`로 돌릴 수 있습니다.
