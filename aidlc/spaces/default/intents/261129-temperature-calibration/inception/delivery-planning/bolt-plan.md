# Bolt Plan — #14 온도 보정

작업 단위가 하나(U1)뿐이라 빌드 묶음(Bolt — 한 번의 빌드 패스로 실행되고 끝에 돌아가는 결과를
내는 작업 조각)도 하나다. 경제적 순서를 정할 자유도가 없다(단일 Unit).

## Bolt B1 — u1-temperature-calibration

- **포함 Unit**: U1 `u1-temperature-calibration` (B 판정·융합).
- **Walking skeleton 표시**: 해당 없음. 1일차 스텁 + `app.py`가 이미 끝까지 도는 스켈레톤이며,
  #14는 그 안의 보정 로직을 실제 구현으로 바꾸는 것이다(스켈레톤 재구성이 아님).
- **Definition of Done**:
  - `modules/classify.py`에 `_nll`, `_fit_temperature`, `_ece`, `_save_calibration` 구현.
  - `notebooks/eval.ipynb`에 #14 섹션(보정 전후 NLL·ECE, 중복 포함/제외, 화풍 동일 T) 추가.
  - `tests/test_classify.py`에 동작 테스트 추가, `pytest` 전체 통과(`tests/test_smoke.py` 포함).
  - `contracts/interfaces.md` 불변.
- **Confidence hypothesis**: 검증셋에서 보정 후 NLL·ECE가 보정 전(T=1)보다 낮아진다(온도
  스케일링이 선형 분류기 확률의 과신을 실제로 줄인다).
- **Expected demo**: `eval.ipynb` #14 섹션 실행 결과 표(보정 전/후 NLL·ECE, 중복 포함/제외)와
  갱신된 `artifacts/calibration.json`의 `T_clip`.
