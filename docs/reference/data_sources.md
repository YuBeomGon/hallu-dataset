# Data Sources (Zeroth & Noise)

## Zeroth Korean (kresnik/zeroth_korean)
- 한국어 단발화 음성 + 전사 텍스트 코퍼스.
- 본 프로젝트에서는 **동일 화자**의 2–3개 발화를 선택하여 이어붙이며, 연결 지점에 `<SIL>`을 삽입한 라벨을 생성합니다.
- **경로 규약**: HF에서 직접 내려받은 뒤 `scripts/datasets/export_zeroth.py`로 `data/processed/zeroth/wav/<split>/spk_xxx/chap_xxx/<source_id>.wav` + `data/processed/zeroth/manifests/raw_samples_<split>.jsonl` 구조로 정리합니다.
- **유의**: 라이선스/사용조건은 데이터셋을 따릅니다. 상용/연구 사용 가능 범위를 확인하세요.
- **출력 필드**: `sample_id`, `dataset`, `split`, `speaker_id`, `chapter_id`, `source_id`, `text`, `audio_path`, `sr_hz`, `channels`, `duration_sec`, `original_path`, `index` 등. 최종 매니페스트에서는 `meta.source.*`와 `meta.audio_props.*`로 매핑합니다.

## Noise Sources
- **경로 규약**: 원본은 `data/raw/noises/`, 리샘플 결과는 `data/processed/noises_16k/`  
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
- **카탈로그**: `data/processed/noise_catalog.jsonl` 및 `data/processed/noise_catalog_with_vad.jsonl`  
  - 기본 필드: `path`, `duration_sec`, `overall_rms_dbfs`, `tags`, `subset`, `segments` 등  
  - 추가 필드: `speech_ratio_vad`(Silero VAD 음성 비율), `vad_model`. 노이즈 선별 시 `max_speech_ratio` 조건으로 말소리 혼입을 제한할 수 있습니다.

## 스크립트
- `scripts/noise/download_aihub_noises.sh` : (예시) AI Hub 등에서 다운로드 후 폴더 정리
- `scripts/noise/preprocess_noise_resample.py` : 노이즈 16k mono 변환/노멀라이즈
- `scripts/noise/build_noise_catalog.py` : 노이즈 메타(jsonl) 생성(길이/RMS/태그/active ratio 등)
- `scripts/noise/add_vad_metadata.py` : 카탈로그에 Silero VAD 기반 `speech_ratio_vad` 필드 추가

자세한 노이즈 카탈로그 설계/혼합 정책은 `docs/pipeline/noise_mixing_policy.md` 참고.
