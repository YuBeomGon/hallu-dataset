# Troubleshooting

## 노이즈 삽입 후에도 Hallucination이 거의 발생하지 않을 때
- 노이즈의 RMS가 발화보다 지나치게 낮으면 모델이 갭을 무시하고 정상 발화로 인식합니다. `02_audio_join_eda.ipynb`에서 `target_db_range`를 -25 ~ -15 dBFS 정도로 올려 SNR을 낮춰 보세요.
- 삽입 구간 전후에 크로스페이드가 적용되면 실제 노이즈 길이가 짧아져 gap 분석이 어렵습니다. `gap_start_sec`, `gap_end_sec` 계산 시 `CROSSFADE_MS`를 반영해 갭 범위를 넓혀 주세요.
- 노이즈의 `speech_ratio_vad`가 낮을수록 사람이 말하는 소리가 거의 없는 샘플입니다. DEMAND/MUSAN의 경우 `noise_catalog_with_vad.jsonl`에서 `max_speech_ratio` 필터를 0.02 정도로 설정하면 말소리가 적은 노이즈만 사용할 수 있습니다.
