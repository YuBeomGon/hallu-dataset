# 진행 현황

- **Step 1 – Skeleton**: 디렉터리/모듈 스캐폴드 완료 (`src/hallu`, `data/`, `docs/` 초기화)
- **Step 2 – 원천 데이터 수집**: `scripts/datasets/export_zeroth.py`로 Zeroth HF 데이터를 `data/processed/zeroth/...`에 정리
- **Step 3 – 문서 정리**: 문서 디렉터리 구조 재편(`data-prep/pipeline/experiments/reference`), 스키마/소스 명세 작성
- **Step 4 – 노이즈 분석 & 합성 EDA**: 
  - 노이즈 카탈로그(`noise_catalog_with_vad.jsonl`)에 Silero VAD 기반 `speech_ratio_vad` 필드 추가 (`scripts/noise/add_vad_metadata.py`)
  - `notebooks/01_noise_selection_eda.ipynb`, `notebooks/02_audio_join_eda.ipynb`를 통해 노이즈 필터링·RMS 보정·gap 삽입/전사 비교 워크플로우 확립
- **Next**: 파이프라인 구현(`src/hallu/*`), 반복 실험 자동화(여러 seed/SNR), hallucination 지표 요약

Step별 상세 변경은 Git History 또는 각 문서 머리말을 참고하세요.
