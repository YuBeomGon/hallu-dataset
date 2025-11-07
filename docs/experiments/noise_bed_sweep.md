# Noise-bed Sweep 실험 노트

## 목적
- gap 기반 실험 대신 **단일 발화를 노이즈 베드에 오버레이**한 뒤, Whisper가 tail 비음성 구간에서 환각을 일으키는 조건을 찾습니다.
- pyroomacoustics 리버브와 패킷 손실(20 ms 프레임, 5~15% 손실)을 랜덤 적용해 실제 회의실/원격 통화 환경을 근접하게 모사합니다.

## 실행 방법
```bash
python -m src.sweep --config configs/default.yaml --iterations 500
```
- `configs/default.yaml`에서 노이즈 필터, SNR/마진, reverb/packet-loss 파라미터를 관리합니다.
- Zeroth 클린 전사(`scripts/datasets/transcribe_zeroth_clean.py`) 경로를 `clean_reference_path`에 지정해야 합니다.
- 실행 중 `WER ≥ 0.7`인 샘플이 나오면 `tqdm.write`로 콘솔에 즉시 알림이 출력됩니다.
- 결과 CSV: `data/tmp/noise_bed_sweep/results.csv`

## CSV 주요 필드
필드 | 설명
---|---
`speech_text`, `clean_transcript`, `transcript` | 원본 Zeroth 레이블, 클린 레퍼런스, 합성 결과 전사
`snr_target_db`, `snr_actual_db` | 목표/실제 SNR(dB)
`tail_nonspeech_sec` | 발화 이후 남은 비음성 tail 길이(초)
`reverb_*` | 리버브 적용 시 RT60, wet 비율, 방/소스/마이크 좌표
`packet_*` | 패킷 손실 적용 여부, loss rate, 모드, xfade 길이
`wer_clean`, `insertions`, `deletions`, `substitutions` | 클린 레퍼런스 대비 WER/오차 카운트
`output_path` | 저장된 합성 WAV 경로

## 후속 분석 (예: `notebooks/08_noise_sum_eda.ipynb`)
```python
import pandas as pd
from IPython.display import Audio, display
from pathlib import Path

df = pd.read_csv("data/tmp/noise_bed_sweep/results.csv")
sub_df = df[df["wer_clean"] > 0.7].head(50)
for _, row in sub_df.iterrows():
    print(f"WER={row['wer_clean']:.2f} sample={row['sample_id']}")
    print("clean:", row["clean_transcript"])
    print("noisy:", row["transcript"])
    display(Audio(filename=row["output_path"], rate=16_000))
```
- 필요 시 `insertions`나 tail 길이를 기준으로 추가 필터링 가능.
- `notebooks/05/06`에서는 합성 샘플을 수동으로 조정/청취, `07`은 AudioLDM 기반 배경음 합성, `08`은 스윕 결과 요약에 사용됩니다.

## 관찰
- 노이즈 베드에 발화를 배치하고 tail을 5–10초 남겨두면 WER≥0.7 이상의 환각 샘플이 꾸준히 관측됩니다.
- 리버브/패킷 손실이 추가된 샘플에서 삽입 오류와 tail 영역 환각이 더 쉽게 나타납니다.
- gap 방식 대비 환각 빈도가 높아졌으며, 클린 레퍼런스를 기준으로 정확한 WER/삽입률을 계산할 수 있습니다.
