# Unit Test Instructions — U1 u1-temperature-calibration (#14 온도 보정)

## Test framework & setup

- 프레임워크: `pytest` 9.2.0 (`.venv`에 설치됨). 추가 설치 없음.
- `tests/test_classify.py`(기존 파일)에 #14 보정 함수 동작 테스트를 추가한다.
- 모델 함수는 쓰지 않는다(순수 수치 함수). `@pytest.mark.model` 불필요. `tests/fakes.py` 변경 없음.

## 이 Unit의 테스트 실행 명령 (Unit 범위)

```
.venv/Scripts/python -m pytest tests/test_classify.py
```

- Unit 범위로 한정한다(프로젝트 전체 `pytest` 아님). Build and Test가 전체 스위트를 따로 돌린다.
- 이 명령은 첫 테스트 작성 전에도 실행 가능하다(러너 준비 완료, pytest 9.2.0 확인).

## 테스트 범위 (Standard: 컴포넌트당 5–8, 총 ~15)

- `_nll`: T=1 손계산 일치, 미지 라벨 처리, `n==0` → `ValueError`, **`T<=0`·비유한 → `ValueError`**(rev2).
- `_fit_temperature`: 반환이 `[0.5, 5.0]` 격자 안, 과신 입력에서 최소 NLL, **동률 입력에서 0.5(경고 허용)**,
  **과신 입력이 5.0에 걸리면 `pytest.warns`로 경고 확인**(rev2).
  **rev4: `returns_grid_minimum_in_range`·`softens_overconfident_logits`의 `_fit_temperature` 호출도 `pytest.warns(UserWarning, match="가장자리")`로 감싸 격자 끝 경고가 pytest 요약에 새지 않게 한다(warnings 0건). 단언은 그대로.**
- `_ece`: 완전 보정 가짜확률 ECE≈0, `conf==1.0` 마지막 구간, 구간 count 합=n, `n==0` → `ValueError`,
  **`T<=0`·비유한 → `ValueError`**(rev2).
- `_save_calibration`: 기존 키(w·method) 보존하며 `T_clip` 갱신, 파일 없을 때 생성, 손상 JSON → 예외,
  **`T_clip<=0`·비유한 → `ValueError`(쓰기 전)**, **저장 파일 끝 줄바꿈 확인**(rev2).

범위 끝(T=0.5/5.0) 경고가 나는 모든 테스트는 `pytest.warns(UserWarning, match="가장자리")`로 경고를 잡아 pytest 요약에 새지 않게 한다(동률·과신·격자최소 입력 포함). rev4 기준 전체 `pytest` 요약 warnings 0건이 목표다.

## Mocking / 테스트 데이터

- `_save_calibration` 테스트는 `tmp_path`로 경로를 주입(또는 `CALIBRATION_PATH`를 monkeypatch)해 실제
  `artifacts/calibration.json`을 건드리지 않는다.
- 로짓·라벨은 작은 합성 배열로 만든다(모델 로드 없음).

## Expected coverage targets

- 커버리지 하한 없음(팀 규칙). 커버리지 측정 도구·설정을 두지 않는다. `pytest` 전체 통과가 머지 조건이며
  Build and Test가 조립된 전체 스위트에서 이를 확인한다.
