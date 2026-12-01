# Code Generation Plan — U1 u1-temperature-calibration (#14 온도 보정) · rev4

## Summary

- Builds: `modules/classify.py`에 비공개 보정 함수 `_nll`·`_fit_temperature`·`_ece`·`_save_calibration` 4개 + 헬퍼 `_check_temperature`(온도·행수 등 공통 검증)·`_softmax2d`(2D softmax) + `notebooks/eval.ipynb` #14 섹션.
- Touches: `modules/classify.py`, `tests/test_classify.py`. `notebooks/eval.ipynb`(rev1 #14 셀 그대로)·`contracts/interfaces.md`·기존 함수 변경 없음.
- Tests: `tests/test_classify.py`에 동작 테스트(해피패스 + 경계/오류 + 입력 검증 + 경고). 기존 `tests/test_smoke.py`는 그대로 통과.

테스트 방법론: custom. 계약 검사(`tests/test_smoke.py`) 선존·통과, #14 동작 테스트는 구현과 같은 PR.
**크기(rev4)**: 줄 수는 rev3를 유지하되 테스트 2곳에 `with pytest.warns` 한 줄씩 늘어 — `classify.py` 추가분 +135줄, `tests/test_classify.py` 추가분 +167줄, 합계 302줄(AGENTS.md PR 300줄 가이드라인을 2줄 초과, 사람이 승인 게이트에서 수용, PR 하나 유지). rev3의 추가 축약 목표는 적용하지 않는다.
**rev4 변경(테스트만, 다른 코드·명세 불변)**: `test_fit_temperature_returns_grid_minimum_in_range`와 `test_fit_temperature_softens_overconfident_logits`에서 격자 끝(T=5.0) `UserWarning`이 테스트 밖으로 새어 pytest 요약에 2건으로 잡힌다. 두 테스트의 `classify._fit_temperature(...)` 호출을 `pytest.warns(UserWarning, match="가장자리")`로 감싸(기존 `test_fit_temperature_warns_at_grid_edge`·`_tie_returns_smallest_t`와 동일 방식) 경고를 잡아 pytest 출력의 warnings를 0건으로 만든다. 각 테스트의 기존 단언(격자 최소·범위, `t>1.0`·NLL 감소)은 그대로 유지한다. `modules/classify.py`는 바꾸지 않는다.

## 구현 단계 (계약 함수·형식 불변, 새 함수는 모두 비공개 `_` 접두)

> 공통 헬퍼 2개(비공개): `_check_temperature(z, labels, T)`(T 양수·유한 + n==0 + 행수 불일치 검증)와 `_softmax2d(z, T)`(행 최댓값 빼기 + 정규화, 행 루프 제거). `_nll`(Step 4)·`_ece`(Step 6)가 공유한다. 즉 비공개 함수는 보정 4개 + 헬퍼 2개 = 6개.

- [ ] **Step 1 — 구조/설정 확인**: 새 파일·패키지·설정·의존 없음(numpy + stdlib). `contracts/interfaces.md`·`requirements.txt` 불변.
- [ ] **Step 2 — 테스트 러너 확인**: `.venv/Scripts/python -m pytest tests/test_classify.py`(git bash, 슬래시) 실행 가능 확인(`unit-test-instructions.md`에 기록). 체크포인트 검증 명령은 cmd라 백슬래시 `.venv\Scripts\python -m pytest`.
- [ ] **Step 3 — 계약 검사 선존 확인**: `tests/test_smoke.py` 그대로 통과 유지.
- [ ] **Step 4 — `_nll(z, labels, names, T) -> float`** (FR1 / BR1.1–1.4):
  - **벡터화**: `z/T`에서 행 최댓값을 빼고 log-sum-exp로 `log p`를 2D로 한 번에 계산(행 루프 제거). 정답 열 `-(log p)` 평균.
  - 미지 라벨 `-log(EPS)`(`EPS=1e-12`), `n==0`·행수 불일치 → `ValueError`.
  - **`T<=0` 또는 비유한 → `ValueError`(BR1.4)**. docstring 3~5줄.
- [ ] **Step 5 — `_fit_temperature(z, labels, names) -> float`** (FR2 / BR2.1–2.4):
  91점 격자, 최소 NLL, 동률 시 작은 T. **선택 T가 0.5/5.0이면 `warnings.warn`(BR2.4)**. docstring 3~5줄.
- [ ] **Step 6 — `_ece(z, labels, names, T, n_bins=10) -> tuple[float, list[dict]]`** (FR3 / BR3.1–3.4, BR1.4):
  - **벡터화**: `softmax(z/T)` 2D 계산, `conf=행 최댓값`, `pred=argmax`. `bin=min(floor(conf*n_bins), n_bins-1)`.
  - 구간별 dict(lower/upper/mean_confidence/accuracy/count), 빈 구간 0, count 합=n.
  - **`T<=0`·비유한 → `ValueError`(BR1.4)**, `n==0`·**행수 불일치 → `ValueError`**(FD 리뷰 지적). docstring 3~5줄.
- [ ] **Step 7 — `_save_calibration(**updates) -> None`** (FR4 / BR4.1–4.5):
  - 기존 `calibration.json` 읽기(없으면 `{}`), 손상 JSON·비-dict → `ValueError`(덮어쓰기 안 함).
  - **쓰기 전** `updates`의 `T_clip`/`T_cv`가 있으면 `float()`로 수치화 후 `>0`·유한 검사, 아니면 `ValueError`(BR4.4).
  - 넘긴 키만 병합, 상위 폴더 생성, **끝에 줄바꿈 하나**(BR4.5), UTF-8. `DEFAULT_CALIBRATION`은 파일에 안 씀. docstring 3~5줄.
- [ ] **Step 8 — `notebooks/eval.ipynb` #14 섹션**: 기존 rev1 셀 유지(변경 불필요). 검증 로짓 조립 → 화가·화풍 T 비교, `T_clip`=화가 기준 중복 포함 전체 → 보정 전후 NLL·ECE(중복 포함/제외, 같은 T) → in-sample 한계 주석 → `classify._save_calibration(T_clip=...)`.
- [x] **Step 9 — 동작 테스트** (`tests/test_classify.py`, 기존 동작 유지 + 신규):
  - `_nll`/`_ece`: T=1 손계산, 미지 라벨 EPS, `n==0`, **`T<=0`·비유한 ValueError**(신규).
  - `_fit_temperature`: 범위·최소, **동률 시 0.5(경고 허용)**, **과신 입력이 5.0에 걸릴 때 `pytest.warns`**(신규). **rev4: `returns_grid_minimum_in_range`·`softens_overconfident_logits`도 `_fit_temperature` 호출을 `pytest.warns(UserWarning, match="가장자리")`로 감싸 경고 누출 0건.**
  - `_ece`: ECE≈0, `conf==1.0` 마지막 구간, count 합=n.
  - `_save_calibration`: w/method 보존·T_clip 갱신, 파일 생성, 손상 JSON 예외, **T_clip<=0/비유한 ValueError**(신규), **끝 줄바꿈**(신규). `tmp_path`로 실제 파일 미접촉.
- [x] **Step 10 — 테스트 실행**(git bash, 슬래시): `.venv/Scripts/python -m pytest tests/test_classify.py` green, 이어서 전체 `.venv/Scripts/python -m pytest` 통과. **rev4: pytest 요약의 warnings가 0건인지 확인(기존 2건 → 0건).**
- [x] **Step 11 — 포매팅/린트**: `ruff format .`·`ruff check --fix .`.
- [x] **Step 12 — 크기 확인·code-summary·traceability**: `git diff --stat`로 classify 추가분 ≤~110·테스트 추가분 ≤~140 확인, 초과 시 docstring을 더 줄인다. code-summary·traceability 갱신.

## Step → 요구사항 추적

| Step | 구현 | FR / BR |
|---|---|---|
| 4 | `_nll` (벡터화·T검증) | FR1.1·FR1.2 / BR1.1–1.4 |
| 5 | `_fit_temperature` (경고) | FR2.1·FR2.2·FR2.3 / BR2.1–2.4 |
| 6 | `_ece` (벡터화·T검증) | FR3.1·FR3.2·FR3.3 / BR3.1–3.4·BR1.4 |
| 7 | `_save_calibration` (검증·줄바꿈) | FR4.1·FR4.2·FR4.3 / BR4.1–4.5 |
| 8 | `eval.ipynb` #14 | FR5.1–5.6 / BR5.1–5.4 |

## Testing Contract

```json
{
  "version": 1,
  "methodology": "custom",
  "source": "team",
  "ordering": "`tests/test_smoke.py`의 계약 형식 검사는 구현보다 먼저 존재하며 실제 구현으로 바꿔도 그대로 통과해야 하고, 각 이슈의 동작 테스트는 그 이슈의 구현과 함께 작성해 같은 PR에서 실행한다.",
  "scope": "classic",
  "test_strategy": "standard",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: custom\n- **Methodology evidence**: 계약 형식 검사(`tests/test_smoke.py`)는 1일차 스텁과\n  함께 먼저 존재했고, 각 이슈의 동작 테스트는 구현과 함께 같은 PR에서 작성·실행한다.\n  (관행 인터뷰 Q1에서 \"계약 검사가 먼저, 동작 테스트는 구현과 함께\"를 골랐다.)\n- **Ordering**: `tests/test_smoke.py`의 계약 형식 검사는 구현보다 먼저 존재하며\n  실제 구현으로 바꿔도 그대로 통과해야 하고, 각 이슈의 동작 테스트는 그 이슈의\n  구현과 함께 작성해 같은 PR에서 실행한다.\n- 커버리지 하한은 없다. `pytest` 전체 통과가 머지 조건이다. 커버리지 측정\n  도구·설정은 두지 않는다.\n- 모든 변경은 `pytest` 전체 통과를 확인한 뒤 올린다. GitHub Actions\n  CI(`.github/workflows/ci.yml`)가 PR마다 같은 검사를 돌린다.\n- `tests/test_smoke.py`는 인터페이스 형식 검사다. 통과시키려고 검사를 약하게\n  고치지 않는다.\n- 실제 모델을 내려받거나 불러오는 테스트는 `@pytest.mark.model`로 표시한다.\n  기본 실행과 CI는 이를 건너뛰고 모델 함수를 `tests/fakes.py`의 가짜로 바꿔\n  끼운다(`pytest --run-model`으로 실제 실행). 모델 함수는 다른 모듈에서\n  `data.embed_image(...)`처럼 모듈을 통해 부르고, 새 모델 함수에는\n  `tests/fakes.py`의 `FAKES`에 가짜를 추가한다.\n- 정확도·ECE 같은 평가 수치는 검증셋으로 계산하고 실제 실행 결과만 기록한다.\n  테스트셋은 #26 최종 평가에서 한 번만 연다."
    },
    {
      "layer": "project",
      "text": "- 모든 변경은 `pytest` 전체 통과가 조건이다. GitHub Actions CI(`.github/workflows/ci.yml`)가 PR마다 같은 검사를 돌린다.\n- `tests/test_smoke.py`는 인터페이스 형식 검사다. 실제 구현으로 바꿔도 그대로 통과해야 하며, 통과시키려고 검사를 약하게 고치지 않는다.\n- 실제 모델을 내려받거나 불러오는 테스트는 `@pytest.mark.model`로 표시한다. 기본 실행과 CI는 이를 건너뛰고 모델 함수를 `tests/fakes.py`의 가짜로 바꿔 끼운다(`pytest --run-model`로 실제 실행). 모델 함수는 다른 모듈에서 `data.embed_image(...)`처럼 모듈을 통해 부르고, 새 모델 함수에는 `tests/fakes.py`의 `FAKES`에 가짜를 추가한다.\n- 정확도·ECE 같은 평가 수치는 검증셋으로 계산하고 실제 실행 결과만 기록한다. 테스트셋은 #26 최종 평가에서 한 번만 쓴다."
    }
  ],
  "obligations": {
    "strategy": "standard",
    "strategy_volume": [
      "Five to eight tests per component.",
      "Unit tests plus integration tests for key boundaries.",
      "Add E2E, performance, or security tests when requirements demand them."
    ],
    "scope_floor": [
      "Keep the existing test suite green.",
      "This scope adds no extra new-test floor beyond the selected test strategy."
    ],
    "combination_rule": "Apply every selected-strategy obligation and every scope-floor obligation; neither replaces the other, and a targeted scope regression may add the narrowest necessary test type beyond the strategy default."
  },
  "plan_profile": {
    "methodology": "custom",
    "runner_step": "Verify the existing test runner/configuration and record the exact unit-scoped command.",
    "runner_ready_before_first_test": true,
    "testable_layers": [
      "Data model / database behavior",
      "Repository / data access",
      "Business logic",
      "API / endpoint",
      "Frontend behavior"
    ],
    "steps": [
      "Project structure and production configuration skeleton.",
      "Verify the existing test runner/configuration and record the exact unit-scoped command.",
      "Custom ordering - `tests/test_smoke.py`의 계약 형식 검사는 구현보다 먼저 존재하며 실제 구현으로 바꿔도 그대로 통과해야 하고, 각 이슈의 동작 테스트는 그 이슈의 구현과 함께 작성해 같은 PR에서 실행한다.",
      "Implementation and tests - preserve that exact ordering; do not convert it to layer-local TDD.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:70d41575513776b705ca3bcb09dc4cb0d4fe447aa23ae397d6a27e878030aa54",
  "contract_sha256": "sha256:8923b374d4c989e8f9508f6d5ed9a16f7835bf6e973d54a24476675338591714"
}
```
