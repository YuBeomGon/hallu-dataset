# Hallu Dataset 문서 개요

이 디렉터리는 환각(Hallucination) 데이터셋 구축을 위한 지식과 절차를 단계별로 정리합니다.

## 구조
- `data-prep/`: Zeroth/노이즈 원천 데이터를 다운로드·전처리·카탈로그화하는 절차(`zeroth_export.md`, `noise_catalog_prepare.md`, `add_vad_metadata.md`, `zeroth_clean_transcribe.md`).
- `pipeline/`: 노이즈 믹싱 정책과 평가 지표(`audio_concatenation.md`, `noise_mixing_policy.md`, `hallucination_metrics.md`, `noise_bed_pipeline.md`).
- `experiments/`: 노이즈 EDA 및 최신 noise-bed 스윕 요약(`noise_selection_eda.md`, `noise_gap_joining.md`, `noise_bed_sweep.md`).
- `reference/`: 데이터 소스/스키마 등 불변 명세.
- `production/`: (예정) 대량 데이터 생성/배포 절차.
- `troubleshooting.md`: 자주 발생하는 이슈와 해결책.

- `notebooks/01_noise_selection_eda.ipynb`: 노이즈 필터링·RMS/VAD 조정 EDA.
- `notebooks/02_audio_join_eda.ipynb`: (Legacy) 노이즈 삽입 gap 실험 및 전사 비교.
- `notebooks/05_noise_single_mix.ipynb`: 단일 발화 + 노이즈 믹스(클린/노이즈 비교, 오디오 청취).
- `notebooks/06_noise_bed_mix.ipynb`: 30초 노이즈 베드 + Zeroth 발화 합성, tail 확보, faster-whisper 비교.
- `notebooks/07_audioLDM_test_*.ipynb`: AudioLDM 기반 회의실 소음 생성 및 RIR/packet-loss 실험.
- `notebooks/08_noise_sum_eda.ipynb`: 스윕 결과에서 고 WER 케이스 필터링 및 오디오 확인.
- `notebooks/noise_utils.py`: 노이즈 필터링, 클립 추출, 레벨 보정 헬퍼 함수.
- `scripts/datasets/export_zeroth.py`: Zeroth HF 데이터를 `data/processed/zeroth/...`에 정리.
- `scripts/datasets/transcribe_zeroth_clean.py`: Zeroth manifest를 faster-whisper로 클린 전사(JSONL) 생성.
- `scripts/noise/add_vad_metadata.py`: 노이즈 카탈로그에 Silero VAD 기반 `speech_ratio_vad` 필드 추가.
- `src/sweep.py`: noise-bed + reverb + packet-loss 스윕 CLI (`python -m src.sweep --config configs/default.yaml`).

전체 진행 현황은 `docs/STATUS.md`에서 확인하고, 문서 변경 시 이 README 링크도 함께 갱신해 주세요.
