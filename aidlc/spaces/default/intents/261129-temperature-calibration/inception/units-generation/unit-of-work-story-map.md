# Unit of Work — Story Map (#14 온도 보정)

스토리는 생성하지 않았으므로(User Stories Skip) 행을 `FR` 기준으로 키한다. 단일 Unit이라 모든
요구사항이 U1(`u1-temperature-calibration`)으로 간다.

| FR | Unit | Directory |
|---|---|---|
| FR1.1 | U1 | u1-temperature-calibration |
| FR1.2 | U1 | u1-temperature-calibration |
| FR2.1 | U1 | u1-temperature-calibration |
| FR2.2 | U1 | u1-temperature-calibration |
| FR2.3 | U1 | u1-temperature-calibration |
| FR3.1 | U1 | u1-temperature-calibration |
| FR3.2 | U1 | u1-temperature-calibration |
| FR3.3 | U1 | u1-temperature-calibration |
| FR4.1 | U1 | u1-temperature-calibration |
| FR4.2 | U1 | u1-temperature-calibration |
| FR4.3 | U1 | u1-temperature-calibration |
| FR5.1 | U1 | u1-temperature-calibration |
| FR5.5 | U1 | u1-temperature-calibration |
| FR5.2 | U1 | u1-temperature-calibration |
| FR5.6 | U1 | u1-temperature-calibration |
| FR5.3 | U1 | u1-temperature-calibration |
| FR5.4 | U1 | u1-temperature-calibration |

## 교차 관심사(여러 Unit에 걸친 항목)

- 없음(단일 Unit).

## Unit 내 구현 순서 (U1)

1. `_nll` (FR1) → 2. `_fit_temperature` (FR2) → 3. `_ece` (FR3) → 4. `_save_calibration` (FR4)
5. `eval.ipynb` #14 섹션 (FR5): 검증셋 로짓 조립 → T 탐색·비교 → 보정 전후 NLL·ECE(중복 포함/제외) → `_save_calibration` 저장.

## 커버리지 확인

- 열거된 FR 17개 모두 U1에 배정됨. U1은 위 모든 행을 구현한다.
