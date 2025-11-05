# Noise Catalog & Mixing Guide

> 생성 절차와 스크립트 사용법은 `docs/data-prep/noise_catalog_prepare.md`를 참고하세요.  
> 이 문서는 “어떤 노이즈를 어떻게 사용할 것인가”에 대한 설계 기준을 정리합니다.

## 1) 카테고리 체계
- **steady / tonal** (HVAC, 팬, 50/60 Hz 험, LED 드라이버)
- **impulsive / transient** (키보드, 마우스, 문/노크, 컵/스푼, 책/종이)
- **paralinguistic / human non-speech** (기침, 숨, 옷 마찰)
- **alerts / UI** (앱 알림음, 전화 진동/벨)
- **room acoustics** (잔향/에코/누설)
- **network / codec artifacts** (PLC, OPUS artifacts, AGC, clipping)

카탈로그의 `tags` 필드를 통해 위 분류를 조합할 수 있습니다.

## 2) 카탈로그 필드 예시
```json
{
  "path": "musan/noise/freeway/freeway_001.wav",
  "sr": 16000,
  "duration_sec": 12.3,
  "overall_rms_dbfs": -27.1,
  "tags": ["noise", "freeway"],
  "speech_ratio_vad": 0.012,
  "subset": "train",
  "segments_count": 8
}
```
- `speech_ratio_vad`는 Silero VAD 기반 음성 비율입니다. 말소리 혼입을 피하려면 `max_speech_ratio` 조건으로 0.02 이하만 선택합니다.
- `segments`는 RMS 기반 활성 구간(200 ms 이상) 리스트입니다. 노이즈 클립을 자를 때 우선 활용합니다.

## 3) 혼합 정책(권장)
- **SNR(dB)**: 5–20 (간헐적 알림류는 **로컬 SNR**이 더 높은 첨두 가능)
- **이벤트율**: 분당 2–8회, 이벤트 길이 50–300 ms (무작위)
- **배치**: 경계(간극) 중심으로 확률 가중 (경계 환각을 유도/학습 통제)
- **크로스페이드**: 10–50 ms, 제로-크로싱 컷
- **정규화**: 최종 피크 -1 dBFS 부근

## 4) 메타와 재현성
- `meta.gap`에 **종류(type), 길이(ms), SNR(dB)**, 소스 파일 경로/오프셋을 기록합니다.
- `meta.noise`에 노이즈 원천(`source`), 태그(`tags`), `speech_ratio_vad`, 적용한 타깃 RMS 등 세부 정보를 보존합니다.
- `seed`로 난수 재현성을 보장합니다.
