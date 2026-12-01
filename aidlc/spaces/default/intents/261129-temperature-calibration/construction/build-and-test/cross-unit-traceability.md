# Cross-Unit Traceability — #14 온도 보정

> 출처: `aidlc engine sensor-traceability --stage build-and-test` (2026-11-30).

## 센서 판정

- **Sensor verdict: FAIL** — 미커버 ID: `NFR1`, `NFR2`, `NFR3`, `NFR4`, `NFR5`.
- 모든 Functional requirement(`FR1.1`–`FR5.6`)는 커버됨.

## 미커버 사유와 실제 충족 상태 (게이트에서 사람이 판단)

센서가 NFR1–5를 미커버로 표시하는 이유는 **이 워크플로가 좁은 기능이라 `nfr-requirements`·`nfr-design`
단계를 건너뛰어(상태 파일에서 `[S]`) NFR 추적 행(traceability.json)이 작성되지 않았기** 때문이다.
NFR 자체는 구현에서 충족되며, 근거는 아래와 `build-and-test-summary.md`의 Target Verification Matrix에 있다.

| ID | NFR | 실제 상태 | 근거 |
|---|---|---|---|
| NFR1 | 재현성(결정적 순수 함수) | 충족 | `test_classify.py` 결정성 테스트 통과 |
| NFR2 | 계약 불변(함수 비공개) | 충족 | `contracts/interfaces.md` diff 없음; `test_smoke.py` green; 6함수 `_` 접두 |
| NFR3 | 데이터 분할(검증셋만) | 충족(검토) | 함수 split 비의존; `eval.ipynb` val 조립; 테스트셋 #26 전용 |
| NFR4 | 테스트/검증 | 충족 | `pytest` 217 passed, 0 failed; `test_smoke` green (CI는 PR에서 실행) |
| NFR5 | 코드 스타일 | 충족 | `ruff format --check` 29 formatted; `ruff check` All checks passed |

## Functional requirement 커버리지

| ID | 커버 | 빌드 위치 |
|---|---|---|
| FR1.1, FR1.2 | ✅ | u1-temperature-calibration: `modules/classify.py` |
| FR2.1, FR2.2, FR2.3 | ✅ | u1-temperature-calibration: `modules/classify.py` |
| FR3.1, FR3.2, FR3.3 | ✅ | u1-temperature-calibration: `modules/classify.py` |
| FR4.1, FR4.2, FR4.3 | ✅ | u1-temperature-calibration: `modules/classify.py` |
| FR5.1–FR5.6 | ✅ | u1-temperature-calibration: `notebooks/eval.ipynb` |

## 소견

- 기능 커버리지는 완전하다(FR 전부). 센서 FAIL은 NFR 추적 행 부재에서 비롯한 **문서상 공백**이며,
   NFR 실질은 위 근거로 충족된다. 사람이 승인 게이트에서 이 처리를 판단한다.
- 더 엄격히 하려면 별도 이슈로 NFR 설계 단계를 돌려 NFR 추적 행을 남길 수 있으나, #14 범위에서는 과함.
