# Hallucination 지표 (WER/CER을 넘어)

## 기본: WER/CER 분해
- **WER** = (삽입 I + 삭제 D + 대치 S) / 참 단어 수 N
- **삽입률 IR** = I / N, **삭제률 DR** = D / N  
  환각은 주로 **삽입(I)**로 나타나므로 IR/HER에 주목합니다.

## HER (Hallucination Error Rate) 제안
1. **구문적 HER (Insertion-centric)**  
   - 정의: I / N 또는 I 자체를 기록 (jiwer alignment에서 I 추출)  
   - 해석: 참 문장 대비 얼마나 **불필요한 단어**를 더 말했는가?
2. **시간 정규화 HER (FPM-NS; False-Positives per Non-Speech)**  
   - 정의: 비음성(무음+소음) 1분당 삽입 단어 수  
   - 공식: `FPM_NS = (삽입_단어_수 / 비음성_총시간_초) * 60`  
   - 필요: `meta.gap`으로부터 비음성 시간 합, alignment 기반 삽입 카운트

## 마스크드(구간 한정) 지표
- **Masked WER/HER**: 갭 내부(메타의 타임윈도우)만 부분 WER/HER 계산  
  → 전체 성능을 해치지 않고 경계 환각만 줄었는지 직접 확인.

## `<SIL>` 관련 지표
- **SIL Precision@Silence**: 무음에서 `<SIL>`을 올바르게 삽입한 비율
- **SIL FPR@Speech**: 발화 구간에서 `<SIL>`을 과다 삽입한 비율  
  두 지표를 함께 모니터링해 `<SIL>` 과잉/미사용 리스크를 제어합니다.

## jiwer 예시 코드 (단어 기준)
```python
from jiwer import compute_measures

def decompose(ref: str, hyp: str):
    m = compute_measures(ref, hyp)
    N = m["truth"]["word_count"]
    I = m["insertions"]
    D = m["deletions"]
    S = m["substitutions"]
    return {
        "WER": (I + D + S) / max(1, N),
        "IR": I / max(1, N),
        "DR": D / max(1, N),
        "S": S,
        "I": I,
        "D": D,
        "N": N,
    }
```
