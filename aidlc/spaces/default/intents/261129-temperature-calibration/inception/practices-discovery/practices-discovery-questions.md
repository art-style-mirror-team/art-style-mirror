# Practices Discovery — Interview

브라운필드 재실행. 팀 관행은 이미 `memory/team.md`·`project.md`에 확정되어 있으므로, 아래는 현재 기록된 내용을 그대로 다시 확인하는 질문입니다. #14는 새 관행을 도입하지 않습니다.

## Q1. 현재 팀 관행 5개 영역 재확인

지금 기록된 관행은 다음과 같습니다. 그대로 유지할지, 바꿀 부분이 있는지 확인해 주세요.

- **일하는 방식(Way of Working)**: 통합 브랜치 `main`. 이슈 1개 = 브랜치 1개(`feat/<번호>-<내용>`) = intent 1개 = PR 1개. `main`에는 PR + 리뷰 1명 승인 후 **머지 커밋**으로만(squash·rebase 금지).
- **워킹 스켈레톤(Walking Skeleton)**: 1일차 스텁 + `app.py`가 이미 끝까지 도는 스켈레톤. 검증 명령은 `pytest`.
- **테스트 자세(Testing Posture)**: Methodology `custom` — 계약 형식 검사(`tests/test_smoke.py`)는 먼저 있고 그대로 통과, 각 이슈의 동작 테스트는 구현과 함께 같은 PR에서 실행. 커버리지 하한 없음, pytest 전체 통과가 조건. 실제 모델 테스트는 `@pytest.mark.model`.
- **배포(Deployment)**: 자동 배포 없음. 로컬 실행(`python app.py`, 127.0.0.1:7860)만. HF Spaces(#29)는 수동. 롤백은 `git revert -m 1 <merge>`.
- **코드 스타일(Code Style)**: Ruff format + lint(`pyproject.toml`, py311, line-length 100, import 정렬 `I`), CI 검사 통과 필수. snake_case, 대문자 상수, 타입 힌트, 한국어 docstring.

- A. 다섯 영역 모두 그대로 유지
- B. 일부 바꾸고 싶다(어느 영역을 어떻게 바꿀지 알려주세요)
- X. Other (please specify)

[Answer]: A. 다섯 영역 모두 그대로 유지
