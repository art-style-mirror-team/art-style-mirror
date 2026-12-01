# Unit of Work — Dependency DAG (#14 온도 보정)

## 개요

작업은 단일 Unit(U1, `u1-temperature-calibration`)이다. 의존하는 다른 Unit이 없다.

## 의존 관계

- U1 `u1-temperature-calibration` → 의존 없음 (`depends_on: []`).

## 통합 지점

- 없음(단일 Unit). U1은 기존 `modules/classify.py` 내부 훅(`_softmax`, `_linear_logits`,
  `load_calibration`)과 `artifacts/`의 선계산물(`linear.pkl`, `calibration.json`,
  `near_duplicates.csv`)을 읽어 쓸 뿐, 다른 Unit의 코드에 의존하지 않는다.

## 병렬 개발 기회

- 단일 Unit이므로 해당 없음.

## 토폴로지 (machine-readable)

```yaml
units:
  - name: u1-temperature-calibration
    kind: library
    depends_on: []
```
