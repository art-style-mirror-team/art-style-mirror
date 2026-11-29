# Test Results — #12

실행일: 2026-11-30. 브랜치 `feat/12-predict-clip`.

## Build status

- 빌드 단계 없음(순수 파이썬). `ruff format --check .` → `29 files already formatted`,
  `ruff check .` → `All checks passed!` (성공).

## Test results

| 명령 | 결과 |
|---|---|
| `.venv\Scripts\python -m pytest tests/test_classify.py tests/test_smoke.py -q` (이 작업 범위) | 59 passed, 2 skipped |
| `.venv\Scripts\python -m pytest -q` (전체 스위트, NFR1) | **180 passed, 5 skipped** |

- 합계: 전체 180 passed, 0 failed, 5 skipped.
- skip 5건은 기존 `@pytest.mark.model`(실제 모델) 테스트로 설계상 `--run-model` 없이는 건너뛴다. 실패 아님.
- 실패 상세: 없음.
- 커버리지: 팀 규칙상 수치 하한 없음(조건은 전체 pytest 통과). 커버리지 도구는 구성돼 있지 않다.
- 신규 테스트 6건은 모두 Node/브라우저가 아닌 파이썬 단위 테스트다(브라우저 대상 없음).

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| NFR1 | requirements.md NFR1 | 전체 `pytest` 통과 | 180 passed, 5 skipped, 0 failed | `pytest -q` 출력 | build-and-test | Met |
| NFR3 | requirements.md NFR3 | `ruff format`·`check` 통과 | format 0 변경, check 통과 | `ruff format --check .` / `ruff check .` | build-and-test | Met |
| NFR2 | requirements.md NFR2 | 비교·선정은 검증셋만, 테스트셋 미사용 | 노트북 "#12 판정 3종 비교" 절이 `split=="val"`만 사용, test 미참조 | `notebooks/eval.ipynb` 코드(검사) | build-and-test | Met |

- CI 실행 전 통과 의무: 이 플랜은 별도 CI Pipeline 단계를 EXECUTE로 돌리지 않으므로 해당 없음
  (express 범위에 80% 커버리지·CI 하한 없음). GitHub Actions CI는 PR 시 같은 `pytest`·`ruff`를 돌린다.

## 종합

모든 실행 명령 통과, 적용 대상(NFR1·NFR2·NFR3) 모두 Met. 빌드·테스트 준비 완료.
