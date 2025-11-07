# Troubleshooting

## 노이즈 삽입 후에도 Hallucination이 거의 발생하지 않을 때
- 노이즈의 RMS가 발화보다 지나치게 낮으면 모델이 갭을 무시하고 정상 발화로 인식합니다. `02_audio_join_eda.ipynb`에서 `target_db_range`를 -25 ~ -15 dBFS 정도로 올려 SNR을 낮춰 보세요.
- 삽입 구간 전후에 크로스페이드가 적용되면 실제 노이즈 길이가 짧아져 gap 분석이 어렵습니다. `gap_start_sec`, `gap_end_sec` 계산 시 `CROSSFADE_MS`를 반영해 갭 범위를 넓혀 주세요.
- 노이즈의 `speech_ratio_vad`가 낮을수록 사람이 말하는 소리가 거의 없는 샘플입니다. DEMAND/MUSAN의 경우 `noise_catalog_with_vad.jsonl`에서 `max_speech_ratio` 필터를 0.02 정도로 설정하면 말소리가 적은 노이즈만 사용할 수 있습니다.
- **Whisper-AT 관찰**: Whisper 계열 모델은 전통적인 noise-invariant ASR이 아니라 *noise-variant*로 동작합니다. 인코더가 노이즈 이벤트(예: 음악, 배경 소리)를 적극적으로 태깅하고, 디코더가 “이 환경에서의 음성”을 조건부로 전사합니다. gap에 단순히 노이즈를 삽입하면 모델이 이를 “배경”으로 인식하고 본래 발화만 안전하게 복원할 확률이 큽니다.
- **실험 실패 원인 요약**: Zeroth 음성 + (AIHub/DEMAND/MUSAN에서 추출한) 노이즈를 [speech + noise + speech] 형태로 합성해도 `gap_insertions`가 0인 이유는, 노이즈가 AM/FM 변조나 언어적 패턴을 갖지 않아 Whisper 인코더가 비음성으로 분류했기 때문입니다. SNR을 -50~-20 dBFS 범위로 낮추더라도 단순 배경 소음이라면 환각이 거의 발생하지 않습니다.
- **조건 붕괴 유도 방향**:
  - 노이즈를 “음성처럼” 들리게 만들기: RIR 컨볼브(거리·잔향), 저비트레이트 코덱(G.711/Opus) 왕복, 패킷 손실, 비주기적 변조(AM/FM) 등을 적용해 gap에 들어가는 신호가 말소리와 유사해지도록 만듭니다.
  - 휴리스틱 완화: 이미 `log_prob_threshold=None`, `no_speech_threshold=None` 등으로 완화했지만, 필요하면 더 작은 모델·구버전 Whisper와 비교하거나 온도를 높여 다양성을 확보합니다.
  - 도메인 미스매치 확대: UrbanSound/FSD50K/자연환경 등 사람 발성과 유사한 패턴을 가진 비음성 자료를 활용해 “배경”으로 분류되지 않는 자극을 만듭니다.
- **후속 조치**: 새 리포지터리 `room-channel-aug`에서 RIR → 노이즈 믹스 → 레벨 보정 → 저비트레이트 코덱/패킷 손실 순 파이프라인을 구성해 위 조건을 체계적으로 실험하고, gap/tail 삽입 실험을 다시 수행합니다. 필요하면 삽입 구간의 `avg_logprob`, `compression_ratio` 등을 함께 기록해 환각 징후를 진단합니다.
- **현재 전략 요약**: `speech + noise + speech` 형태의 gap 실험은 Whisper의 노이즈 강건성 때문에 환각이 거의 발생하지 않았습니다. 대신 하나의 발화를 충분한 여유가 있는 노이즈 베드(앞 2~5초, 뒤 5~10초 남김)에 오버레이하고, Zeroth를 동일 모델로 전사한 클린 레퍼런스와 비교하면 WER≥0.7 수준의 환각이 관측됩니다. 이후 pyroomacoustics 기반 리버브와 패킷 손실(20 ms 프레임, 5~15% 손실)을 추가하면 실제 회의실/원격 회의 환경에서 나타나는 오인식 패턴을 더 잘 재현할 수 있습니다.
