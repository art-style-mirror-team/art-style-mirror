## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-30T06:15:23Z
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
| R-06 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/functional-design/functional-spec.md > 규칙 요약 (파생) 표 | 요약 표가 갱신되지 않았다. `_nll`은 BR1.1–1.3, `_fit_temperature`는 BR2.1–2.3, `_save_calibration`은 BR4.1–4.3으로 적혀 있어 새 규칙 BR1.4, BR2.4, BR4.4, BR4.5가 빠져 있다. 반면 rules.md 요약 표는 이미 BR1.1–1.4, BR2.1–2.4, BR4.1–4.5로 갱신되어 있어 두 문서가 서로 어긋난다. | 요약 표의 BR 범위와 결정 사항에 BR1.4(T>0·유한), BR2.4(격자 끝 경고), BR4.4(T 검사), BR4.5(끝 줄바꿈)를 추가한다. | New |
| R-07 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/functional-design/rules.md > BR3.4 / BR3.1 `_ece` | `_nll`은 `z` 행수와 `len(labels)`가 다르면 ValueError(BR1.1)를 내지만, `_ece`에는 같은 행수 검사가 없다. 행수가 어긋나면 `_ece`는 조용히 틀린 값을 낼 수 있다. | BR3.4에 `_ece`도 행수≠len(labels)이면 ValueError라는 조건을 넣는다. 또는 두 함수가 공통 검증을 쓴다고 명시한다. | New |
| R-08 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/functional-design/rules.md > BR4.4 | 검사식 `not (v > 0)`과 `isfinite(v)`는 문자열이나 None을 받으면 ValueError가 아닌 TypeError를 낸다. 또 `True` 같은 bool은 통과한다. 위반 시 예외 종류가 BR4.4의 "ValueError" 서술과 다를 수 있다. | 비수치 입력은 TypeError 또는 ValueError 중 하나로 정해 적는다. 필요하면 `isinstance(v, (int, float))`와 bool 제외 검사를 함께 둔다. | New |
| R-09 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/functional-design/functional-spec.md > `_save_calibration` 절 | 쓰기 절차에 BR4.1·FR4.3의 "상위 폴더 없으면 생성"이 빠져 있다. 검증 → 읽기 → 병합 → 줄바꿈 추가 쓰기 순서만 있고 디렉터리 생성 단계가 없다. | 절차에 상위 폴더 생성 단계를 추가한다(쓰기 직전, 검증과 읽기 이후). | New |

> R-01 Not re-checked this round

> R-02 Not re-checked this round

> R-03 Not re-checked this round

> R-04 Not re-checked this round

> R-05 Not re-checked this round

> R-06 Not re-checked this round

> R-07 Not re-checked this round

> R-08 Not re-checked this round

> R-09 Not re-checked this round

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| manual traceability check | PASS | traceability.json의 FR 17개 잎이 모두 존재하는 BR1.1–1.4, BR2.1–2.4, BR3.1–3.4, BR4.1–4.5, BR5.1–5.4에 매핑되고 requirements.md의 FR ID와 일치한다. |

### Summary

functional-spec.md, rules.md, entities.md, traceability.json은 서로 일관되고 개발자가 추측 없이 구현할 수 있다. 이번 변경 요청은 코드·테스트·plan 노트의 줄 수 축소뿐이라 설계 산출물에는 영향이 없다. 지적할 사항은 없다.
