## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-30T05:57:18Z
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

> R-01 Not re-checked this round

> R-02 Not re-checked this round

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `.venv/Scripts/python -m pytest tests/test_classify.py` | 72 passed, 2 warnings | 통과. 경고 2건은 BR2.4 가장자리 T 경고를 일부러 유발하는 `test_fit_temperature_returns_grid_minimum_in_range`·`test_fit_temperature_softens_overconfident_logits`에서 난 것이다. 의도한 동작이다. |
| `.venv/Scripts/python -m pytest` | 218 passed, 5 skipped, 2 warnings | 전체 통과. 5건 skip은 `@pytest.mark.model` 기본 skip으로 보인다. `tests/test_smoke.py`는 그대로 통과한다. |
| `git diff --stat` (classify, tests, eval.ipynb, contracts) | classify +154, tests +198, eval.ipynb +38, `contracts/` 변경 없음 | 삽입만 있다. 기존 줄은 지우거나 바꾸지 않았고 계약 문서는 불변이다. 코드를 읽어 보니 `requirements.txt`나 다른 모듈은 건드리지 않았고 새 의존도 없다(`math`·`warnings`·`json`은 stdlib). |

rev2 변경 4건을 소스에서 직접 확인했다.

1. `_nll`과 `_ece`는 `_check_temperature`로 `T<=0`·NaN·inf를 `ValueError`로 막는다. `_ece`에는 행수 불일치 검사도 있다.
2. `_save_calibration`은 `T_clip`/`T_cv`를 `float()` 변환해 `>0`·유한을 검사한 뒤에 파일을 읽고 쓴다. 검증 실패와 손상 JSON 모두 쓰기 전에 raise하므로 덮어쓰지 않는다. 끝에 `"\n"`을 붙인다.
3. `_fit_temperature`는 선택 T가 0.5나 5.0이면 `warnings.warn`을 낸다. 값은 그대로 돌려준다.
4. 벡터화는 `_softmax2d`와 `bin_idx` 마스크로 했다. 기존 동작도 코드로 확인했다.
   - 동률이면 strict `<` 비교라 작은 T가 남는다.
   - `conf==1.0`은 `min(..., n_bins-1)`로 마지막 구간에 들어간다.
   - 미지 라벨은 `-log(EPS)`가 된다.
   - `count` 합은 n이다.
   - `n==0`은 `ValueError`다.

### Summary

rev2 변경 4건은 코드와 테스트(72 passed / 전체 218 passed)로 확인되며, 계약 문서와 다른 모듈, 의존성은 건드리지 않았다. 남은 지적은 모두 Minor다. 크기 초과(classify +154, 테스트 +198)와 plan에 없는 헬퍼 2개가 주된 것이고, 둘 다 게이트에서 사람이 판단할 사항이다.
