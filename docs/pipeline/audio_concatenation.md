# 자연스러운 오디오 이어붙이기 가이드

## 1) 페어링 정책
- **동일 화자** 우선. 가능하면 동일 세션(마이크/공간 동일).
- 2개(AB) 또는 3개(ABC) 발화를 구성. ABC 비율은 설정(`p_triple`)로 제어.

## 2) 무음 계측 (Silero VAD)
- A의 **끝(EOS) 무음**, B의 **앞(SOS) 무음** 길이를 추정.
- 권장 초기값: `min_speech_duration_ms≈200–300`, `min_silence_duration_ms≈250–400`, `speech_prob_th≈0.5`.
- 짧은 무음은 병합; 매우 짧은 호흡/흡음은 간극 판단에서 제외.

## 3) 간극 결정 로직
- **자연 무음이 충분(≥ min_long_silence_ms)**:
  - 확률적으로 **유지** / **소음 치환** / **그냥 붙이기(concat)** 중 택1.
- **부족**:
  - `U[gap_min, gap_max]`로 **인공 간극 삽입**(silence | noise).
- **소음 삽입**:
  - SNR은 `[snr_min, snr_max]`에서 샘플링(예: 5–20 dB).
  - 소음 샘플은 무작위 절편을 사용(루프 티 안 나게).

## 4) 경계 품질(아티팩트 최소화)
- **제로-크로싱에서 컷** 후 **크로스페이드 10–50 ms**.
- **피크 정규화**: 최종 믹스 `-1 dBFS` 부근.
- 필요 시 **라우드니스/톤 보정**(이질감이 클 때만).

## 5) 라벨링 규칙
- 연결 지점마다 **`<SIL>` 1회** 삽입(연속 `<SIL>` 금지).
- `<SIL>` 길이 정보는 텍스트에 반복하지 않고 **`meta.gap.ms`**에만 보존.
- 텍스트 정규화: 공백 압축, 불필요 구두점 제거.

## 6) 품질 필터
- 클리핑 비율(`clipping_pct`) 상한(예: 0.1%) 초과 시 제외.
- 너무 짧은 샘플/문자 수 제한.
- 스피커 균형(샘플 당 상한)으로 편향 방지.

## 7) 의사코드
```python
# 1) select A, B[, C] by same speaker
# 2) measure EOS(A), SOS(B[,C]) silences with Silero
# 3) decide gap per pair:
#    - natural enough? -> keep / replace_with_noise / concat
#    - else -> inserted gap (silence|noise, ms in [min,max], snr in [min,max])
# 4) zero-cross cut + crossfade + peak-normalize
# 5) label text: "...A... <SIL> ...B... [<SIL> ...C...]"
# 6) write wav + JSONL (audio, label, meta)
```
