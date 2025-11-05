
# Noise Gap Joining EDA

동일 화자 발화 2개 사이에 노이즈를 삽입하고 환각 지표를 측정하는 노트북 `notebooks/02_audio_join_eda.ipynb` 요약입니다.

## 목적
- 노이즈 종류/SNR/길이 조합이 발화 환각(Hallucination)에 어떤 영향을 주는지 탐색합니다.
- gap 구간 삽입 단어 수 등 지표를 통해 환각이 발생하는 조건을 찾습니다.

## 합성 과정
1. Zeroth manifest에서 동일 화자 발화 2개 선택 (`select_same_speaker`).
2. `filter_records`로 노이즈 후보를 선택 (`max_speech_ratio` 등 적용).
3. 노이즈 클립 추출 (`clip_min_sec`, `clip_max_sec`) 후 목표 RMS 범위로 보정.
4. `crossfade_concat`으로 `[speech A] + noise + [speech B]`를 결합.
5. 결합 오디오를 저장하고 faster-whisper로 전사(`word_timestamps=True`).

## 지표 계산
- `<SIL>`을 제거한 전체 WER/IR/DR (`compute_measures`).
- 노이즈 구간(gap)에 포함된 단어 수(`gap_insertions`): crossfade 구간까지 포함해 `gap_start_sec`, `gap_end_sec`를 계산.

## 튜닝 팁
- 환각이 잘 발생하지 않을 경우 `target_db_range`를 말소리 수준(-25~-15 dBFS)으로 올려 SNR을 낮춥니다.
- `speech_ratio_vad`가 매우 낮은 노이즈는 발화 구분이 쉬워 환각이 줄어듭니다. 다양한 비율을 시도해 조건을 파악합니다.
- 반복 실험(여러 seed/SNR)을 자동화할 함수를 만들어 결과를 JSON/CSV로 저장하고, 조건별 환각률을 요약합니다.

## 다음 단계
- EDA에서 찾은 조건을 기반으로 대량 데이터 생성 파이프라인을 구현 (`src/hallu/...` 예정).
- 생성된 샘플과 지표를 JSONL에 기록하고, 품질 필터링 기준을 정합니다.
- 반복 실험 자동화 노트북:
  - `notebooks/03_noise_gap_sweep.ipynb` — 노이즈를 중간 gap에 넣어 SNR 등을 랜덤 스위핑하며 `data/tmp/noise_gap_sweep/results.csv`에 지표를 수집.
  - `notebooks/04_noise_tail_sweep.ipynb` — 발화 끝에 노이즈를 붙여 삽입형 환각을 스위핑하고 `data/tmp/noise_tail_sweep/results.csv`에 기록.
