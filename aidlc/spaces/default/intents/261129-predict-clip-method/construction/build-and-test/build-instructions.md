# Build Instructions — #12

## Dependency installation

```
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt`에 `joblib==1.6.0`이 이번에 추가됐다(`classify.py`가 직접 import). 이미 venv가
있으면 `pip install -r requirements.txt`로 반영한다.

## Environment setup

- 별도 환경 변수·로컬 서비스 없음. 테스트는 모델 함수를 `tests/fakes.py`의 가짜로 바꿔 끼우므로
  CLIP/모델을 내려받지 않는다(`conftest.py`가 `HF_HUB_OFFLINE`·`TRANSFORMERS_OFFLINE`를 설정).

## Build commands

- 파이썬 프로젝트라 컴파일/번들 단계는 없다.

## Build verification

```
.venv\Scripts\ruff format --check .
.venv\Scripts\ruff check .
```

## Troubleshooting

- `import joblib` 실패 시: `pip install -r requirements.txt`로 `joblib==1.6.0` 설치 확인.
- 실제 모델까지 돌리려면 `pytest --run-model`(기본 실행·CI는 `@pytest.mark.model`을 건너뜀).
