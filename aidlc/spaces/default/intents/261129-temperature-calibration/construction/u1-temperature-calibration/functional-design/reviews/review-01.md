## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-29T18:41:42Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Major | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/functional-design/rules.md > BR1.1 / BR3.1 (`_nll(z, labels, T)`, `_ece(z, labels, T, n_bins=10)`) | BR1.1은 "names에서 labels[i]의 열"을 찾으라고 하지만 두 함수 시그니처에 `names`가 없다. `_linear_logits`는 `(names, z)`를 돌려주고 z 자체에는 열 이름이 없다. 개발자는 라벨→열 매핑을 어디서 얻는지 추측해야 한다. 또 BR1.2의 "names에 없는 라벨" 처리는 names 없이는 구현할 수 없다. | `_nll`, `_ece`(필요하면 `_fit_temperature`도)에 `names` 인자를 명시하거나, labels를 열 인덱스로 받는다고 정하고 그 경우 BR1.2를 어떻게 표현할지 적는다. functional-spec.md와 rules.md의 시그니처를 맞춘다. | New |
| R-02 | Minor | modules/classify.py `_softmax` (line 65-68) vs functional-spec.md > `_nll` 동작 | `_softmax(z, T)`는 1차원 전용이다. `z.max()`와 `z.sum()`이 전체 배열에 걸리므로 (n, 이름수) 배열을 그대로 넘기면 조용히 틀린 값이 나온다. 명세는 "각 행에 `_softmax` 재사용"이라고만 쓰여 있다. | 행별 루프(또는 `_softmax`가 1D 전용이라는 점)를 BR1.1·BR3.1 logic에 명시한다. 격자 91점 × 1,035행의 루프 비용이 허용 범위라는 한 줄도 적는다. | New |
| R-03 | Minor | rules.md > BR3.1 violation vs BR3.4 | BR3.1은 n==0일 때 "ValueError 또는 (0.0, 빈 통계)"라고 하고 BR3.4는 ValueError로 확정한다. 한 문서 안에서 서로 다르게 읽힌다. | BR3.1 violation을 "BR3.4에 따라 ValueError"로 통일한다. | New |
| R-04 | Minor | functional-spec.md > `_ece` 반환 `list[BinStat]` / rules.md > BR1.3 `applies_to: _ece` | `BinStat`는 classify.py에 정의된 타입이 아니고 본문에는 튜플로 적혀 있어 dataclass인지 튜플인지 불명확하다. BR1.3은 EPS를 `_ece`에도 적용한다고 하지만 `_ece`에는 log 계산이 없다. | 구간 통계의 구체 타입(예: 5-튜플 또는 NamedTuple)을 정하고, BR1.3의 `applies_to`에서 `_ece`를 뺀다. | New |
| R-05 | Minor | rules.md > BR4.1 / BR4.2 | 기존 파일이 유효한 JSON이지만 dict가 아닌 경우(예: 리스트)와 쓰기 중 중단 시 파일이 깨지는 경우가 정해져 있지 않다. BR4.2는 "예외 전파(또는 감싸 raise)"로 둘 중 하나를 고르지 않았다. | 비-dict JSON도 BR4.2와 같이 예외로 처리한다고 쓰고, 예외 형태(그대로 전파 vs `ValueError`로 감싸기)를 하나로 정한다. 임시 파일에 쓴 뒤 교체할지도 정한다. | New |

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| traceability.json 수동 대조 | FR1.1–FR5.6 17개가 모두 존재하는 BR(BR1.1–BR5.4)에 매핑됨 | 누락·고아 없음 |
| classify.py 대조 | `CALIBRATION_PATH`, `DEFAULT_CALIBRATION`, `load_calibration`(병합은 읽기 시점), `_linear_logits -> (names, z)`와 명세가 일치. `_softmax`는 1D 전용 | 격자(91점, 정수 인덱스), 동률 시 작은 T(strict less), ECE 구간 `min(floor(conf*10), 9)`, 빈 구간, n==0 ValueError, 병합 전용 저장은 모두 구현 가능하고 서로 일관됨 |

### Summary

격자, ECE 비닝, 병합 저장 규칙은 구현 가능하고 요구사항과 일치한다. Major는 1건으로, `_nll`/`_ece`가 라벨을 열에 대응시킬 `names`를 받지 않아 시그니처가 규칙과 맞지 않는다. 구현 전에 이 시그니처를 정해야 한다.
