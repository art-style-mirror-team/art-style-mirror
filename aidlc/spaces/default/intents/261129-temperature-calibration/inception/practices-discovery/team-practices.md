# 팀 작업 관행 (재확인)

> 이 문서는 #14 온도 보정 intent의 practices-discovery 재실행 산출물이다.
> 기존에 affirm된 `team.md`의 다섯 절을 충실히 재확인한 것이며, 새로운
> 재설계가 아니다. 근거와 재확인 판단은 `evidence.md`에 적는다.

## Way of Working

- **Integration branch**: main
- 팀 규칙의 기준은 루트 `AGENTS.md`와 `docs/plan.md` 9장이며, AI-DLC 사용법은
  `docs/aidlc-guide.md`를 따른다.
- 이슈 하나 = 브랜치 하나(`feat/<이슈번호>-<내용>`, 버그는 `fix/...`) = intent 하나 = PR 하나.
- `main`에는 GitHub PR과 리뷰 1명 승인을 거쳐 **머지 커밋**으로만 합친다.
  squash 머지와 rebase 머지는 쓰지 않는다. 개별 커밋과 머지 기록이 모두 남아야
  한다(plan.md 9.2).
- `main`에 직접 push하지 않고 `--force` push나 공유 기록 rebase도 하지 않는다.
- Construction은 지금 체크아웃한 이슈 브랜치에서 진행한다. 별도 worktree·Bolt
  브랜치를 만들지 않는다. 불가피하게 만들면 squash하지 않고 머지 커밋으로 이슈
  브랜치에 합친다.
- 팀 Unit claim(`--claim`, `unit share/publish/pin/land`)과 Operation 단계는 쓰지 않는다.
- 커밋은 작게, 단계별로 나눈다. 기능 하나를 한 번에 몰아 커밋하지 않는다.

## Walking Skeleton

- 1일차 스텁(`modules/` 4개 파일의 `TODO(#n)`)과 `app.py`가 이미 walking
  skeleton이다. 입력 이미지 → 전처리 → CLIP·OpenCV 두 관점 → `fuse()` →
  신뢰 등급 → 결과 카드까지 파이프라인이 끝까지 돈다.
- 각 스텁은 그 이슈 담당자만 실제 구현으로 바꾼다. 스텁 상태는 의도된 것이다.
- 검증 명령: `pytest` (Windows: `.venv\Scripts\python -m pytest`).
  `tests/test_smoke.py`가 전체 파이프라인과 `contracts/interfaces.md`의 반환
  형식을 검사한다.

## Testing Posture

- **Methodology**: custom
- **Methodology evidence**: 계약 형식 검사(`tests/test_smoke.py`)는 1일차 스텁과
  함께 먼저 존재했고, 각 이슈의 동작 테스트는 구현과 함께 같은 PR에서 작성·실행한다.
  (관행 인터뷰 Q1에서 "계약 검사가 먼저, 동작 테스트는 구현과 함께"를 골랐다.)
- **Ordering**: `tests/test_smoke.py`의 계약 형식 검사는 구현보다 먼저 존재하며
  실제 구현으로 바꿔도 그대로 통과해야 하고, 각 이슈의 동작 테스트는 그 이슈의
  구현과 함께 작성해 같은 PR에서 실행한다.
- 커버리지 하한은 없다. `pytest` 전체 통과가 머지 조건이다. 커버리지 측정
  도구·설정은 두지 않는다.
- 모든 변경은 `pytest` 전체 통과를 확인한 뒤 올린다. GitHub Actions
  CI(`.github/workflows/ci.yml`)가 PR마다 같은 검사를 돌린다.
- `tests/test_smoke.py`는 인터페이스 형식 검사다. 통과시키려고 검사를 약하게
  고치지 않는다.
- 실제 모델을 내려받거나 불러오는 테스트는 `@pytest.mark.model`로 표시한다.
  기본 실행과 CI는 이를 건너뛰고 모델 함수를 `tests/fakes.py`의 가짜로 바꿔
  끼운다(`pytest --run-model`으로 실제 실행). 모델 함수는 다른 모듈에서
  `data.embed_image(...)`처럼 모듈을 통해 부르고, 새 모델 함수에는
  `tests/fakes.py`의 `FAKES`에 가짜를 추가한다.
- 정확도·ECE 같은 평가 수치는 검증셋으로 계산하고 실제 실행 결과만 기록한다.
  테스트셋은 #26 최종 평가에서 한 번만 연다.

## Deployment

- 자동 배포는 없다. 로컬 실행(`python app.py`, `http://127.0.0.1:7860`)만 한다.
- Hugging Face Spaces 배포(#29)는 선택이며, 하게 되면 수동으로 올린다.
- 롤백은 머지 커밋을 `git revert -m 1 <merge>`로 되돌리는 새 PR로 한다.

## Code Style

- 포매팅과 린트는 Ruff로 하고 CI에서 실행한다. Ruff 설정은 `pyproject.toml`에
  있다(target py311, line-length 100, 기본 규칙 + import 정렬 `I`,
  `.claude`·`aidlc` 제외).
- 코드를 쓴 뒤 `ruff format .`과 `ruff check --fix .`를 실행한다. CI의
  `ruff (format + lint)` 검사가 통과해야 머지한다.
- Ruff 설정과 CI 변경은 D의 PR로 도입한다. 코드 관례는 snake_case, 대문자 상수,
  타입 힌트, 한국어 docstring을 따른다. `# noqa`로 규칙을 피하려면 PR에 이유를 적는다.
