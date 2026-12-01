# Functional Spec — U1 u1-temperature-calibration (#14 온도 보정)

이 문서는 **워크플로의 source of truth**다. 엔티티 모양은 `entities.md`, 결정 규칙은 `rules.md`가
source of truth이며 아래 ER·규칙 요약은 그로부터 파생된 읽기용 뷰다. 코드는 code-generation에서 쓴다.

## 함수 동작 명세 (classify.py, 모두 비공개)

> **공통(R-Major)**: `_nll`·`_fit_temperature`·`_ece`는 로짓 `z`의 열과 정답 이름을 잇기 위해
> **`names`를 인자로 받는다**(`_linear_logits(E, by)`가 주는 `(names, z)`의 `names`를 그대로 넘긴다).
> `labels[i]`의 열 = `names.index(labels[i])`, 없으면 None(오답). `_softmax`는 1D 전용이므로 각 함수는
> **행마다** `softmax(z_i/T)`를 적용한다(2D를 통째로 넘기지 않는다).

### `_nll(z, labels, names, T) -> float` (FR1 / BR1)
- 입력: `z` `(n, 이름수)`, `labels` 길이 n, 열 이름 `names`, 온도 `T`.
- 동작: `softmax(z/T)`를 **행 단위로 벡터화**해 계산한다(행 최댓값을 뺀 log-sum-exp로 안정적으로). 정답 열
  확률에 `-log(p+EPS)`, 평균 반환. `_softmax`가 1D 전용이라 함수가 자체적으로 2D 벡터 연산을 쓴다.
- 미지 라벨: `names`에 없음 → 정답 확률 0으로 보고 `-log(EPS)` 기여(BR1.2). `EPS=1e-12`(BR1.3).
- 예외: `T<=0`이거나 비유한 → `ValueError`(BR1.4). `n==0` 또는 행수≠len(labels) → `ValueError`(BR3.4/BR1.1).

### `_fit_temperature(z, labels, names, ...) -> float` (FR2 / BR2)
- 후보 `T_i = round(0.5 + 0.05*i, 2)`, `i=0..90`(91개, 양끝 포함, 정수 인덱스 생성).
- 각 후보의 `_nll(z, labels, names, T_i)` 중 **최소**를 주는 `T` 반환. 동률이면 가장 작은 `T`(오름차순 strict-less 갱신, BR2.2).
- 선택된 T가 `0.5` 또는 `5.0`(격자 끝)이면 `warnings.warn`로 범위 가장자리 경고(BR2.4). 값은 그대로 반환.

### `_ece(z, labels, names, T, n_bins=10) -> tuple[float, list[BinStat]]` (FR3 / BR3)
- `softmax(z/T)`를 **행 단위로 벡터화**해 계산. 샘플별 `conf=max(p)`, `pred=names[argmax(p)]`; 적중 = `pred==labels[i]`.
- 예외: `T<=0`이거나 비유한 → `ValueError`(BR1.4).
- 구간 `bin = min(floor(conf*10), 9)` → `conf==1.0`은 마지막 구간(BR3.2). `[lo,hi)` 좌측 포함.
- `ECE = Σ_j (count_j/n)·|mean_conf_j − acc_j|`. 반환: 전체 ECE + 구간별 `BinStat` 10개.
- `BinStat`은 키 `lower, upper, mean_confidence, accuracy, count`를 갖는 **dict**(또는 동등한 NamedTuple)다.
- 빈 구간은 0 기여·count 0(BR3.3). `n==0` → `ValueError`(BR3.4).

### `_save_calibration(**updates) -> None` (FR4 / BR4)
- `updates`의 `T_clip`·`T_cv`가 있으면 **쓰기 전에** 각각 `>0`·유한 검사, 아니면 `ValueError`(BR4.4).
- `existing = json.load(CALIBRATION_PATH)` (없으면 `{}`), `existing.update(updates)`, 끝에 줄바꿈 하나를 붙여 UTF-8로 쓰기(BR4.5).
- 손상 JSON·비-dict는 삼키지 않고 예외 전파(BR4.2). `DEFAULT_CALIBRATION`은 파일에 쓰지 않음(BR4.1, 읽기 시점 `load_calibration`이 채움).

## 워크플로 — eval.ipynb #14 섹션 (FR5 / BR5)

1. **검증셋 로짓 조립**: `load_index()`에서 검증 split 행을 고르고(기존 #9~#12 셀 패턴 재사용), 임베딩에
   `_linear_logits(E, "artist")`·`_linear_logits(E, "style")`로 로짓과 정답 라벨을 만든다.
2. **T 탐색·비교**: 화가·화풍 각각 `_fit_temperature`로 최적 T를 구해 표로 비교한다. 최종 `T_clip`은
   **화가 기준, 중복 포함 전체**(BR5.1). 같은 `T_clip`을 화풍에도 적용.
3. **보정 전후 지표**: 화가·화풍 각각 `T=1`과 `T=T_clip`의 `_nll`·`_ece`를 표로 보여준다.
4. **중복 포함/제외**: 같은 `T_clip`으로, `near_duplicates.csv`의 검증 id(현재 26장) 제외본에서도 지표를
   다시 계산해 나란히 보여준다(BR5.2). 파일 없으면 코사인 0.95 이상으로 직접 계산.
5. **한계 명시**: '보정 후'가 in-sample임을 한 줄 적고 테스트셋은 #26임을 밝힌다(BR5.3).
6. **저장**: `classify._save_calibration(T_clip=<값>)`로 병합 저장(BR5.4).

### 상태 전이

`artifacts/calibration.json`의 `T_clip`: `기본 1.0(미보정)` → (#14 저장) → `검증셋 최적값(보정)`.
`predict_clip`은 `load_calibration()["T_clip"]`을 읽으므로 저장 즉시 런타임에 반영된다(A3, PR #82).

## ER 다이어그램 (파생, source = entities.md)

```mermaid
erDiagram
    CalibrationConfig {
        number T_clip
        number T_cv
        number w
        string method
    }
    EvalSample {
        number_array logits
        string true_label
        boolean is_near_duplicate
    }
    BinStat {
        number lower
        number upper
        number mean_confidence
        number accuracy
        integer count
    }
    EvalSample ||--o{ BinStat : "신뢰도로 구간에 귀속"
    CalibrationConfig ||--|| EvalSample : "T_clip로 로짓 보정"
```

## 규칙 요약 (파생, source = rules.md)

| 영역 | 규칙 | 결정 사항 |
|---|---|---|
| `_nll` | BR1.1–1.3 | 평균 NLL, 미지 라벨 `-log(EPS)`, `EPS=1e-12` |
| `_fit_temperature` | BR2.1–2.3 | 91점 격자(정수 인덱스), 동률 시 작은 T |
| `_ece` | BR3.1–3.4 | 10구간 `[lo,hi)`, `conf==1.0`→마지막 구간, 빈 구간 0, `n==0`→ValueError |
| `_save_calibration` | BR4.1–4.3 | 넘긴 키만 병합, 손상 JSON 예외, classify.py 배치 |
| eval #14 | BR5.1–5.4 | T 고정(중복 포함 전체)·비교·in-sample 한계·병합 저장 |
