## Review

**Verdict:** READY
**Reviewer:** aidlc-product-lead-agent
**Date:** 2026-11-29T17:56:58Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261129-temperature-calibration/inception/requirements-analysis/requirements.md > FR5.1 / FR5.3 | 최종 `T_clip`을 맞추는 검증셋이 중복 포함 전체인지 중복 제외본인지 적혀 있지 않다. FR5.3은 "중복 포함/제외 두 경우로 지표를 보여준다"고만 하고, FR5.4는 "정한 T_clip"을 저장한다고만 한다. 어느 쪽으로 맞추느냐에 따라 `calibration.json`에 들어가는 값이 달라지고 런타임 `predict_clip`에 바로 반영된다. | `T_clip`을 맞추는 집합(전체 검증셋 또는 중복 제외본)을 명시한다. 다른 쪽 집합은 평가 표에만 쓴다고 적고, 두 집합에서 구한 T를 함께 보고할지도 정한다. | New |
| R-02 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/inception/requirements-analysis/requirements.md > FR2 AC, FR2.2 | AC가 "범위 안이고 격자 최소"만 검사한다. 동률 시 더 작은 T, 경계 `0.5`·`5.0` 포함, 격자 점 수(91개) 같은 결정적 규칙은 pass/fail 기준이 없다. 테스트에서 FR2.2를 확인할 수 없다. | 동률 입력(예: 모든 T에서 같은 NLL)에서 `0.5`를 돌려준다는 기준과 격자가 91개이고 양 끝을 포함한다는 기준을 AC에 추가한다. | New |
| R-03 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/inception/requirements-analysis/requirements.md > FR3 | 비닝 코너가 정해져 있지 않다. 신뢰도가 정확히 `1.0`이거나 구간 경계값일 때의 귀속(마지막 구간 우측 닫힘 여부)과, n=0 입력일 때의 동작이 빠져 있다. 구간 경계에 걸리는 샘플 때문에 샘플 수 합 = n이 깨질 수 있다. | 구간을 좌측 열림/우측 닫힘으로 할지 정하고 `conf==1.0`이 마지막 구간에 들어간다고 명시한다. 빈 입력 처리(예외 또는 0)를 요구사항이나 가정으로 적는다. | New |
| R-04 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/inception/requirements-analysis/requirements.md > FR5.2 / NFR3 | 같은 검증셋에서 T를 맞추고 같은 검증셋으로 보정 후 NLL·ECE를 보고하면 낙관적으로 나온다(in-sample). 의도된 설계일 수 있으나 요구사항에 한계가 적혀 있지 않다. 기록되는 수치가 일반화 성능으로 읽힐 위험이 있다. | 표의 "보정 후" 수치가 T를 맞춘 같은 검증셋 기준이라는 점을 FR5.2나 가정에 한 줄로 명시한다. 테스트셋 평가는 #26이라는 점을 함께 적는다. | New |
| R-05 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/inception/requirements-analysis/requirements.md > FR5.3 | "검증셋 id(26장)"처럼 개수를 고정값으로 적었다. `near_duplicates.csv`가 갱신되면 요구사항과 어긋난다. 또 `near_duplicates.csv`에서 검증 id를 고르는 컬럼·조건(예: `id`가 검증셋 쪽)이 모호하다. | 26은 현재 파일 기준 예시값이라고 표시하고, 제외 대상이 `id` 컬럼(검증셋)이라는 점을 분명히 쓴다. AC에는 제외 후 샘플 수가 전체에서 중복 id 수를 뺀 값과 같다는 검사를 넣는다. | New |
| R-06 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/inception/requirements-analysis/requirements.md > FR1 AC, FR4 / Open questions OQ1·OQ2 | FR1.2의 `eps` 값, `_fit_temperature`의 `...`(추가 인자), OQ2의 시그니처가 모두 미정이다. 비공개 함수라 계약 밖이고 Functional Design으로 미루는 근거는 적혀 있어 막지는 않는다. 다만 FR1.2에 "정답 이름이 `names`에 없으면" 경우의 AC가 없고, FR4에 손상된 JSON 파일을 읽을 때의 동작도 정해져 있지 않다. | `eps` 기본값을 Functional Design에서 확정하도록 OQ에 추가한다. 라벨 누락·손상 JSON을 요구사항으로 둘지 범위 밖으로 적을지 한 줄로 정한다. | New |

### Summary

#14 요청 범위(`_nll`, 0.5~5.0 격자의 `_fit_temperature`, 10구간 `_ece`, 병합 저장 `_save_calibration`, eval.ipynb 비교 섹션, `T_cv` 범위 밖, 계약 불변)가 모두 FR/NFR로 추적되고 `traceability.json`의 id 25개도 `requirements.md`와 일치한다. Critical은 없고, `T_clip`을 맞추는 집합(전체 vs 중복 제외)이 정해지지 않은 점만 승인 전에 확인하면 되는 Major다. 나머지는 Functional Design에서 닫을 수 있는 Minor다.
