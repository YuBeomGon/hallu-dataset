# Noise Catalog & Mixing Guide

## 1) 카테고리 체계
- **steady / tonal** (HVAC, 팬, 50/60 Hz 험, LED 드라이버)
- **impulsive / transient** (키보드, 마우스, 문/노크, 컵/스푼, 책/종이)
- **paralinguistic / human non-speech** (기침, 숨, 옷 마찰)
- **alerts / UI** (앱 알림음, 전화 진동/벨)
- **room acoustics** (잔향/에코/누설)
- **network / codec artifacts** (PLC, OPUS artifacts, AGC, clipping)

각 파일은 하나 이상의 태그를 가질 수 있습니다.

## 2) 카탈로그 레코드 예시 (JSONL)
```json
{"path":"data/raw/noises/room/hvac01.wav","sr":16000,"dur_s":12.3,"rms_dbfs":-27.1,"tags":["steady","hvac","room"]}
```

## 3) 혼합 정책(권장)
- **SNR(dB)**: 5–20 (간헐적 알림류는 **로컬 SNR**이 더 높은 첨두 가능)
- **이벤트율**: 분당 2–8회, 이벤트 길이 50–300 ms (무작위)
- **배치**: 경계(간극) 중심으로 확률 가중 (경계 환각을 유도/학습 통제)
- **크로스페이드**: 10–50 ms, 제로-크로싱 컷
- **정규화**: 최종 피크 -1 dBFS 부근

## 4) 메타와 재현성
- 매니페스트 `meta.gap`에 **종류(type), 길이(ms), SNR(dB)**, 소스 파일 경로/오프셋을 기록.
- `seed`로 난수 재현성 보장.
