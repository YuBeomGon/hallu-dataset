# Data Sources (Zeroth & Noise)

## Zeroth Korean (kresnik/zeroth_korean)
- 한국어 단발화 음성 + 전사 텍스트 코퍼스.
- 본 프로젝트에서는 **동일 화자**의 2–3개 발화를 선택하여 이어붙이며, 연결 지점에 `<SIL>`을 삽입한 라벨을 생성합니다.
- **경로 규약**: `data/raw/zeroth/`에 정리합니다. (이전 코드/스크립트 재사용 권장)
- **유의**: 라이선스/사용조건은 데이터셋을 따릅니다. 상용/연구 사용 가능 범위를 확인하세요.
- **내보내기 구조**: `scripts/datasets/export_zeroth_raw_samples.py`는 `assets/zeroth/<split>/<split>_000123.wav` + `data/zeroth/raw_samples_<split>.jsonl`로 저장하며, 각 레코드는 `sample_id`, `audio_path`, `text`, `language`, `split`, `sr_hz`, `channels`, `dataset`, `index` 필드를 포함합니다.
- **확장 스키마**: `scripts/datasets/export_zeroth_v2.py`는 `assets/zeroth_v2/<split>/spk_xxx/chap_xxx/<source_id>.wav` 구조를 사용하고 JSONL 한 레코드에 `sample_id`, `audio_path`, `text`, `speaker_id`, `chapter_id`, `split`, `sr_hz`, `channels`, `duration_sec`, `dataset`, `index`, `source_id`, `leading_silence_sec`, `trailing_silence_sec`, `leading_silence_samples`, `trailing_silence_samples`, `vad_backend` 값을 기록합니다. 모든 JSONL은 UTF-8/`ensure_ascii=False`로 저장해 한글 전사가 원문 그대로 유지됩니다.

## Noise Sources
- **경로 규약**: `data/raw/noises/`  
- **수집 방식**: 
  1) 자체 녹음(회의실/홈오피스),
  2) 공개 데이터(생활 소음/배경음) — 반드시 라이선스 확인
- **실내 소음 카테고리(빈출)**  
  - A. 지속/톤성 기계음: HVAC/팬/프로젝터, 50/60 Hz 험 + 고조파, LED 드라이버(3–12 kHz)
  - B. 간헐/생활 소음: 키보드/마우스, 의자·종이·책, 문 여닫힘/노크, 컵/스푼
  - C. 사람 소리(비음성/준음성): 기침/재채기/목 가다듬기, 숨소리, 옷 마찰
  - D. 장치/알림류: 메신저/메일/캘린더 알림, 전화 진동/벨, UI 효과음
  - E. 음향학적 요인: 잔향(RT60 0.2–0.6 s), 에코/누설(ERL/ERLE)
  - F. 네트워크/코덱 인공물: 패킷 손실/지터/PLC, OPUS 저비트레이트 인공물, AGC 펌핑, 클리핑/리샘플링
- **혼합 가이드(요약)**: SNR 5–20 dB에서 랜덤 샘플링, 이벤트성 소음은 분당 2–8회/50–300 ms, 크로스페이드 10–50 ms.

## 스크립트
- `scripts/noise/download_aihub_noises.sh` : (예시) AI Hub 등에서 다운로드 후 폴더 정리
- `scripts/noise/preprocess_noise_resample.py` : 노이즈 16k mono 변환/노멀라이즈
- `scripts/noise/build_noise_catalog.py` : 노이즈 메타(jsonl) 생성(길이/RMS/태그/SR)

자세한 노이즈 카탈로그 설계/혼합 정책은 `docs/noise_catalog.md` 참고.
