# User Stories — 필요성 평가 (#14 온도 보정)

## Decision: Skip

## Rationale

#14는 CLIP 분류기 확률의 **온도 보정**이라는 내부 모델 품질 작업이다. 구체적으로
`modules/classify.py`에 비공개 수치 함수(`_nll`, `_fit_temperature`, `_ece`,
`_save_calibration`)를 추가하고, `notebooks/eval.ipynb`에 보정 전후 NLL·ECE를
비교하는 평가 섹션을 더한다.

- **새 사용자 대면 기능 없음**: 앱 화면·입력·워크플로에 변화가 없다. 최종 뷰어는
  기존과 같은 결과 카드를 보되 확률이 더 신뢰할 수 있게 될 뿐이다.
- **새 페르소나 없음**: 기존 평가자(B 담당, 홍예원)와 최종 뷰어 외에 새 사용자가 없다.
- **성격**: 개발자 도구/평가 노트북 + 내부 분류 품질 개선. 스토리로 쪼갤 사용자 가치
  흐름이 따로 없다.

따라서 이 스테이지의 Skip 기준(순수 내부 개선 / 개발자 도구, 사용자 대면 기능 아님)에
해당한다.

## Factors considered

- 프로젝트 유형: 기존 코드(brownfield)의 단일 모듈(B) 내부 기능 추가.
- 사용자 대면 범위: 없음(UI·워크플로 불변).
- 복잡도 신호: 수치 알고리즘(온도 스케일링·NLL·ECE)은 있으나 사용자 상호작용이 아니라
  모델 내부 로직이다.

## Alternative coverage

요구사항(`requirements-analysis/requirements.md`)의 FR1~FR5 + NFR1~NFR5와
`traceability.json`이 이 작업을 완전히 추적한다. 수용 기준(AC)이 각 FR에 Given/When/Then로
붙어 있어 사용자 스토리 없이도 테스트 가능하다. 설계는 Domain/Contract/Functional
Design에서 이어서 구체화한다.
