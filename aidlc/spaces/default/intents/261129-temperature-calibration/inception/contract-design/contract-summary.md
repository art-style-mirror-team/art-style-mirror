# Contract Summary — #14 온도 보정

> 출처: `../units-generation/unit-of-work.md`(U1), `../units-generation/unit-of-work-dependency.md`
> (단일 Unit, 경계 없음), `../requirements-analysis/requirements.md`(FR4, NFR2).

작업은 단일 Unit(U1, B 판정·융합)이고 유닛 간 경계가 없다. 시스템 **외부**로 노출되는 API도
새로 만들지 않는다. 따라서 공개/외부 API 계약은 추가되지 않는다. #14가 실제로 건드리는 유일한
형식 경계는 **내부 공유 스키마** `artifacts/calibration.json`이다(B가 쓰고, 런타임 `predict_clip`·
`fuse`가 읽음). `contracts/interfaces.md`의 공개 계약은 **바꾸지 않는다**(NFR2, 팀 DECIDED).

## Contracts

| # | Provider Unit | Consumer | Mechanism | Owner |
|---|---|---|---|---|
| 1 | U1 (B, `_save_calibration`·eval.ipynb) | classify 런타임 (`load_calibration`→`predict_clip`·`fuse`) | 공유 스키마 파일 (`artifacts/calibration.json`) | B |

### 계약 1 — `artifacts/calibration.json` (공유 스키마)

B가 검증셋으로 정한 보정 파라미터를 JSON 파일로 저장하고, 런타임이 읽어 확률 보정·융합에 쓴다.
`load_calibration()`은 파일이 없거나 키가 빠지면 `DEFAULT_CALIBRATION`으로 채운다(기존 동작). #14는
`T_clip`만 실제 값으로 갱신하며, **넘긴 키만 병합**하고 나머지 기존 키는 보존한다(FR4).

```yaml
# shared-schema: artifacts/calibration.json
type: object
description: >
  CLIP·OpenCV 관점 확률 보정/융합 파라미터. 파일이 없거나 키가 없으면
  classify.py의 DEFAULT_CALIBRATION 값이 읽기 시점에 채워진다.
properties:
  T_clip:
    type: number        # > 0. CLIP(선형 로짓) 소프트맥스 온도. #14가 검증셋 NLL 최소로 정함.
    default: 1.0
  T_cv:
    type: number        # > 0. OpenCV 관점 온도. #14 범위 밖(C의 PR #81 이후 별도). 기본 1.0 유지.
    default: 1.0
  w:
    type: number        # fuse() 가중합 가중치. #14는 건드리지 않음.
    default: 0.8
  method:
    type: string        # 융합 방식. #14는 건드리지 않음.
    default: weighted_sum
writer: "U1 (B): _save_calibration() — 넘긴 키만 병합, 나머지 보존"
readers: ["load_calibration()", "predict_clip() (T_clip)", "fuse() (w, method)"]
```

## 변경하지 않는 공개 계약 (`contracts/interfaces.md`, 인용)

| 계약 함수 | 반환/형식 | #14 영향 |
|---|---|---|
| `predict_clip(emb) -> dict` | `{"artists": {name: prob}, "styles": {name: prob}}`, 온도 보정 적용 | **시그니처·형식 불변.** `T_clip`이 기본 1.0 대신 검증셋으로 정한 값이 되어 확률이 재보정될 뿐 |
| `fuse(p_clip, p_cv) -> list[tuple]` | `[(artist, prob)] × 3`, `calibration.json`의 `w`·`method` 사용 | 불변. `w`·`method`는 #14가 손대지 않음 |

새로 추가하는 `_nll`·`_fit_temperature`·`_ece`·`_save_calibration`은 모두 **비공개**(`_` 접두)이며
`contracts/interfaces.md`의 계약 대상이 아니다. 시그니처는 B 재량(Functional Design에서 확정).

## Contract ownership rules

- `contracts/interfaces.md`는 팀 공동 소유다. 함수 이름·입출력은 팀 합의(계약 변경 이슈) 후
  별도 PR로만 바꾼다. #14는 바꾸지 않는다.
- `artifacts/calibration.json` 스키마는 B 소유다. 키 추가는 가법적(additive)이며 `load_calibration`이
  모르는 키를 무시/기본값 병합하므로 읽는 쪽이 깨지지 않는다. `_save_calibration`은 넘긴 키만
  병합해 다른 담당자가 쓴 키(예: `T_cv`, `w`)를 지우지 않는다.

## Open questions

| Contract | Question | Blocks |
|---|---|---|
| (없음) | #14 범위에서 미해결 계약 쟁점 없음. `T_cv`는 범위 밖(C PR #81 이후). | — |
