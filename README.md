# Hallu Dataset Synthesizer (SIL-SFT & DPO-ready)

Whisper 계열 ASR에서 **침묵/노이즈 구간의 환각(hallucination)**을 줄이기 위한 **데이터셋 합성 도구**입니다.  
Zeroth 기반으로 **동일 화자** 2–3개 발화를 **자연스럽게 이어붙여** 합성 오디오를 만들고, 연결 지점에 **`<SIL>`** 라벨을 삽입합니다.  
출력은 **SFT**(특히 `<SIL>` 학습)과 **DPO**(선호 학습; 현재는 chosen만) 모두에 **즉시 사용 가능한 JSONL 매니페스트**입니다.

> 이 레포는 **데이터 생성**에 집중합니다. 학습(마스크/어텐션/전처리/모델 로더)은 **별도 레포 또는 후속 단계**에서 처리합니다.

---

## 목차
- [배경/아이디어](#배경아이디어)
- [폴더 구조](#폴더-구조)
- [원천 데이터](#원천-데이터)
- [노이즈 소스 & 카탈로그](#노이즈-소스--카탈로그)
- [빠른 시작](#빠른-시작)
- [설정 파일](#설정-파일)
- [파이프라인 개요](#파이프라인-개요)
- [라벨링 규칙](#라벨링-규칙)
- [매니페스트 스키마](#매니페스트-스키마)
- [문서 모음](#문서-모음)
- [로드맵](#로드맵)

---

## 배경/아이디어
- **SIL-SFT**: `<SIL>` 추가 토큰. 학습 시 **트리플(supervised triple)**( `<SIL>` 및 좌/우 인접 토큰 )만 CE를 주고, 필요 시 **소량 랜덤 토큰**에도 감독을 부여해 “SIL만 배우는” 퇴행 방지.
- **DPO(선호 학습)**: 같은 오디오에 대해 환각 **없는 출력(chosen)** vs 환각 **있는 출력(rejected)** 쌍으로 학습.  
  - 1단계: **chosen만** 생성·사용(라벨로 사용).  
  - 2단계: 공격적 디코딩으로 환각을 유발한 `rejected`를 자동 생성/부착(메타에 단서를 저장해 두기).
- **합성 원칙**: Silero VAD로 **끝/앞 무음**을 측정해 **자연/인공 간극**을 만들고, **제로-크로싱 컷 + 10–50ms 크로스페이드**, 피크-정규화로 **편집 아티팩트**를 최소화.

---

## 폴더 구조
```
hallu-dataset/
├─ configs/
│  └─ default.yaml
├─ data/
│  ├─ raw/
│  │  ├─ zeroth/                 # 원본 Zeroth (kresnik/zeroth_korean) 다운로드 경로
│  │  └─ noises/                 # 외부 노이즈 wav
│  └─ processed/
│     ├─ wav/                    # 합성 wav (AB, ABC)
│     ├─ manifests/              # train.jsonl, valid.jsonl
│     └─ logs/                   # stats.json (분포/요약)
├─ docs/
│  ├─ audio_concatenation.md     # 자연스런 이어붙이기 팁
│  ├─ hallucination_metrics.md   # HER/FPM-NS 등 환각 특화 지표
│  ├─ dataset_schema.md          # JSONL 스키마 상세
│  ├─ data_sources.md            # 원천 데이터(zeroth), 노이즈 소스/라이선스
│  └─ noise_catalog.md           # 실내 소음 카탈로그/혼합 가이드
├─ scripts/
│  ├─ datasets/
│  │  ├─ README.md               # Zeroth 준비 가이드(이전 코드 재사용)
│  │  └─ export_zeroth_placeholder.py
│  └─ noise/
│     ├─ README.md               # 노이즈 수집 가이드 & 예시
│     ├─ download_aihub_noises.sh
│     ├─ build_noise_catalog.py  # 노이즈 메타(jsonl) 빌더
│     └─ preprocess_noise_resample.py # 16k/mono 표준화
├─ notebooks/
│  └─ 01_gap_hallu_sweep.ipynb   # (선택) 갭/SNR/크로스페이드 스윕
├─ src/hallu/                    # (코드 스켈레톤은 별도 레포 또는 추후 추가)
├─ requirements.txt
├─ .pre-commit-config.yaml
└─ README.md
```

---

## 원천 데이터
- **Zeroth Korean** — Hugging Face: `kresnik/zeroth_korean`  
  - 음성(WAV/FLAC)과 전사 텍스트로 구성.
  - 본 레포에서는 **동일 화자 기준**으로 2–3개 발화를 뽑아 합성합니다.
  - 라이선스/사용조건은 해당 데이터셋을 따릅니다(상용/연구 목적 범위 확인 필요).  
- **다운로드/정리**  
  - 기존에 사용하던 **내부 스크립트/코드**를 그대로 재사용하세요(경로는 `data/raw/zeroth/`로 정리).  
  - 예: `scripts/datasets/README.md` 참고.

---

## 노이즈 소스 & 카탈로그
- **수집 위치**: `data/raw/noises/`
- **권장 소스(예시)**: 실내 환경 소음(회의실/홈오피스), 가전/팬/환기, 키보드·마우스 등 **자체 녹음**, 또는 공개 코퍼스(예: 생활 소음/배경음). 각 소스의 **라이선스**를 반드시 확인하세요.
- **카테고리 체계(실내 빈출)**  
  A. **지속/톤성 기계음**: HVAC/에어컨/공기청정기, 팬/프로젝터, 전원 험(50/60 Hz) + 고조파, LED 드라이버(3–12 kHz)  
  B. **간헐/생활 소음**: 키보드/마우스, 의자·책·종이, 문 여닫힘/노크, 컵·스푼 등  
  C. **사람 소리(비음성/준음성)**: 기침/재채기/목 가다듬기, 숨소리, 옷 마찰  
  D. **장치/알림류**: 슬랙/팀즈/메일/캘린더, 전화 진동/알림, UI 효과음  
  E. **음향학적 요인**: **잔향(RT60 0.2–0.6 s)**, 에코/누설(ERL/ERLE)  
  F. **네트워크/코덱 인공물**: 패킷 손실/지터→PLC, OPUS 저비트레이트 인공물, AGC/노이즈 게이트 펌핑, 클리핑/리샘플링
- **혼합 가이드**: SNR은 5–20 dB 범위 권장, 이벤트성 소음은 **간헐적**으로 (예: 분당 2–8회, 50–300 ms).  
- **카탈로그**: `scripts/noise/build_noise_catalog.py`로 `NOISES.jsonl` 생성(파일경로, 길이, RMS, 카테고리, 태그).

자세한 내용은 `docs/noise_catalog.md`에 정리되어 있습니다.

---

## 빠른 시작
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Zeroth/노이즈를 각 경로에 배치 후(또는 스크립트로 준비)
# 합성 파이프라인은 별도 src/hallu 코드(차후 추가)에서 실행합니다.
# 아래는 예시:
# python -m src.hallu.cli create-dataset --config configs/default.yaml --split train
# python -m src.hallu.cli create-dataset --config configs/default.yaml --split valid --limit 1000
```

---

## 설정 파일
`configs/default.yaml`을 참고하세요. (경로/합성/라벨/DPO/스플릿/런타임)

---

## 파이프라인 개요
1) **Pairing**: Zeroth에서 **동일 화자**로 AB 또는 ABC 페어 구성  
2) **VAD**: Silero로 EOS(A), SOS(B[, C]) **무음 길이 측정**  
3) **Gap Decide**: 자연 무음이 충분? → 유지/소음 치환/concat; 아니면 **인공 간극 삽입**(길이·SNR 샘플링)  
4) **Audio Ops**: 제로-크로싱 컷, **크로스페이드 10–50 ms**, 피크정규화(-1 dBFS)  
5) **Labeller**: **`<SIL>` 1회/간극**, 연속 금지, 텍스트 정규화; `label_variants`(with_sil/no_sil) 생성  
6) **Manifest**: `{"audio","label","meta"}` JSONL 기록, `stats.json`

---

## 라벨링 규칙
- `<SIL>`은 **간극마다 정확히 1회**, **연속 `<SIL>` 금지**  
- `<SIL>` 길이는 텍스트에 반복하지 않고 **`meta.gap.ms`**로만 표현  
- `label`은 **현재 실험(chosen 정책)**과 일치. `label_variants`에 양안 보관  
- ABC(3발화)일 경우 `label = A <SIL> B <SIL> C`, `meta.gap`은 배열

---

## 매니페스트 스키마
문서는 `docs/dataset_schema.md` 참고. 각 라인은 아래 3키를 가짐:
- `audio`: 합성 wav 경로
- `label`: 텍스트(예: `…A… <SIL> …B…`)
- `meta`: 스키마 버전, 화자/발화/간극/SNR/오디오 속성, variants, DPO chosen 등

---

## 문서 모음
- `docs/audio_concatenation.md`: 자연스러운 이어붙이기 가이드
- `docs/hallucination_metrics.md`: jiwer로 **HER/IR/DR/WER + FPM-NS** 계산법
- `docs/dataset_schema.md`: JSONL 스키마 상세
- `docs/data_sources.md`: Zeroth/노이즈 **원천/라이선스/정리 방법**
- `docs/noise_catalog.md`: **실내 소음 카테고리**와 혼합(SNR/이벤트율) 가이드

---

## 로드맵
- [ ] `src/hallu` 합성 CLI 스켈레톤 추가
- [ ] DPO `rejected` 자동 생성기(공격 디코딩 + 품질 필터)
- [ ] 단위 테스트(연속 `<SIL>` 방지, 메타 유효성)
- [ ] 병렬 최적화 및 스트리밍 합성
- [ ] 다국어/다도메인 소음 확장

---

## 라이선스 / 고지
- Zeroth(`kresnik/zeroth_korean`) 및 각 **노이즈 소스**의 라이선스를 준수해야 합니다.
- Silero VAD, jiwer 등 외부 종속의 라이선스는 각 프로젝트를 따릅니다.