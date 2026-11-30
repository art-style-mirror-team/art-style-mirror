# Test Results — #14 온도 보정

> 실제 실행 결과만 기록한다(팀 규칙). 실행: 2026-11-30, Windows, Python 3.11.9, pytest 9.2.0.

## 빌드 상태

- 컴파일/번들 단계 없음(순수 Python). `import modules.classify` 성공.
- 정적 검사: `ruff format --check .` → `29 files already formatted`; `ruff check .` → `All checks passed!`.

## 테스트 결과 (전체 스위트)

```
.venv/Scripts/python -m pytest
======================= 217 passed, 5 skipped in 28.91s =======================
```

- **Total collected**: 222
- **Passed**: 217
- **Failed**: 0
- **Skipped**: 5 (`@pytest.mark.model` — 실제 모델 로드 테스트, 기본 실행·CI에서 건너뜀)
- **Warnings**: 0 (rev4에서 격자 끝 `UserWarning` 2건을 `pytest.warns`로 흡수)
- 파일별: `test_classify.py` 71, `test_data.py`(3 skip), `test_explain.py`, `test_features.py`, `test_profiles.py`, `test_smoke.py`(2 skip) 모두 통과.

## 실패 상세

- 없음.

## 커버리지

- 커버리지 측정 없음(팀 규칙: 커버리지 하한·측정 도구를 두지 않는다). 기준은 `pytest` 전체 통과이며 충족.

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| FR1–FR4 | requirements.md FR1–FR4 | `_nll`·`_fit_temperature`·`_ece`·`_save_calibration` 동작 | 구현·통과 | `tests/test_classify.py` 71 passed | code-generation / build-and-test | Met |
| FR5 (노트북) | requirements.md FR5 | `eval.ipynb` #14 섹션 구조 완성 | 셀 구조 완성, 공식 수치는 B 실제 실행 | `notebooks/eval.ipynb` #14 셀(미실행, 아래 한계) | code-generation / 담당자 실행 | Met(구조) |
| NFR1 재현성 | requirements.md NFR1 | 순수 함수, 결정적(동률→작은 T) | 결정적 확인 | `test_fit_temperature_tie_returns_smallest_t` 등 통과 | build-and-test | Met |
| NFR2 계약 불변 | requirements.md NFR2 | `contracts/interfaces.md` 불변, 새 함수 비공개 | diff 없음, 6개 함수 모두 `_` 접두 | `git diff --stat contracts/interfaces.md`(빈 출력); `test_smoke.py` green | build-and-test | Met |
| NFR3 데이터 분할 | requirements.md NFR3 | `T_clip` 검증셋으로만, 테스트셋 미개봉 | 함수는 split 비의존; `eval.ipynb`가 val 로짓 조립; 테스트셋은 #26 전용 | 설계·요구사항 검토(FR5.5/NFR3) | build-and-test(검토) / #26(테스트셋 평가) | Met(검토 기반) |
| NFR4 테스트/검증 | requirements.md NFR4 | 동작 테스트 + `pytest` 전체 통과, `test_smoke` 통과 | 217 passed, 0 failed; `test_smoke` green | 위 pytest 실행 | build-and-test | Met |
| NFR4(CI) | requirements.md NFR4 "CI 통과" | PR에서 CI 통과 | 이 계획에 CI Pipeline 단계 없음 | — | ci-pipeline(계획 외) / 레포 `.github/workflows/ci.yml`가 PR에서 실행 | N/A (the plan runs no CI Pipeline) |
| NFR5 코드 스타일 | requirements.md NFR5 | Ruff format+lint 통과, 타입 힌트, 한국어 docstring | ruff 통과; 타입 힌트·한국어 docstring 적용 | `ruff format --check`(29 formatted), `ruff check`(All checks passed) | build-and-test | Met |

- 적용 대상 target 중 `Not Met`·`Unverified` 없음. CI 항목만 `N/A`(이 계획은 CI Pipeline을 돌리지 않음; 실제 CI는 PR에서 GitHub Actions가 실행).

## 한계

- `eval.ipynb` #14 셀은 실제 색인(로짓·라벨)이 있어야 수치가 나온다. 이 단계에서 노트북을 실행하지
   않았고, 공식 NLL·ECE 수치와 `calibration.json` 저장은 담당자(B)가 실제 색인으로 실행해 PR에 기록한다.
   참고 수치(rev1, scratchpad): T_clip=0.8, artist ECE 0.0772→0.0254.
- 커버리지 트레이스(교차 Unit) 센서가 NFR1–5를 "미커버"로 표시한다. 이는 이 워크플로가 좁은 기능이라
   NFR 설계 단계를 건너뛰어 NFR 추적 행이 작성되지 않았기 때문이다. 각 NFR의 실제 충족 여부는 위
   Target Verification Matrix에 근거와 함께 기록했다. 자세한 내용은 `cross-unit-traceability.md`.
