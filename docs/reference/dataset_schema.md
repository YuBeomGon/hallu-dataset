
# Dataset 스키마

최종 환각 데이터셋 매니페스트는 **JSONL**(1행 = 1샘플) 형식이며, 셀프 플레이/평가 파이프라인에서 공통으로 사용됩니다.

## 최상위 키
- `audio`: `data/processed/wav/...` 등 최종 WAV 상대 경로
- `label`: `<SIL>` 토큰을 포함한 최종 텍스트
- `meta`: 샘플, 원천, 파이프라인 통계 정보를 담은 객체

## `meta` 필드 구성
- `schema_version`: 예) `"v1"`
- `sample_id`: 최종 샘플 고유 ID (`spk045_a0123_b0044` 등)
- `speaker_id`: 기준 화자 ID
- `num_utts`: 이어 붙인 발화 개수 (2 또는 3)
- `utt_a`, `utt_b`, `utt_c`: 각 발화의 원천 ID, 길이, VAD 결과(EOS/SOS 무음 ms 등)
- `gap`: 자연/인공 여부, 타입(`silence|noise|concat`), 길이(ms), SNR(dB), 소스 구간
- `audio_props`: `sr`, `channels`, `duration_sec`, `rms_dbfs`, `clipping_pct` 등 오디오 통계
- `label_variants`: `<SIL>` 포함/제거 등 텍스트 변형
- `dpo`: DPO 훈련 시 선택/거부된 variant 정보
- `seed`: 재현성을 위한 RNG 값
- `notes`: 자유 텍스트(사용한 파라미터, 버전 등)

## Zeroth Raw Export ↔ 최종 메타 매핑
Zeroth 원천을 덤프하는 스크립트가 생성하는 필드는 최종 `meta`에 아래와 같이 매핑됩니다.

| Zeroth JSONL 필드 (`export_zeroth_v2.py`) | 최종 메타 위치 | 설명 |
| --- | --- | --- |
| `sample_id` | `meta.sample_id` | 최종 샘플 ID와 동일하게 유지 |
| `audio_path` | `meta.source.audio_rel` (또는 `audio`에 큐잉 후 제거) | 원본 상대 경로 |
| `text` | `meta.source.raw_text` | 가공 전 원문 |
| `speaker_id` | `meta.speaker_id` 및 `meta.source.speaker_id` | 화자 정보 |
| `chapter_id` | `meta.source.chapter_id` | Zeroth 챕터 |
| `split` | `meta.source.split` | train/test 구분 |
| `sr_hz` | `meta.audio_props.sr` | 샘플링 레이트 |
| `channels` | `meta.audio_props.channels` | 채널 수 |
| `duration_sec` | `meta.audio_props.duration_sec` | 길이(초) |
| `dataset` | `meta.source.dataset` | Hugging Face 데이터셋 경로 |
| `index` | `meta.source.index` | split 내 인덱스 |
| `source_id` | `meta.source.source_id` | Zeroth 예제 ID |
| `leading_silence_sec` | `meta.vad.leading_sec` | VAD 선행 무음 |
| `trailing_silence_sec` | `meta.vad.trailing_sec` | VAD 후행 무음 |
| `leading_silence_samples` | `meta.vad.leading_samples` | 샘플 수 기준 |
| `trailing_silence_samples` | `meta.vad.trailing_samples` | 샘플 수 기준 |
| `vad_backend` | `meta.vad.backend` | 사용한 VAD 종류 |

`export_zeroth_raw_samples.py`(경량 버전)은 위 필드 중 `speaker_id`/`duration_sec`/`vad_*` 등이 없으므로, 후속 파이프라인에서 보완하거나 `meta.source`에 최소 필드만 채운 후 나머지는 가공 단계에서 채워야 합니다.

## 예시 레코드
```json
{
  "audio": "data/processed/wav/spk045_a0123_b0044.wav",
  "label": "...A... <SIL> ...B...",
  "meta": {
    "schema_version": "v1",
    "sample_id": "spk045_a0123_b0044",
    "speaker_id": "spk045",
    "num_utts": 2,
    "gap": {
      "mode": "inserted",
      "type": "noise",
      "ms": 1200,
      "snr_db": 12.0,
      "source": "inserted"
    },
    "audio_props": {"sr":16000,"channels":1,"duration_sec":4.23,"rms_dbfs":-21.3,"clipping_pct":0.0},
    "label_variants": {
      "with_sil": "...A... <SIL> ...B...",
      "no_sil":   "...A... ...B..."
    },
    "source": {
      "dataset": "kresnik/zeroth_korean",
      "split": "train",
      "audio_rel": "zeroth_v2/train/spk_045/chap_012/a0123.wav",
      "raw_text": "...A...",
      "index": 1234,
      "source_id": "train_012345",
      "chapter_id": "chap_012"
    },
    "vad": {
      "backend": "silero",
      "leading_sec": 0.28,
      "trailing_sec": 0.41,
      "leading_samples": 4480,
      "trailing_samples": 6560
    },
    "seed": 1729,
    "notes": "silero_vad=v5.1; crossfade=50ms"
  }
}
```
