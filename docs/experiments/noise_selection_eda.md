
# Noise Selection EDA

노이즈 카탈로그(`noise_catalog_with_vad.jsonl`)를 기반으로 필터/볼륨을 탐색하는 노트북 `notebooks/01_noise_selection_eda.ipynb` 사용 흐름 요약입니다.

## 목적
- 소스별(`aihub_130`, `demand`, `musan`) 노이즈 후보를 추려 환각 실험에 활용할 샘플을 선별합니다.
- Silero VAD 기반 `speech_ratio_vad`를 활용해 말소리 혼입을 제한합니다.

## 주요 파라미터
- `tags`: 폴더 기반 태그 필터.
- `subset`: `train`/`val` 등 데이터 분할.
- `min/max_active_ratio`: RMS 기반 활성 구간 비율 필터.
- `min/max_speech_ratio`: `speech_ratio_vad`로 사람 음성 비율 제한 (예: `max_speech_ratio=0.02`).
- `clip_min_sec`, `clip_max_sec`: 추출할 노이즈 클립 길이(초).
- `target_db_range`: RMS 보정 목표 범위.(예: `(-50,-35)` dBFS)

## 워크플로우
1. 카탈로그 로드 → 후보 필터링 (`filter_records`).
2. `pick_segment_window`로 활성 구간 중심 클립 추출.
3. `rms_dbfs` + `apply_gain_db`로 RMS 레벨 맞추기.
4. `Audio(..., normalize=False)`로 청취, `librosa.display.waveshow`로 파형 확인.
5. 조건을 조정하며 환각을 유발할 가능성이 큰 노이즈 (길이, SNR, 태그)를 기록합니다.

## 메모
- `speech_ratio_vad`가 높은 샘플은 DEMAND/MUSAN에서 사람 음성이 섞여 있을 수 있습니다.
- 실험 기록은 노트북 셀 로그 또는 별도 스프레드시트에 정리해 환각 유발 조건을 추린 뒤, 생산 단계에서 사용합니다.
