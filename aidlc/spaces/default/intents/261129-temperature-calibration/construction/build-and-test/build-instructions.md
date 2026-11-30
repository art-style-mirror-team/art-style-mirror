# Build Instructions — #14 온도 보정

> 순수 Python 프로젝트(컴파일/번들 단계 없음). "빌드"는 의존성 설치 + import 가능 확인이다.

## 의존성 설치

```bash
py -3.11 -m venv .venv          # Windows (최초 1회). macOS/Linux: python3.11 -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

- 버전은 `requirements.txt`에 고정되어 있다. #14는 새 의존성을 추가하지 않는다(numpy + stdlib만 사용).

## 환경 설정

- 환경 변수·외부 서비스 없음. 로컬 실행만 한다.
- 모델(CLIP 등)은 이 Unit의 테스트에 필요 없다(순수 수치 함수). 모델을 내려받는 테스트는 `@pytest.mark.model`로 표시되어 기본 실행에서 건너뛴다.

## 빌드 검증(컴파일 대체)

```bash
.venv/Scripts/python -c "import modules.classify"   # import 오류 없음 확인
```

## 정적 검사 (CI와 동일)

```bash
.venv/Scripts/python -m ruff format --check .
.venv/Scripts/python -m ruff check .
```

- 설정: `pyproject.toml`(target py311, line-length 100, 규칙 + import 정렬 `I`).

## 흔한 문제

- `ModuleNotFoundError`: `.venv` 활성화 여부와 `pip install -r requirements.txt` 실행을 확인한다.
- Windows에서 pytest 경로는 cmd `\`, git bash `/` 모두 동작한다(`.venv\Scripts\python` / `.venv/Scripts/python`).
