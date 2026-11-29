# Requirements — #12 판정 3종 비교 + `predict_clip()` 최종 방식 선정

## Intent Analysis

B(판정·융합) 모듈의 `predict_clip()`은 아직 중심점 소프트맥스 스텁(`TODO(#9–#12)`)이다.
이미 구현된 판정 3종(kNN #9, 중심점 #10, 로지스틱 회귀 #11)을 검증셋에서 비교해 가장 나은
방식을 고르고, 그 근거를 노트북 표로 남긴 뒤, `predict_clip()`을 선정 방식으로 교체하는 것이
목표다. 계약(`contracts/interfaces.md`의 반환 형식)은 고정이므로 다른 모듈·테스트의 변경 없이
B 내부 구현만 바꾼다. 검증셋 결과로는 로지스틱 회귀가 가장 높다.

## Functional Requirements

### FR1. 판정 3종 비교 (`notebooks/eval.ipynb`)
- **FR1.1** — 검증셋(`split=="val"`)으로 kNN(k=5), 중심점(LOGIT_SCALE), 로지스틱 회귀
  (`artifacts/linear.pkl`, C=30)의 화가·화풍 Top-1·Top-3 정확도를 **중복 포함/제외** 두 기준으로
  한 표에 모은다.
- **FR1.2** — 중복 목록은 `artifacts/near_duplicates.csv`가 있으면 `dtype={"id": str, "train_id": str}`로
  읽고, 없으면 #10 절과 같은 기준(코사인 ≥ 0.95)으로 계산한다.
- **FR1.3** — 첫 셀에서 저장소 루트를 `sys.path`에 넣고 `attrs["fake"]`를 확인한다. 셀 출력은
  지운 채로 커밋한다. 테스트셋은 쓰지 않는다.
- **FR1.4** — 비교 기준은 화가 Top-1(중복 포함)이며 Top-3를 함께 본다. 수치는 검증셋 실제
  실행 결과만 적는다.

### FR2. `predict_clip(emb)` 최종 방식 교체 (`modules/classify.py`)
- **FR2.1** — 스텁(중심점 × 20)과 `TODO(#9–#12)` 주석을 제거하고 로지스틱 회귀 방식으로 바꾼다.
- **FR2.2** — 입력은 한 장 `(512,)`이므로 내부에서 `(1, 512)`로 감싸 `_linear_logits(E, "artist")`,
  `_linear_logits(E, "style")`를 호출하고, 각 `z`에 `_softmax(z, T_clip)`를 적용한다.
- **FR2.3** — `T_clip`은 `load_calibration()["T_clip"]`에서 가져오고, 파일이 없으면 기본값 `1.0`
  (#14에서 확정 예정)을 쓴다.
- **FR2.4** — 이름은 `model.classes_` 그대로 쓴다(화풍은 `Post_Impressionism`처럼 원래 값). 반환
  확률은 파이썬 `float`. 반환 형식은 계약 그대로 `{"artists": {name: prob}, "styles": {name: prob}}`.
- **FR2.5** — 선정한 방식을 `PREDICT_METHOD = "linear"` 모듈 상수로 남긴다.

### FR3. 동작 테스트 (`tests/test_classify.py` 끝 `# --- #12 predict_clip` 절)
- **FR3.1** — 작은 가짜 색인으로 `_fit_linear`한 모델을 `classify._load_linear` monkeypatch로 끼워
  (실제 `artifacts/`에 쓰지 않음) ① 확률 합이 1인지 ② 학습 데이터 쪽으로 치우친 입력의 1위가
  그 이름인지 ③ `T_clip`을 키우면 1위 확률이 줄어드는지 ④ 1차원 입력을 받는지 ⑤ 반환값이
  `float`인지 검사한다.
- **FR3.2** — `_load_linear`는 저장된 `sklearn_version`이 현재 `sklearn.__version__`과 다르면
  `warnings.warn`으로 경고를 남기고, 이 경고를 검사하는 테스트를 추가한다.

### FR4. 의존성 고정 (`requirements.txt`)
- **FR4.1** — `classify.py`가 직접 `import`하므로 설치본에서 확인한 버전으로 `joblib==<버전>`을
  `requirements.txt`에 추가한다.

## Non-Functional Requirements

- **NFR1** — 변경 후 `pytest` 전체가 통과해야 한다. `tests/test_smoke.py`는 수정하지 않으며
  그대로 통과해야 한다(인터페이스 형식 검사를 약하게 고치지 않는다).
- **NFR2** — 데이터 분할 준수: 비교·선정은 검증셋으로만 하고 테스트셋은 열지 않는다
  (`#26` 최종 평가 전용).
- **NFR3** — `ruff format .`, `ruff check --fix .`가 통과해야 한다(line-length 100, import 정렬 `I`).

## Constraints

- `contracts/interfaces.md`의 `predict_clip` 함수 이름·입출력 형식은 변경 불가.
- 최종 순위는 `fuse()` 결과만 쓴다(B의 판정 코드가 순위를 따로 뒤집지 않는다).
- B Unit(`modules/classify.py`, `notebooks/eval.ipynb`) 담당 범위에서 작업한다. 테스트
  (`tests/test_classify.py`)와 `requirements.txt`의 joblib 추가는 이 변경에 직접 필요한 범위.
- 모델을 실제로 부르는 테스트는 `@pytest.mark.model`로 표시(이번 테스트는 가짜 색인·monkeypatch로
  모델 없이 돈다).

## Assumptions

- `artifacts/linear.pkl`(#11 산출물, C=30)은 이미 커밋되어 있고 검증셋으로 선정되었다.
- `_knn_logits`/`_centroid_logits`/`_linear_logits`는 동일 시그니처 `(names, z)`로 교체 가능하다.
- `load_calibration()`는 존재하며 `T_clip` 키를 포함할 수 있다(#14 전에는 파일이 없을 수 있어
  기본값 1.0로 동작).

## Out of Scope

- 온도 `T_clip` 값 자체의 확정(#14)과 가중치·등급 기준값 결정.
- `data.py`/`features.py`/`explain.py`/`app.py` 등 다른 모듈 수정.
- 테스트셋 기반 최종 평가(#26).

## Open Questions

- 없음. 구현 중 확정할 항목(joblib 버전, 노트북 표 수치)은 실제 실행으로 채운다.
