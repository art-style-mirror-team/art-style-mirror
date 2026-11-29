# Code Generation Plan — #12 `predict_clip()` 최종 방식 선정

## Summary

- Builds: `predict_clip()`을 로지스틱 회귀 방식으로 교체하고, 검증셋 판정 3종 비교 절을 노트북에 추가
- Touches: `modules/classify.py`, `notebooks/eval.ipynb`, `tests/test_classify.py`, `requirements.txt`
- Tests: `tests/test_classify.py`에 `predict_clip`·경고 동작 테스트 6개 추가, 기존 전체 `pytest` 유지

(요구사항 밖 데이터 모델 요소를 추가하지 않으므로 `## Assumptions`·`Adds:` 줄 없음.)

## Testing Contract (resolved)

- Methodology: custom. Ordering: 계약 형식 검사(`tests/test_smoke.py`)는 먼저 있고 그대로 통과,
  각 이슈의 동작 테스트는 구현과 함께 작성해 같은 PR에서 실행. → `predict_clip` 구현과 그 동작
  테스트를 같은 단계에서 작성하고, `tests/test_smoke.py`는 손대지 않는다.
- 커버리지 하한 없음. 조건은 전체 `pytest` 통과(NFR1).

## Steps

- [x] **Step 1 — 테스트 러너 확인(브라운필드).** 변경 전 현재 상태에서
  `.venv\Scripts\python -m pytest tests/test_classify.py tests/test_smoke.py -q`가 실행 가능한지
  확인한다. 정확한 명령은 `unit-test-instructions.md`에 기록. (test-runner readiness)
- [x] **Step 2 — `requirements.txt`에 joblib 고정 (FR4.1).** `classify.py`가 직접 `import joblib`
  하므로 설치본에서 확인한 버전 `joblib==1.6.0`을 알파벳 순서에 맞는 위치에 추가한다. 빌드 중
  `python -c "import joblib; print(joblib.__version__)"`로 1.6.0을 재확인한 뒤 적는다.
- [x] **Step 3 — `PREDICT_METHOD` 상수 (FR2.5).** `modules/classify.py`에 고른 방식을
  `PREDICT_METHOD = "linear"` 모듈 상수로 남긴다(기존 상수들 근처).
- [x] **Step 4 — `predict_clip(emb)` 교체 (FR2.1–FR2.4).** 스텁 본문(중심점 × `LOGIT_SCALE`)과
  `TODO(#9–#12)` 주석을 제거한다. 새 본문:
  - `T = load_calibration()["T_clip"]` (파일 없으면 `DEFAULT_CALIBRATION`으로 1.0 — 이미 처리됨, #14 확정 예정)
  - 입력 한 장 `(512,)`를 `np.asarray(..., float32).reshape(1, -1)`로 `(1, 512)`로 감싼다
  - `("artists","artist")`·`("styles","style")`마다 `names, z = _linear_logits(E, by)` 호출,
    `probs = _softmax(z[0], T)` 적용
  - 결과는 `{str(name): float(prob)}` — 이름은 `model.classes_` 값 그대로(예: `Post_Impressionism`),
    확률은 파이썬 `float`, 합 1
  - 반환 형식은 계약 그대로 `{"artists": {...}, "styles": {...}}` (contracts/interfaces.md 변경 없음)
- [x] **Step 5 — `_load_linear` 버전 경고 (FR3.2).** 로드한 payload의 `sklearn_version`이 현재
  `sklearn.__version__`과 다르면 `warnings.warn(...)`으로 경고를 남긴다(로드는 계속 성공). 파일 없음
  분기(`FileNotFoundError`)는 그대로 둔다.
- [x] **Step 6 — `notebooks/eval.ipynb`에 "#12 판정 3종 비교" 절 추가 (FR1.1–FR1.4).**
  - 맨 아래에 마크다운 제목 셀 + 코드 셀 추가. 첫 코드 셀에서 저장소 루트를 `sys.path`에 넣고
    `load_index()`의 `meta.attrs.get("fake")`를 확인(가짜 색인이면 표만 자리 채움).
  - 검증셋(`split=="val"`)으로 kNN(k=5, `_knn_logits`+`_topk_accuracy`), 중심점
    (`_centroid_logits`, `LOGIT_SCALE`), 로지스틱 회귀(`_linear_logits` + `artifacts/linear.pkl`,
    C=30)의 화가·화풍 Top-1·Top-3를 **중복 포함/제외** 두 기준으로 한 표(DataFrame)에 모은다.
  - 중복 목록: `artifacts/near_duplicates.csv`가 있으면 `dtype={"id": str, "train_id": str}`로 읽고,
    없으면 #10 절과 같은 기준(코사인 ≥ 0.95)으로 계산. 검증셋 중 중복인 행을 제외 기준에서 뺀다.
  - 비교 기준 설명: 화가 Top-1(중복 포함), Top-3 함께. 수치는 실제 실행 결과만.
  - **테스트셋 미사용.** 셀 출력은 지운 채로 저장한다(실행 결과 수치는 담당자가 실제 실행으로 채움).
- [x] **Step 7 — `tests/test_classify.py` 끝에 `# --- #12 predict_clip` 절 (FR3.1, FR3.2).**
  기존 `_linear_index`/`_biased` 헬퍼 재사용. 실제 `artifacts/`에 쓰지 않고 `classify._load_linear`를
  monkeypatch로 `{"artist": model, "style": model}` 반환하게 끼운다.
  - 확률 합이 1(artists·styles 각각)
  - 학습 데이터 쪽으로 치우친 입력(`_biased`)의 1위가 그 이름
  - `T_clip`을 키우면 분포가 평평해진다(1위 확률이 작아진다) — `load_calibration` monkeypatch
  - 1차원 `(512,)` 입력을 받아 예외 없이 동작
  - 반환 확률 값이 `float`
  - `_load_linear`: 저장 payload의 `sklearn_version`을 다르게 바꿔 저장 후 로드 시 `warnings.warn`이
    나는지 `pytest.warns`로 검사
  - `tests/test_smoke.py`는 수정하지 않는다.
- [x] **Step 8 — 검증·정리.** `unit-test-instructions.md`의 명령으로 테스트 통과 확인,
  `ruff format .`·`ruff check --fix .` 통과, `code-summary.md`·`traceability.json` 작성.

## Story/requirement → step traceability

| 요구사항 | 단계 |
|---|---|
| FR1.1–FR1.4 (노트북 비교 표) | Step 6 |
| FR2.1–FR2.4 (`predict_clip` 교체) | Step 4 |
| FR2.5 (`PREDICT_METHOD` 상수) | Step 3 |
| FR3.1 (동작 테스트) | Step 7 |
| FR3.2 (`_load_linear` 경고 + 테스트) | Step 5, Step 7 |
| FR4.1 (joblib 고정) | Step 2 |
| NFR1 (pytest 통과) | Step 1, Step 8 |
| NFR2 (검증셋만) | Step 6 |
| NFR3 (ruff) | Step 8 |

## Testing Contract

```json
{
  "version": 1,
  "methodology": "custom",
  "source": "team",
  "ordering": "계약 형식 검사(`tests/test_smoke.py`)는 먼저 있고 그대로 통과해야 하며, 각 이슈의 동작 테스트는 구현과 함께 작성해 같은 PR에서 실행한다.",
  "scope": "express",
  "test_strategy": "minimal",
  "project_type": "brownfield",
  "applicable_notes": [
    {
      "layer": "org",
      "text": "We treat tests as a first-class deliverable in every Bolt. The specific\nmethodology (TDD, BDD, ATDD, or classic test-after) is affirmed at\npractices-discovery and recorded in `team.md` under this heading with explicit\n`Methodology` and `Ordering` fields; Code Generation resolves those fields\nindependently from coverage, tooling, and scope notes.\n\nWhen no posture has been affirmed, our default per scope is:\n- **Methodology**: test-after\n- **Ordering**: implement each applicable testable layer, then write and run\n  that layer's tests.\n- `mvp`, `enterprise`, `feature`, `infra` add an 80% line-coverage\n  floor and CI execution before merge.\n- `bugfix`, `security-patch` add a targeted regression for the specific\n  bug/vulnerability and require the existing suite to remain green.\n- `express` uses the Minimal strategy: requirement-driven unit tests (one per\n  requirement, with a happy-path floor per component); existing tests remain\n  green.\n- `poc`, `refactor`, `workshop`, `classic` add no extra new-test floor and require the\n  existing suite to remain green.\n\nThe active `Test Strategy` still applies in every scope and determines test\nvolume/types. Scope floors are additive; they never reduce or replace the\nselected strategy.\n\nBuild and Test verifies defined coverage floors and affirmed quality targets;\nthey may not be weakened to make a step pass.\n\nAffirm a stricter posture in `team.md` if the team commits to one."
    },
    {
      "layer": "team",
      "text": "- **Methodology**: custom\n- **Methodology evidence**: 인터뷰 Q1에서 B(계약 검사가 먼저 있고, 동작 테스트는 구현과 함께)를 골랐다. 1일차부터 `tests/test_smoke.py`가 스텁과 함께 있었다.\n- **Ordering**: 계약 형식 검사(`tests/test_smoke.py`)는 먼저 있고 그대로 통과해야 하며, 각 이슈의 동작 테스트는 구현과 함께 작성해 같은 PR에서 실행한다.\n- 커버리지 하한 없음. pytest 전체 통과가 조건이다."
    },
    {
      "layer": "project",
      "text": "- 모든 변경은 `pytest` 전체 통과가 조건이다. GitHub Actions CI(`.github/workflows/ci.yml`)가 PR마다 같은 검사를 돌린다.\n- `tests/test_smoke.py`는 인터페이스 형식 검사다. 실제 구현으로 바꿔도 그대로 통과해야 하며, 통과시키려고 검사를 약하게 고치지 않는다.\n- 실제 모델을 내려받거나 불러오는 테스트는 `@pytest.mark.model`로 표시한다. 기본 실행과 CI는 이를 건너뛰고 모델 함수를 `tests/fakes.py`의 가짜로 바꿔 끼운다(`pytest --run-model`로 실제 실행). 모델 함수는 다른 모듈에서 `data.embed_image(...)`처럼 모듈을 통해 부르고, 새 모델 함수에는 `tests/fakes.py`의 `FAKES`에 가짜를 추가한다.\n- 정확도·ECE 같은 평가 수치는 검증셋으로 계산하고 실제 실행 결과만 기록한다. 테스트셋은 #26 최종 평가에서 한 번만 쓴다."
    }
  ],
  "obligations": {
    "strategy": "minimal",
    "strategy_volume": [
      "One verifiable test per requirement at the narrowest effective level.",
      "At least one happy-path unit test per component.",
      "Unit tests are the default; a bugfix/security scope floor may require an integration or E2E regression when that is the narrowest level that reproduces the defect."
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
      "Custom ordering - 계약 형식 검사(`tests/test_smoke.py`)는 먼저 있고 그대로 통과해야 하며, 각 이슈의 동작 테스트는 구현과 함께 작성해 같은 PR에서 실행한다.",
      "Implementation and tests - preserve that exact ordering; do not convert it to layer-local TDD.",
      "Environment/build configuration.",
      "Documentation and traceability."
    ]
  },
  "input_sha256": "sha256:8089a7fc2eb06341bfb02951c5e0e030276e7e8a3e38bfc6b0e7be2f1f014479",
  "contract_sha256": "sha256:2b682b6095ed36b4c0945571f932ed6e5fb3b2244f4196d20c2d023172ba3e52"
}
```
