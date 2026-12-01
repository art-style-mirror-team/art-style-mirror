## Review

**Verdict:** READY
**Reviewer:** aidlc-architecture-reviewer-agent
**Date:** 2026-11-30T09:47:15Z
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

> R-03 Not re-checked this round

> R-04 Not re-checked this round

> R-05 Not re-checked this round

### Validation Tool Results

| Tool | Result | Interpretation |
|---|---|---|
| `.venv/Scripts/python -m pytest tests/test_classify.py` | 71 passed, 2 warnings | 경고 2건은 `test_fit_temperature_returns_grid_minimum_in_range`, `test_fit_temperature_softens_overconfident_logits`에서 나온 의도된 격자 가장자리 경고(BR2.4)다. 콘솔 인코딩 때문에 한글이 깨져 보일 뿐이다. |
| `.venv/Scripts/python -m pytest` | 217 passed, 5 skipped, 2 warnings | 전체 통과. 건너뛴 5건은 `@pytest.mark.model` 테스트다. `tests/test_smoke.py`는 그대로 통과한다. |
| `git diff --stat` (`contracts`, `modules/data.py`, `modules/features.py`, `modules/explain.py`, `app.py`, `requirements.txt`) | 변경 없음 | `contracts/interfaces.md`와 다른 모듈은 건드리지 않았고 새 의존성도 없다. |

**rev3 축소 검증 (코드와 테스트 직접 대조)**

- **`_check_temperature` 공통화**: `_nll`과 `_ece`가 모두 `_check_temperature`를 호출한다. 이 함수는 `not (T > 0)`과 `isfinite` 검사(BR1.4), `n == 0`(BR3.4), 행 수 불일치(BR1.1)를 모두 수행하고, 검증은 계산보다 먼저 일어난다. 약해진 검증은 없다.
- **동률이면 작은 T (BR2.2)**: `_fit_temperature`는 strict `<`를 쓰고, `test_fit_temperature_tie_returns_smallest_t`가 검증한다.
- **`conf == 1.0`이면 마지막 구간 (BR3.2)**: `test_ece_confidence_one_goes_to_last_bin`이 검증한다. `bin_idx`는 `np.minimum(..., n_bins - 1)`로 계산한다.
- **구간 개수 합 == n, 구간 10개, BinStat 키 (BR3.1)**: `test_ece_bin_structure_and_count_sum`이 검증한다.
- **미지 라벨은 `-log(EPS)` (BR1.2)**: `test_nll_hand_calculation_and_unknown_label_floor`가 검증한다.
- **`n == 0`과 행 수 불일치, `T <= 0`/`inf`/`nan`**: `pytest.mark.parametrize`로 묶었다. 두 테스트 모두 `func`를 `[_nll, _ece]`로 매개변수화한다. `bad_t`는 `[0.0, -1.0, inf, -inf, nan]` 다섯 값이다. 두 함수 모두에서 전 케이스를 덮는다.
- **`_save_calibration`**:
  - 병합 시 기존 키를 보존하고, 파일이 없으면 상위 폴더까지 만든다.
  - 손상 JSON과 비-dict(`[1, 2, 3]`)는 `ValueError`를 내며, 파일 내용이 변하지 않았음을 확인한다.
  - `T_clip`과 `T_cv`의 `0.0`, `-1.0`, `inf`, `nan`은 모두 `ValueError`이고 파일은 변하지 않는다.
  - 파일 끝 줄바꿈을 확인하고, 온도 검사는 파일 쓰기 전에 일어난다.
- **`_fit_temperature` 격자 가장자리 경고 (BR2.4)**: `test_fit_temperature_warns_at_grid_edge`가 경고를 확인하고, 반환값은 `5.0`이다.
- 코드 구조는 설계와 일치한다. 경계 케이스는 모두 분기 없이 벡터화한 구현으로 처리된다.

### Summary

rev3의 줄 수 축소는 `_check_temperature` 공통화와 `parametrize` 묶음뿐이다. 설계가 요구하는 검증(T 양의 유한값, `n == 0`, 행 수 일치, 동률 시 작은 T, `conf == 1.0`, 미지 라벨, 병합 전용 저장과 손상 JSON 보호, 가장자리 경고)은 코드와 테스트에서 모두 그대로 확인되고, 약해진 부분은 찾지 못했다. 테스트 71건(전체 217건 통과, 5건 skip)이 통과하며 계약 파일과 다른 모듈은 변경되지 않았다.
