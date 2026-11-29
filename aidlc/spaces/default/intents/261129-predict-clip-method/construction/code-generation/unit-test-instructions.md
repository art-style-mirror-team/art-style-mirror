# Unit Test Instructions — #12 `predict_clip()`

## Test framework

- pytest (이미 `requirements.txt`에 `pytest==9.2.0`로 고정). 설정은 `pyproject.toml`.
- 모델 함수(`data.embed_image`/`embed_text`)는 `tests/conftest.py`가 `tests/fakes.py`의 가짜로
  자동 교체한다. 이번 테스트는 작은 가짜 색인 + `_fit_linear` + `classify._load_linear` monkeypatch로
  돌아가므로 실제 모델을 내려받지 않는다 → `@pytest.mark.model`을 쓰지 않는다.

## 이 작업의 테스트 실행 명령 (정확히 이 범위)

변경 전(브라운필드 러너 확인)과 변경 후 모두 아래 명령으로 실행한다:

```
.venv\Scripts\python -m pytest tests/test_classify.py tests/test_smoke.py -q
```

- `tests/test_classify.py`: 이번에 추가한 `# --- #12 predict_clip` 절 포함, B 모듈 동작 테스트.
- `tests/test_smoke.py`: 인터페이스 형식 검사. 그대로 통과해야 하며 수정하지 않는다.

## Expected coverage targets

- 커버리지 수치 하한은 없다(팀 규칙: 전체 `pytest` 통과가 조건).
- 전체 스위트(`.venv\Scripts\python -m pytest`)가 초록이어야 한다(NFR1). 이 전체 실행은
  Build and Test 단계에서 확인한다.

## Mocking / stubbing

- 작은 가짜 색인은 기존 `_linear_index()`(train A·B, val C) 재사용.
- `classify._load_linear`를 monkeypatch해 `{"artist": model, "style": model}`를 돌려주게 끼운다
  (실제 `artifacts/linear.pkl`에 쓰지 않는다). `_load_linear`는 `@lru_cache`이므로 테스트에서
  `classify._load_linear.cache_clear()`로 캐시를 비운다.
- `T_clip` 평탄화 테스트는 `classify.load_calibration`을 monkeypatch해 값을 바꾼다.
- 버전 경고 테스트는 `_save_linear`로 저장한 payload의 `sklearn_version`을 다른 값으로 바꿔 쓰고
  (또는 저장 후 파일을 고쳐) 로드 시 `pytest.warns`로 경고를 확인한다.

## Test data management

- 임시 파일은 pytest `tmp_path`에 둔다. 저장소의 `artifacts/`는 건드리지 않는다.
