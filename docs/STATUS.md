# 진행 현황

- **Step 1 – Skeleton**: 디렉터리/모듈 스캐폴드 완료 (`src/hallu`, `data/`, `docs/` 초기화)
- **Step 2 – 원천 데이터 수집**: `scripts/datasets/export_zeroth.py`로 Zeroth HF 데이터를 `data/processed/zeroth/...`에 정리
- **Step 3 – 문서 정리**: 문서 디렉터리 구조 재편(`data-prep/pipeline/experiments/reference`), 스키마/소스 명세 작성
- **Step 4 – 노이즈 분석 & 합성 EDA (legacy)**: 
  - 노이즈 카탈로그(`noise_catalog_with_vad.jsonl`)에 Silero VAD 기반 `speech_ratio_vad` 필드 추가 (`scripts/noise/add_vad_metadata.py`)
  - `notebooks/01_noise_selection_eda.ipynb`, `notebooks/02_audio_join_eda.ipynb`로 gap 기반 삽입 실험을 정리 (현재는 noise-bed 방식으로 대체)
- **Step 5 – Noise-bed 파이프라인 전환**:
  - Zeroth 클린 전사 생성(`scripts/datasets/transcribe_zeroth_clean.py`) → `clean_transcript_{split}.jsonl`
  - `src/configs.py`, `src/noise_mix.py`, `src/postprocess.py`, `src/transcribe.py`, `src/sweep.py`로 30초 노이즈 베드 + reverb/packet-loss 후처리 + faster-whisper 비교 파이프라인 구현
  - `notebooks/05/06/07/08`에서 합성 샘플 청취, AudioLDM 실험, sweep 결과 분석
- **Next**: noise-bed 스윕 확장(추가 노이즈 소스/조건), CSV 기반 환각 패턴 분석 및 문서화

Step별 상세 변경은 Git History 또는 각 문서 머리말을 참고하세요.
