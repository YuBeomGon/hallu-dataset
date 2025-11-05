
# Add VAD Metadata (Silero)

노이즈 카탈로그(`noise_catalog.jsonl`)에 Silero VAD 기반 `speech_ratio_vad` 필드를 추가해, 말소리 혼입 여부를 자동으로 판단할 수 있습니다.

## 실행 명령
```bash
python scripts/noise/add_vad_metadata.py   --catalog data/processed/noise_catalog.jsonl   --audio-root data/processed/noises_16k   --output data/processed/noise_catalog_with_vad.jsonl   --device cpu
```
- `--target-sr`: VAD 분석용 로딩 샘플레이트(기본 16 kHz).
- `--device`: `cpu` 혹은 `cuda` (GPU가 있다면 `cuda`).
- 결과에는 `speech_ratio_vad`(0.0~1.0), `vad_model` 등이 추가됩니다.

## 활용 팁
- DEMAND/MUSAN처럼 사람 말소리가 섞여 있을 수 있는 노이즈는 `speech_ratio_vad <= 0.02` 같은 조건으로 필터링합니다.
- `result['speech_ratio_vad']` 값이 None인 경우는 파일을 찾지 못했을 때이므로, 경로를 점검하세요.
- 이 단계는 노이즈 전처리(`noise_catalog_prepare.md`) 이후에 수행합니다.
