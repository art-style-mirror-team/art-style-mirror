## Developer Code Scan Results

집중 스캔(focused). 대상 intent는 #14 온도 보정(`temperature-calibration`, 담당 B 홍예원)이며,
작업 파일은 `modules/classify.py`와 `notebooks/eval.ipynb`다. 그래서 스캔의 초점은 판정·융합
모듈(B)과 그 맥락(계약, 색인·프로필 공급자 A·C, 테스트·사전계산 스크립트)이다. 스냅샷 경로
(`modules/`, `notebooks/`, `contracts/interfaces.md`, `scripts/`, `tests/`) 안에서만 깊게 읽었다.
기존 CodeKB 저장소 판정은 STALE이며, 이번 스캔으로 그 영역을 다시 확인했다. 프로젝트의
테스트·빌드·앱은 실행하지 않았다(파일만 읽음).

### Scan Coverage
- **Analyzed deeply**:
  - modules/classify.py (intent 1차 초점)
  - modules/data.py
  - modules/features.py
  - modules/explain.py
  - modules/__init__.py
  - notebooks/eval.ipynb (intent 1차 초점)
  - contracts/interfaces.md
  - scripts/build_index.py
  - scripts/build_profiles.py
  - scripts/find_near_duplicates.py
  - tests/test_classify.py
  - tests/conftest.py
  - tests/fakes.py
  - tests/test_smoke.py
  - tests/test_profiles.py
- **Skimmed only**:
  - app.py (import·테스트 참조로만 확인, 이번에 열지 않음)
  - tests/test_data.py, tests/test_explain.py, tests/test_features.py (A·D·C 동작 테스트, 존재만 확인하고 깊게 읽지 않음)
  - artifacts/ (스냅샷 밖. 디렉터리 목록만 참조: 실제 사전계산 파일이 존재함 — 아래 참조)
  - docs/notes/B.md (역할 노트, 이번에 열지 않음)
  - .gitignore (무시 규칙 확인용으로만 읽음)
- **Left out** (code-analysis-guide.md "What to Skip"):
  - modules/__pycache__/, scripts/__pycache__/, tests/__pycache__/ (파이썬 캐시)
  - .venv/, 빌드 산출물·`*.pyc`
  - AI-DLC 설치물: .claude/, aidlc/, .aidlc-version (프로젝트 코드 아님)

### Packages Found
- modules (package) — library — Python — 4개 Unit 함수 모듈(A data, B classify, C features, D explain) + `__init__.py`
- scripts — batch/utility — Python — 사전계산 CLI(색인 구축, 프로필 구축, 근접중복 목록)
- notebooks — analysis — Jupyter — B 평가 노트북(`eval.ipynb`)
- tests — test — Python/pytest — 계약 형식·동작 테스트, 가짜 모델, 공용 설정
- contracts — config/문서 — Markdown — 변경 불가 함수 계약
- app.py — controller — Python — Gradio 진입점(스냅샷 밖, 참조만)

### Build System
- **Type**: pip + `requirements.txt`(전부 `==` 고정). `pyproject.toml`은 도구 설정(Ruff·pytest)만. 패키지 배포 안 함.
- **Config Files**: requirements.txt, pyproject.toml, .github/workflows/ci.yml (모두 스냅샷 밖, 참조만)
- **Build Dependencies**: 내부 import 관계는 아래 "APIs/의존" 참고. 순환 없음.

### APIs Discovered
- 모듈 함수 계약 (REST/HTTP/DB API 없음) — contracts/interfaces.md — 함수 16개(A 5, B 4, C 5, D 3) + `result` dict 키 표
- B `modules/classify.py` 공개 표면 — 계약 4개(`detect_type`, `predict_clip`, `similar_works`, `fuse`) + 계약 밖 공개 보조 다수(아래)
- 내부 판정 로짓 API(B, 계약 밖, 노트북·테스트가 호출): `_knn_logits(E,k,by,eps)`, `_topk_accuracy(z,names,labels,ks)`, `_centroid_logits(E,by,scale)`, `_fit_linear(by,C)`, `_save_linear(models,path)`, `_load_linear(path)`, `_linear_logits(E,by,model)` — 세 판정 방식 모두 `(names, z)` 형태의 로짓을 돌려줘 `_topk_accuracy`로 비교 가능
- 사전계산 CLI: `scripts/build_index.py --stage {meta,embed,all}`, `scripts/build_profiles.py`, `scripts/find_near_duplicates.py`

### Frameworks & Libraries
- numpy, pandas — 배열·메타 DataFrame — 전 모듈/테스트
- scikit-learn — LogisticRegression(#11, classify.py), MiniBatchKMeans(팔레트, features.py), train_test_split(분할, data.py)
- joblib — linear.pkl 저장/로드(classify.py) **[STALE 저장소에 없던 신규 의존]**
- opencv-python-headless (cv2) — 색·선 특징, 리사이즈, 종이 자르기 — features.py, scripts
- scipy — jensenshannon(JSD) — explain.py
- matplotlib — 레이더 Figure, 한글 글꼴 — explain.py
- transformers, torch — CLIP(CLIPModel/CLIPProcessor) — data.py에서 **실제 import·사용**(`_get_clip`) **[STALE: 이전엔 "import 없음, 예정"]**
- datasets — WikiArt 로드 — scripts/build_index.py에서 함수 안 import
- PIL(Pillow) — 이미지 저장/로드 — scripts/build_index.py
- gradio — UI — app.py(스냅샷 밖)
- 버전은 technology-stack.md 참조(이번 스캔에서 requirements.txt는 다시 열지 않음).

### Test Coverage
- **Test Directories**: tests/
- **Test Frameworks**: pytest 9.2.0. `conftest.py`가 루트를 sys.path에 넣고, `@pytest.mark.model` 테스트를 기본 건너뛰며(`--run-model`/`RUN_MODEL_TESTS=1`로 실행), 나머지에서 `data.embed_image`·`embed_text`를 `tests/fakes.py`의 가짜로 monkeypatch.
- **Coverage Config**: 없음(커버리지 측정 도구·설정 없음).
- 이번에 깊게 읽은 테스트: test_classify.py(B, 27KB — #8/#9/#10/#11/#13 동작 테스트), test_smoke.py(계약 형식+전체 파이프라인), test_profiles.py(C #19), conftest.py, fakes.py. test_data/test_explain/test_features는 존재만 확인.

### Code Quality Indicators
- **Linting**: Ruff 0.17.6 (pyproject.toml: py311, line-length 100, 기본 규칙 + import 정렬 `I`). 깊게 읽은 파일에 `# noqa` 없음.
- **CI/CD**: .github/workflows/ci.yml (ruff + pytest, 스냅샷 밖·참조만).
- **Documentation**: 모든 공개 함수에 반환 형식·예외·결정성 규칙을 담은 한국어 docstring. classify.py의 판정 함수들은 Args/Returns/Raises 수준까지 상세. docstring 품질 good.

### Technical Debt Signals
- 남은 스텁(의도된 상태, `TODO(#n)`):
  - `classify.predict_clip` — `TODO(#9–#12)` 주석이 남아 있으나 실제로는 학습셋 중심점 softmax로 동작. #14에서 온도 보정, 판정 방식 확정 대상.
  - `classify.fuse` — `TODO(#15)` 가중합만 구현. 가중곱·RRF 비교 후 확정 예정.
  - `features.predict_cv` — `TODO(#20)` T=1.0 하드코딩, 피셔 점수 거르기 미구현. #14 온도 T 적용 대상(C).
- `T_cv` 소유 불일치: `DEFAULT_CALIBRATION`에 `T_cv`가 있으나 `predict_cv`(C)는 T=1.0 하드코딩. #14 범위에서 B는 `T_cv`를 쓰지 않음(상태 메모: T_cv는 C의 PR #81 머지 후 별도).
- Unit 간 import 2개: B→A(`classify`가 `from modules import data` / `from modules.data import load_index`), C→A(`features`가 `from modules.data import ARTISTS`). 팀 "Unit 독립" 결정과 코드 수준 긴장.
- `load_index()`/`load_profiles()`는 artifacts 파일이 없으면 가짜로 폴백하고 경고 로그만 남김 — 평가 수치를 가짜 색인으로 계산하지 않도록 노트북이 `meta.attrs["fake"]`를 검사(NFR2).
- 하드코딩 상수: `LOGIT_SCALE=20.0`, `NEAR_DUPLICATE=0.95`, `DEFAULT_CALIBRATION`. 비밀값·자격증명 없음.
- deep-nesting/god-file 없음. classify.py 389줄이나 함수 단위로 잘 분리됨.

## Handoff Summary
- **Intent-relevant finding**: #14(온도 보정)의 작업 지점이 명확하다. `modules/classify.py`는 현재
  `_softmax(z, T)`(62–65행)와 `load_calibration()`(56–59행, `CALIBRATION_PATH`/`DEFAULT_CALIBRATION`
  `{"T_clip":1.0,"T_cv":1.0,"w":0.8,"method":"weighted_sum"}`)을 갖고, `predict_clip`(147–157행)이
  `_softmax(..., T_clip)`으로 온도를 적용한다. 그러나 **온도 T를 고르는 함수(`_fit_temperature`),
  NLL(`_nll`), ECE(`_ece`), 보정값 병합 저장(`_save_calibration`)은 아직 없다** — 이들이 #14에서
  추가할 함수다(state의 Project Information과 일치). 판정 로짓 3종(`_knn_logits`/`_centroid_logits`/
  `_linear_logits`)은 모두 `(names, z)`를 돌려주므로, #14는 선형 로짓(`_linear_logits`,
  `artifacts/linear.pkl`) 기준으로 검증셋 NLL 최소 T를 고르는 흐름에 그대로 얹을 수 있다
  (state: "선형 로짓 기준 T_clip"). `notebooks/eval.ipynb`에는 #9/#10/#11 검증셋 평가 셀이 이미
  있고 #14 섹션(보정 전후 NLL·ECE, 중복 포함/제외, 화풍 동일 T)이 추가될 자리다. 검증셋만 사용하고
  테스트셋은 열지 않는 규칙(NFR2, project.md)이 코드·노트북 전반에 일관되게 지켜진다.
- **Risks / follow-up** (synthesis에서 반드시 보존·반영할 사실):
  - **STALE 저장소 대규모 갱신 필요**: 기존 CodeKB는 classify/data/features/scripts/eval을 대부분
    "스텁"·"미구현"·"artifacts 비어 있음"으로 적지만, 이번 스캔 기준 실제로는
    (1) `artifacts/`에 실제 사전계산 파일 존재(embeddings.npy 14MB, meta.csv, profiles.json,
    linear.pkl, near_duplicates.csv, artists_info.csv, clip_model.txt), (2) data.py의
    embed_image/embed_text/clip_keywords/load_index 실제 구현(실 CLIP + 가짜 폴백),
    (3) classify.py의 detect_type(#8 CLIP zero-shot)·similar_works(#13)·_knn_logits(#9)·
    _centroid_logits(#10)·_fit_linear/_linear_logits(#11) 실제 구현, (4) features.py의
    extract_features/predict_cv/preprocess_input/load_profiles 실제 구현, (5) scripts 3종 실제
    구현(build_index·build_profiles·find_near_duplicates; 이전 "NotImplementedError" 아님),
    (6) eval.ipynb 실제 평가 셀 존재.
  - **화가 수 23명**: `data.ARTIST_STYLE`/`ARTISTS`는 23명이다(기존 저장소의 "24명"은 틀림).
  - **신규 의존**: `classify.py`가 `joblib`, `sklearn`, `sklearn.linear_model.LogisticRegression`을
    import(linear.pkl 입출력). 기존 의존 그래프(classify→numpy,json,pathlib)에 추가해야 함.
  - **app.py·tests/test_explain.py·requirements.txt는 이번에 깊게 다시 읽지 않았다** — 기존 STALE
    저장소의 깊은 커버리지였으므로 scope 블록에서 `shallow.paths`로 내린다(prose는 보존).
  - STALE 규칙상 이번 scope 블록의 `analyzed.paths`/`analyzed.components`는 이번 실행분만 기록한다.
