# Hallu Dataset 문서 개요

이 디렉터리는 환각(Hallucination) 데이터셋 구축을 위한 지식과 절차를 단계별로 정리합니다.

## 구조
- `data-prep/`: Zeroth/노이즈 원천 데이터를 다운로드·전처리·카탈로그화하는 절차(`zeroth_export.md`, `noise_catalog_prepare.md`, `add_vad_metadata.md`).
- `pipeline/`: 이어붙이기·노이즈 믹싱 정책과 평가 지표(`audio_concatenation.md`, `noise_mixing_policy.md`, `hallucination_metrics.md`).
- `experiments/`: 노이즈 EDA 및 갭 삽입 실험 노트북 요약(`noise_selection_eda.md`, `noise_gap_joining.md`).
- `reference/`: 데이터 소스/스키마 등 불변 명세.
- `production/`: (예정) 대량 데이터 생성/배포 절차.
- `troubleshooting.md`: 자주 발생하는 이슈와 해결책.

## 핵심 노트북 및 스크립트
- `notebooks/01_noise_selection_eda.ipynb`: 노이즈 필터링·RMS/VAD 조정 EDA.
- `notebooks/02_audio_join_eda.ipynb`: 노이즈 삽입 gap 실험 및 전사 비교.
- `notebooks/03_noise_gap_sweep.ipynb`: 노이즈를 중간 gap에 넣어 SNR/태그를 랜덤 스위핑하고 CSV(환각 지표)를 수집.
- `notebooks/04_noise_tail_sweep.ipynb`: 발화 끝에 노이즈를 붙여 삽입형 환각을 대량 스위핑하고 CSV로 기록.
- `notebooks/noise_utils.py`: 노이즈 필터링, 클립 추출, 레벨 보정 헬퍼 함수.
- `scripts/datasets/export_zeroth.py`: Zeroth HF 데이터를 `data/processed/zeroth/...`에 정리.
- `scripts/noise/add_vad_metadata.py`: 노이즈 카탈로그에 Silero VAD 기반 `speech_ratio_vad` 필드 추가.

전체 진행 현황은 `docs/STATUS.md`에서 확인하고, 문서 변경 시 이 README 링크도 함께 갱신해 주세요.
