# Build and Test Summary — #14 온도 보정

## 전체 빌드 상태

- 순수 Python, 컴파일/번들 단계 없음. 의존성 설치(`pip install -r requirements.txt`) 후 `import modules.classify` 성공.
- 정적 검사(ruff format + lint) 통과.
- **빌드 준비: 완료.**

## 테스트 유형 인벤토리

| 유형 | 생성 여부 | 비고 |
|---|---|---|
| Unit | 기존(코드 생성 단계) | `tests/test_classify.py`의 #14 동작 테스트 |
| Integration | 생성(`integration-test-instructions.md`) | 파이프라인 스모크 + 보정↔판정 경계 |
| Performance | 없음 | NFR 성능 요구 없음(Standard, NFR 설계 단계 생략) |
| Security | 없음 | NFR 보안 요구 없음 |

## 커버리지 기대치

- 프로젝트·Unit 모두 커버리지 하한 없음(팀 규칙). 기준은 `pytest` 전체 통과이며 충족(217 passed, 5 skipped, 0 warnings).

## Target Verification Matrix

| Target ID | Source | Expected | Actual | Evidence | Owning Stage | Verdict |
|---|---|---|---|---|---|---|
| FR1–FR4 | requirements FR1–FR4 | 보정 4함수 동작 | 통과 | `test_classify.py` 71 passed | code-generation/build-and-test | Met |
| FR5 | requirements FR5 | `eval.ipynb` #14 구조 | 완성(공식 수치는 B 실행) | `notebooks/eval.ipynb` #14 | code-generation/담당자 | Met(구조) |
| NFR1 재현성 | requirements NFR1 | 결정적 순수 함수 | 확인 | 결정성 테스트 통과 | build-and-test | Met |
| NFR2 계약 불변 | requirements NFR2 | 계약 불변·함수 비공개 | 확인 | `git diff` 빈 출력; `test_smoke` green | build-and-test | Met |
| NFR3 데이터 분할 | requirements NFR3 | 검증셋만, 테스트셋 미개봉 | 설계상 충족 | 요구사항·노트북 검토 | build-and-test/#26 | Met(검토) |
| NFR4 테스트 | requirements NFR4 | pytest 전체 통과 | 217 passed | pytest 실행 | build-and-test | Met |
| NFR4(CI) | requirements NFR4 | CI 통과 | 계획에 CI Pipeline 없음 | — | ci-pipeline(계획 외)/PR CI | N/A (the plan runs no CI Pipeline) |
| NFR5 코드 스타일 | requirements NFR5 | Ruff 통과·타입힌트·한국어 docstring | 확인 | ruff format/check 통과 | build-and-test | Met |

- 적용 대상 전부 `Met`, CI 항목만 `N/A`. `Pending`·`Not Met`·`Unverified` 없음.

## 준비 상태 평가

- **Build-ready**: 예.
- **Test-ready**: 예(전체 스위트 green).
- **Deployment-ready**: 로컬 실행 전용(자동 배포 없음). 머지 후 PR CI(GitHub Actions)가 동일 검사를 재확인.

## 알려진 제약 / 미결 항목

- `eval.ipynb` #14 공식 NLL·ECE 수치와 `calibration.json` 저장은 담당자(B)의 실제 색인 실행으로 기록(이 단계 미실행).
- 교차 Unit 커버리지 센서가 NFR1–5를 "미커버"로 표시(NFR 설계 단계 생략으로 추적 행 미작성). 실제 충족 근거는 위 매트릭스에 기록. `cross-unit-traceability.md` 참고.
