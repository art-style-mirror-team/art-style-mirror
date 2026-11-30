# 근거 (Practices Discovery 재확인, #14)

이 stage는 brownfield 재실행이며, 이미 affirm된 팀 관행의 **충실한 재확인**이다.
collaborators는 off이므로 lead 단독 경로로 진행했다(spoke 리뷰 없음). 아래는
lead가 확인한 자료와 재확인 판단이다.

## 확인한 자료

### 기준선 (baseline, 그대로 재현)
- `aidlc/spaces/default/memory/team.md` — 현재 affirm된 팀 관행 다섯 절(Way of
  Working, Walking Skeleton, Testing Posture, Deployment, Code Style). 이
  substance를 `team-practices.md`에 그대로 재현했다.
- `aidlc/spaces/default/memory/project.md` — 프로젝트 특화 규칙, Tech Stack,
  Decided, 그리고 이미 affirm된(2026-11-19) `## Mandated` / `## Forbidden` 하드 제약.
- 루트 `AGENTS.md`와 `docs/plan.md` 9장 — 팀 자체의 규칙 출처.

### 근거용 reverse-engineering / 코드 스캔 산출물
- `aidlc/spaces/default/codekb/art-style-mirror/code-quality-assessment.md` —
  2026-11-30 집중 스캔. pytest 9.2.0, `tests/conftest.py`가 `model` 표시 테스트를
  건너뛰고 모델 함수를 `tests/fakes.py` 가짜로 monkeypatch. `test_smoke.py`는
  계약 형식 검사, `test_classify.py`는 동작·결정성·엣지 검증. 커버리지 측정 도구
  없음. Ruff 0.17.6(py311, line-length 100, 기본 규칙 + `I`). 배포 파이프라인 없음,
  main은 승인 1명 + CI 2개.
- `aidlc/spaces/default/codekb/art-style-mirror/technology-stack.md` — Python 3.11,
  pip + `requirements.txt`(`==` 고정), Gradio 로컬 실행(`127.0.0.1:7860`), CLIP
  모델명 `data.CLIP_MODEL_NAME` 상수 고정, 배포 없음·HF Spaces 수동(#29).
  #14는 새 라이브러리 불필요(numpy·기존 `_softmax`·`_linear_logits`로 구현).
- `architecture.md`, `code-structure.md`, `dependencies.md`, `business-overview.md`
  — Unit A·B·C·D 4분할과 모듈 독립성, 데이터 라이선스(비상업) 맥락 확인용.

### git / CI / 설정
- 기준 커밋 `57b241df822bd02c3148f0f8f395cd4d8ec7ca19` (현재 `main` 머지 상태).
  최근 머지는 모두 GitHub PR 머지 커밋(squash·rebase 아님) — 머지 커밋 관행과 일치.
- `.github/workflows/ci.yml` — PR·`main` push·수동 트리거로 `ruff (format + lint)`
  작업과 `pytest (Python 3.11)` 작업을 돌린다(Ubuntu, CPU torch 선설치).
- `pyproject.toml` — Ruff(py311, line-length 100, 기본 규칙 + `I`,
  `.claude`·`aidlc` 제외)와 pytest 설정.

## 재확인 판단

- **Way of Working**: `team.md`의 `- **Integration branch**: main`과 project.md의
  머지 커밋·이슈=브랜치=intent=PR 규칙을 그대로 유지한다. #14는 이 관행을
  바꾸지 않는다.
- **Walking Skeleton**: 1일차 스텁 + `app.py`가 이미 끝까지 도는 스켈레톤이라는
  판단을 유지한다. 검증 명령은 `pytest`.
- **Testing Posture**: `Methodology: custom`을 그대로 유지한다. 계약 형식
  검사(`test_smoke.py`)가 먼저 있고 동작 테스트는 구현과 같은 PR에서 실행한다는
  ordering은 code-quality-assessment의 실제 테스트 구성(#14가 추가할
  `_nll`·`_fit_temperature`·`_ece`·`_save_calibration` 동작 테스트를 같은 PR에
  넣어야 한다는 지적)과 일치한다. 커버리지 하한 없음, `pytest` 전체 통과가 조건이라는
  점도 유지.
- **Deployment**: 자동 배포 없음·로컬 실행·HF Spaces 수동·`git revert -m 1 <merge>`
  롤백을 그대로 유지한다. technology-stack(배포 없음)과 일치.
- **Code Style**: Ruff format+lint, `pyproject.toml` 설정, CI 검사, snake_case·대문자
  상수·타입 힌트·한국어 docstring을 그대로 유지한다. 깊게 읽은 파일이 이 관례와
  일관되고 `# noqa`가 없다는 code-quality-assessment와 일치.

## discovered-rules가 `None.`인 이유 (의도적)

- 이 focused intent(#14 온도 보정)는 사람이 **새로 선언한 하드 제약을 도입하지
  않는다**. #14의 범위는 `classify.py`에 온도 보정 함수를 추가하고 `eval.ipynb`에
  평가 섹션을 더하는 것이며, `contracts/interfaces.md`는 바꾸지 않는다(state).
- 기존 하드 제약(자기 Unit 밖 `modules/` 수정 금지, 테스트셋으로 T·w·경계값 결정
  금지, AI의 사람 응답·승인 대리 금지, `main` 직접 push·force·rebase·squash 금지,
  원본 이미지·100MB 이상 커밋 금지, 명화 화이트밸런스 금지; 그리고 pytest 통과·
  동일 CLIP 버전·RGB 512px·PR 3줄 근거·작은 커밋 mandate)은 이미 2026-11-19에
  `project.md`의 `## Mandated` / `## Forbidden`에 promote되어 있다.
- promote(`aidlc engine state practices-promote`)는 하드 제약을 append-only로
  붙인다. 따라서 여기에 같은 제약을 다시 적으면 `project.md`에 중복 항목이 생긴다.
  이를 피하기 위해 `## Mandated`와 `## Forbidden` 모두 `None.`으로 둔다.
- 결론: 기존 `team.md` / `project.md` 규칙은 그대로 유효하며, 이 재실행은 그것을
  충실히 재확인할 뿐 추가하거나 바꾸지 않는다.

## 미해결 불확실성

- `joblib`가 `requirements.txt`에 명시됐는지는 이번에 재확인하지 않았다(sklearn
  동반 설치로 동작). 이는 관행이 아니라 의존성 명시 문제로, #14 범위 밖이며 D가
  확인하는 것이 안전하다.
- 판정 로짓 소스 이원화(런타임 `predict_clip`은 중심점, #14 보정 대상은 선형
  `_linear_logits`)의 정합은 #12 판정 방식 확정과 맞물린 설계 열린 문제이며,
  관행이 아니라 요구/설계 단계에서 다룬다.
