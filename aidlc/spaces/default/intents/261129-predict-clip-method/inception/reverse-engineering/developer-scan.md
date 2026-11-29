## Developer Code Scan Results

집중 스캔(focused), 깊이 Minimal. 이번 intent(#12 `predict_clip()` 최종 판정 방식 선정)의 핵심 영역인 `modules/classify.py`를 중심으로 `modules/`·`tests/`·`contracts/`·`requirements.txt`를 깊게 읽었다. 기존 저장소는 STALE(마지막 전체 스캔 2026-11-19, D 영역 집중 스캔 2026-11-27)이라 A·B·C 모듈을 대부분 "1일차 스텁"으로 적고 있으나, 실제 코드는 그보다 크게 진행돼 있다. 테스트·빌드·앱은 실행하지 않았다.

### Scan Coverage

- **Analyzed deeply**:
  - modules/classify.py
  - modules/data.py
  - modules/features.py
  - modules/explain.py
  - modules/__init__.py
  - tests/conftest.py
  - tests/fakes.py
  - tests/test_classify.py
  - tests/test_data.py
  - tests/test_features.py
  - tests/test_profiles.py
  - tests/test_smoke.py
  - tests/test_explain.py
  - contracts/interfaces.md
  - requirements.txt
- **Skimmed only**:
  - app.py (스냅샷 깊은 범위 밖, 저장소 루트. result dict 소비자로서 흐름만 확인)
  - scripts/ (build_index.py #4, build_profiles.py #19 — test_profiles.py가 build_profiles의 `_resize_long_side`·`build_profiles`·`compute_profiles`를 import하므로 build_profiles는 구현됨)
  - notebooks/eval.ipynb (#12·#14·#15 평가 계획)
  - docs/plan.md, docs/notes/D.md, README.md, pyproject.toml, LICENSE
- **Left out** ("What to Skip"):
  - .venv/ (의존성)
  - __pycache__/, .pytest_cache/, .ruff_cache/ (캐시)
  - .claude/, aidlc/, .aidlc-version (AI-DLC 설치물)
  - .git/, .github/ 는 이번 깊은 범위 밖(2026-11-26 기준 그대로로 둠)

### Packages Found

- art-style-mirror — 로컬 애플리케이션(배포 패키지 아님) — Python 3.11 — 이미지 → 닮은 화가·화풍 Top 3 + 색·선 설명 Gradio 앱
- modules — 소스 패키지 — Python — A `data.py`, B `classify.py`, C `features.py`, D `explain.py` 네 Unit
- tests — 테스트 패키지 — Python — pytest 계약 형식 검사 + 동작 테스트

### Build System

- **Type**: pip + `requirements.txt`(`==` 고정). `pyproject.toml`은 Ruff·pytest 도구 설정만(패키지 배포 안 함). lock 파일 없음
- **Config Files**: requirements.txt, pyproject.toml, .github/workflows/ci.yml(이번엔 열지 않음)
- **Build Dependencies**: 패키지 간 빌드 의존 없음(단일 앱). 런타임 import 의존은 아래 "Dependencies" 참고

### APIs Discovered

- 모듈 함수 계약 — contracts/interfaces.md — 16개 함수(A 5, B 4, C 5, D 3 + result 키 표). HTTP/REST/DB API 없음
- result dict — app.analyze() → explain.render_card() — 12개 키
- Gradio UI — app.py — 이벤트 1개(button.click → run)
- 파일 계약 — artifacts/ — embeddings.npy, meta.csv, profiles.json, calibration.json, linear.pkl

### Frameworks & Libraries

- numpy — 2.4.6 — 배열·임베딩·확률
- pandas — 3.1.1 — 색인 meta DataFrame
- scipy — 1.17.1 — jensenshannon(JSD)
- scikit-learn — 1.9.1 — LogisticRegression(#11 선형 판정), MiniBatchKMeans(팔레트), train_test_split(#3 분할)
- matplotlib — 3.11.2 — 레이더 Figure, 한글 글꼴
- opencv-python-headless — 5.1.0.95 — 전처리·색·선 특징
- torch — 2.15.0 — CLIP 실행(data.py에서 지연 import, 실제 사용 중)
- transformers — 5.23.0 — CLIPModel/CLIPProcessor(data._get_clip)
- datasets — 5.2.0 — WikiArt 로드(scripts, 예정)
- gradio — 6.32.0 — 웹 UI(app.py)
- pytest — 9.2.0 — 테스트
- ruff — 0.17.6 — 포매터·린터

### Test Coverage

- **Test Directories**: tests/
- **Test Frameworks**: pytest 9.2.0. `@pytest.mark.model` 마커로 실제 CLIP 테스트를 기본 건너뜀. `tests/conftest.py`가 model 표시 없는 테스트에서 `data.embed_image`·`embed_text`를 `tests/fakes.py`의 가짜로 교체. `--run-model`/`RUN_MODEL_TESTS=1`로 실제 실행
- **Coverage Config**: 없음(측정 도구·설정 없음)

### Code Quality Indicators

- **Linting**: Ruff 0.17.6, `pyproject.toml`(py311, line-length 100, 기본 규칙 + import 정렬 `I`). 깊게 읽은 파일에 `# noqa`는 `tests/test_data.py:109`(BLE001, 사유 주석 있음) 한 곳뿐
- **CI/CD**: `.github/workflows/ci.yml`(ruff + pytest, Python 3.11) — 이번엔 열지 않음
- **Documentation**: README.md(실행법·데이터 출처), docs/plan.md, docs/notes/D.md, contracts/interfaces.md. 모든 공개 함수에 한국어 docstring과 반환 형식. classify.py의 판정 함수들은 FR 번호까지 docstring에 적음

### Technical Debt Signals

- `predict_clip()`(classify.py:147)은 아직 스텁(`TODO(#9–#12)`): 학습셋 중심점 softmax. 실제 판정 방식(#9 kNN / #10 centroid / #11 linear) 중 하나를 고르는 것이 이번 intent #12
- `fuse()`(classify.py:195)도 스텁(`TODO(#15)`): 가중합만
- `predict_cv()`(features.py:346)의 `T = 1.0` 하드코딩 + 피셔 점수 거르기 미구현(`TODO(#20)`)
- `scripts/build_index.py`(#4) 미구현 가능성(훑어보기만). `artifacts/`는 비어 있어 `load_index()`가 가짜 인덱스 폴백 사용(평가·보고 금지 경고 로그)
- B→A, C→A import 의존 2개(dependencies.md). "Unit은 서로 의존하지 않는다"는 팀 결정과 코드 수준에서 어긋남
- `calibration.json`의 `T_cv`를 C `predict_cv`가 읽지 않고 `T=1.0` 하드코딩(소유 불일치)

## Handoff Summary

- **Intent-relevant finding**: 이번 intent #12는 `predict_clip()`의 최종 판정 방식을 고르는 작업이고, 그 후보 세 가지가 이미 `modules/classify.py`에 구현돼 있다 — `_knn_logits()`(#9, classify.py:206, kNN 가중 투표 `z = log(투표 + eps)`), `_centroid_logits()`(#10, classify.py:90, 학습셋 중심점 코사인 × scale), `_linear_logits()`+`_fit_linear`/`_save_linear`/`_load_linear`(#11, classify.py:311-388, 로지스틱 회귀 `decision_function`). 세 함수 모두 `(names, z)`를 돌려주며 `z.shape == (n, 이름 수)`로 **서명이 동일해 상호 교체 가능**하고, 평가기 `_topk_accuracy()`(classify.py:262)가 공통으로 Top-k 정확도를 센다. 반면 `predict_clip()`(classify.py:147) 자체는 아직 이 중 어느 것도 쓰지 않고 중심점 softmax 스텁이다. #11 선형 분류기 산출물 `artifacts/linear.pkl`은 이미 커밋됨(git log `ba59a4a`). 판정 방식·온도 T·가중치는 검증셋으로만 정한다(project.md Forbidden). 최종 선정은 `notebooks/eval.ipynb`(#12)에서 검증셋 Top-k로 비교해 정한 뒤 `predict_clip()` 본문을 그 로짓 함수 + softmax(`T_clip`)로 바꾸는 흐름이다.
- **Risks / follow-up**:
  - 기존 CodeKB 저장소가 크게 STALE하다. A·B·C 모듈을 "스텁"으로 적고 있으나 실제로는 `data.py`(실제 CLIP·분할·키워드), `features.py`(실제 OpenCV 전처리·특징), `classify.py`(detect_type 실제 CLIP zero-shot, #9·#10·#11·#13 구현), `explain.py`(#22 해석 문장 9칸표·조사 처리 완료)로 대부분 구현됨. 이번 집중 스캔이 다시 확인한 영역(`modules/`, `tests/`, `contracts/`, `requirements.txt`)만 갱신하고, 그 밖(app.py UI 세부, scripts, .github)은 이전 서술을 보존했다.
  - `ARTISTS`가 23명이다(저장소 서술의 "24명"은 옛 값). `data.ARTIST_STYLE` 23개.
  - `detect_type()`는 이제 `emb[:3]` argmax 스텁이 아니라 `TYPE_PROMPTS` 영어 프롬프트 앙상블 기반 CLIP zero-shot 실제 구현(PR #56 이후). `clip_keywords()`도 옛 무작위 `KEYWORDS`가 아니라 `KEYWORD_PAIRS` 축 투영 방식(#7).
  - 새 모델 함수(`data.embed_images`, `embed_image`, `embed_text`)가 실제 CLIP을 쓰므로 모델 비사용 테스트에서 반드시 모듈 경유 호출 + `tests/fakes.py` 가짜가 유지돼야 한다. 이번 판정 방식 선정 PR에서 `predict_clip`을 바꿀 때 새 모델 함수를 추가하면 `FAKES`에도 가짜를 더해야 한다(AGENTS.md).
  - `contracts/interfaces.md`는 변경 불가. `predict_clip(emb) -> dict` 서명·반환 형식을 지키는 한 내부 판정 방식만 바꾸면 된다.
