# Requirements Analysis — Clarifying Questions

## 평가: 추가 질문 불필요

이번 요청(#12)은 수정 파일, 동작, 선정 방식, 테스트 항목, 상수까지 구체적으로 명시되어
여섯 영역(기능·비기능·사용자 시나리오·비즈니스 맥락·기술 맥락·품질) 모두에서 바로
요구사항으로 옮길 수 있을 만큼 완결적이다. 따라서 Minimal 깊이·express 범위 기준
사용자에게 물을 모호함이 없어 추가 clarifying question을 열지 않는다.

요청에서 직접 확정된 핵심 결정(요구사항 문서의 출처):

- 비교 대상: kNN(k=5, #9), 중심점(LOGIT_SCALE, #10), 로지스틱 회귀(`artifacts/linear.pkl`, C=30, #11).
- 비교 데이터: 검증셋(`split=="val"`)만. 테스트셋은 쓰지 않음(project.md Forbidden).
- 비교 기준: 화가 Top-1(중복 포함), Top-3 함께 봄. 현재 검증셋 결과 로지스틱 회귀가 최고
  (화가 Top-1 0.827 vs kNN 0.717 vs 중심점 0.629) — 실제 실행 결과는 노트북에서 재확인.
- 최종 선정: `predict_clip(emb)`을 로지스틱 회귀로 교체, `PREDICT_METHOD = "linear"` 상수 기록.
- 계약 고정: `predict_clip(emb) -> {"artists": {name: prob}, "styles": {name: prob}}`
  (`contracts/interfaces.md` 변경 불가).
- 수정 파일: `modules/classify.py`, `tests/test_classify.py`, `notebooks/eval.ipynb`,
  `requirements.txt`(joblib 고정).

열린 확인 항목(사용자 질문이 아니라 구현 중 확정):
- `joblib` 고정 버전은 현재 설치본에서 확인해 `requirements.txt`에 적는다.
- 노트북 비교 표의 수치는 검증셋 실제 실행 결과로 채운다(셀 출력은 지운 채 커밋).
