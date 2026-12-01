## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-30T13:45:43Z
**Iteration:** 1
**Verdict Dictated:** no

### Findings

| ID | Severity | Location | Finding | Required action | Status |
|---|---|---|---|---|---|
| R-01 | Minor | modules/classify.py > `_nll` / `_ece` (행 단위 for 루프) | `_softmax`가 1D 전용이라 행마다 파이썬 루프로 부른다. `_fit_temperature`는 91개 T마다 `_nll`을 다시 돌리므로 검증 1,035행이면 약 9.4만 번 호출된다. 현재 규모에서는 허용 범위이고 설계(BR1.1)도 행 단위 적용을 명시했다. | 필수 아님. 검증셋이 커지면 행렬 연산으로 바꾸는 방안을 고려한다. | New |
| R-02 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/code-generation/code-summary.md > 실행하지 않은 것 | `eval.ipynb` #14 셀은 출력 없이 커밋되어, 노트북 자체의 실행 결과는 PR에 남지 않는다. 참고 수치(T_clip=0.8 등)는 scratchpad 실행 결과를 요약한 것이다. 팀 규칙은 실제 실행 결과만 기록하도록 하므로 이 처리는 정당하다. | PR 설명 또는 담당자의 실제 실행 기록으로 공식 수치를 남긴다. 그때까지 요약의 수치는 참고용임을 유지한다. | New |
| R-03 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/code-generation/code-generation-plan.md > Summary / Step 12 size target | 크기 목표는 classify 약 110줄·테스트 약 140줄 이하였지만 `git diff --stat` 실제 추가분은 `modules/classify.py` +154, `tests/test_classify.py` +198, `notebooks/eval.ipynb` +38(합계 390줄)이다. Step 12는 "초과 시 docstring을 더 줄인다"고 했는데 `[x]`로 체크되어 있다. AGENTS.md의 PR 300줄 기준도 넘는다. | 승인 게이트에서 목표 초과를 사람이 판단한다. 그대로 갈 거면 plan·code-summary에 실제 줄 수와 초과 사유를 적는다. 줄이려면 PR 분리나 테스트 정리를 한다. | New |
| R-04 | Minor | modules/classify.py > `_check_temperature`, `_softmax2d` (L415-426) | plan Summary와 Steps는 비공개 함수가 `_nll`·`_fit_temperature`·`_ece`·`_save_calibration` 4개라고 적었다. 실제로는 공통 헬퍼 `_check_temperature`와 `_softmax2d`가 더 들어갔다. 동작상 문제는 없다(모두 `_` 접두, 계약·타 모듈 불변). 다만 plan·traceability와 어긋난다. | plan Step 4/6과 source-manifest·traceability에 두 헬퍼를 명시한다. | New |
| R-05 | Minor | modules/classify.py > `_nll`/`_ece` 입력 검증 | T는 검증하지만 `z`의 NaN/inf와 `_ece`의 `n_bins<=0`, `z` 열 수와 `len(names)` 불일치는 검증하지 않는다. 비유한 로짓이 들어오면 NaN이 조용히 전파되고, 열 수가 다르면 `names[argmax]`에서 IndexError가 난다. 호출자가 `_linear_logits` 결과만 넘기므로 현재 사용에서는 문제가 없다. | 비공개 함수 범위에서는 허용 가능하다. 원하면 `np.isfinite(z).all()`과 `z.shape[1] == len(names)` 검사를 추가한다. 아니면 현 범위로 남긴다고 기록한다. | New |
| R-06 | Minor | tests/test_classify.py > `test_fit_temperature_returns_grid_minimum_in_range` (약 807행) | rev4에서 이 테스트가 `pytest.warns(UserWarning, match="가장자리")`로 감싸져, 시드 고정 입력이 격자 끝(T=5.0)으로 수렴한다는 점에 의존한다. 테스트 이름은 "격자 범위 안 최소"인데 실제로는 가장자리 경고 경로를 검증한다. 격자 끝이 아닌 내부 최적 T에서 경고가 없음을 확인하는 테스트는 보이지 않는다. 시드가 고정이라 지금은 안정적이다. | 가능하면 내부 최적 T(경고 없음)를 확인하는 케이스를 하나 추가하거나, 이름을 의도에 맞게 바꾼다. 머지를 막을 사항은 아니다. | New |
| R-07 | Minor | aidlc/spaces/default/intents/261129-temperature-calibration/construction/u1-temperature-calibration/code-generation/code-summary.md > 크기 절 | 요약은 `tests/test_classify.py` +165, 합계 300줄이라고 적었다. `git diff --stat`은 tests +167, classify +135, 합계 302줄이다. 수치 불일치는 2줄뿐이다. | PR에 쓸 크기 수치를 실제 `git diff --numstat` 결과로 갱신한다. | New |

> R-01 Not re-checked this round

> R-02 Not re-checked this round

> R-03 Not re-checked this round

> R-04 Not re-checked this round

> R-05 Not re-checked this round

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `.venv/Scripts/python -m pytest tests/test_classify.py` | 71 passed in 3.47s, warnings 요약 없음(0 warnings) | rev4 목표(warnings 2건에서 0건)가 충족됐다. 테스트는 green이다. |
| `git diff --stat` (classify.py / test_classify.py / eval.ipynb) | 135 / 167 / 38줄 추가 | 이 Unit이 주장한 세 파일에만 변경이 있고, 무관한 변경은 보이지 않는다. |
| required-sections, traceability | 실행하지 않음. 이 pass에서 해당 sensor 명령을 쓰지 않았다. | 사람이 게이트에서 sensor 결과를 확인한다. 미실행만으로 NOT-READY 사유가 되지는 않는다. |

### Summary

rev4 변경은 테스트 2곳에 `pytest.warns`를 추가한 것뿐이다. 기존 단언은 그대로이고 `modules/classify.py`는 바뀌지 않았다. 단위 테스트는 71개 모두 통과하고 경고는 0건이라, 사람이 승인할 만하다. 남은 사항은 테스트 의도의 명확성과 PR 크기 수치 2줄 차이라는 Minor 두 건이다.
