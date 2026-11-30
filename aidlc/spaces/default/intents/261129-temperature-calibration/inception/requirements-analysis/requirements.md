# Requirements — #14 온도 보정 (Temperature Calibration)

> 담당: B 판정·융합 (홍예원), 파일: `modules/classify.py`, `notebooks/eval.ipynb`.
> 출처: 프로젝트 요청(project-description), `docs/plan.md` 9.5, GitHub 이슈 #14,
> 코드 지식 베이스(`codekb/art-style-mirror/`), `contracts/interfaces.md`.

## Intent analysis (목표)

CLIP 관점 분류기(선형 로지스틱 회귀)의 소프트맥스 확률이 실제 정확도와 어긋나는
과신/과소 문제를 **온도 스케일링**으로 보정한다. 검증셋에서 NLL을 최소화하는 단일
온도 `T_clip`를 찾아 `calibration.json`에 저장하고, 보정 전후의 품질(NLL·ECE)을
`eval.ipynb`에서 수치로 비교·기록한다. 목표는 **더 신뢰할 수 있는 확률**이며, 최종
순위를 바꾸는 것이 아니다(순위는 `fuse()` 담당).

## Functional requirements

### FR1. `_nll` — 검증셋 음의 로그우도
- **FR1.1** `classify.py`에 `_nll(z, labels, T)`를 추가한다. 로짓 `z` `(n, 이름 수)`와
  정답 이름 목록 `labels`(길이 n), 온도 `T`를 받아, `_softmax(z_i / T)`의 정답 클래스
  확률에 대한 평균 음의 로그우도(float)를 돌려준다.
- **FR1.2** 이름↔열 대응은 기존 로짓 함수(`_linear_logits`)가 주는 `names`를 쓴다.
  `labels[i]`가 `names`에 없으면 오답으로 처리하되 수치가 발산하지 않도록 한다
  (확률에 바닥값 `eps`를 둬 `log(0)` 방지).
- **AC(FR1)**: Given 검증셋 로짓·라벨, When `T=1`로 `_nll`을 부르면, Then 손으로 계산한
  평균 NLL과 일치한다(부동소수 허용오차 내). T가 커질수록 과신이 완화돼 NLL이 바뀐다.

### FR2. `_fit_temperature` — 검증셋 NLL 최소 온도 탐색
- **FR2.1** `_fit_temperature(z, labels, ...)`를 추가한다. 온도 후보를 `0.5`부터 `5.0`까지
  `0.05` 간격(경계 포함)으로 훑어, `_nll(z, labels, T)`가 최소가 되는 `T`를 돌려준다.
- **FR2.2** 탐색은 결정적이다. NLL 동률이면 더 작은 `T`를 고른다(경계·간격은 부동소수
  오차에 강하게 생성한다, 예: 정수 인덱스 × 0.05 + 0.5).
- **FR2.3** 반환값은 최소 NLL을 주는 온도 `T`(float). (보정 전후 비교에 필요한 NLL은
  호출부가 `_nll`로 따로 구한다.)
- **AC(FR2)**: Given 과신된 검증셋 로짓, When `_fit_temperature`를 부르면, Then 반환 T는
  `[0.5, 5.0]` 범위이고 그 T의 NLL이 후보 격자 중 최소다.

### FR3. `_ece` — 기대 보정 오차(10구간, 구간별 값)
- **FR3.1** `_ece(z, labels, T, n_bins=10)`(또는 확률을 받는 동등한 형태)를 추가한다.
  예측 최대확률(신뢰도)을 `[0, 1]` 균등 10구간으로 비닝해 ECE를 계산한다.
- **FR3.2** 반환은 **전체 ECE(float)** 와 **구간별 상세** 목록을 함께 준다. 구간별 상세는
  각 구간의 (경계, 평균 신뢰도, 실제 정확도, 샘플 수)를 담는다(팀 결정 Q2-A).
- **FR3.3** 빈 구간(샘플 0)은 ECE 가중합에서 0 기여로 처리하고 구간별 상세에는 샘플 수 0으로 남긴다.
- **AC(FR3)**: Given 완전 보정된 가짜 확률, When `_ece`를 부르면, Then 전체 ECE가 0에
  가깝고 구간별 (평균 신뢰도 ≈ 정확도)이다. 구간 수는 10, 샘플 수 합 = n.

### FR4. `_save_calibration` — 넘긴 키만 병합 저장
- **FR4.1** `_save_calibration(...)`를 추가한다. 기존 `calibration.json`(= `CALIBRATION_PATH`)을
  읽어(없으면 빈 dict에서 시작), **호출 때 넘긴 키만** 덮어쓰고 나머지 기존 키는 보존해 저장한다.
- **FR4.2** `DEFAULT_CALIBRATION`을 파일에 그대로 쓰지 않는다. 기본값은 `load_calibration()`가
  읽기 시점에 채운다(기존 동작 유지). `_save_calibration`은 파일에 실제로 있던 내용 + 넘긴 키만 쓴다.
- **FR4.3** 상위 폴더가 없으면 만들고, JSON은 UTF-8로 쓴다.
- **AC(FR4)**: Given `{"w": 0.8, "method": "x"}`가 든 파일, When `_save_calibration(T_clip=1.7)`,
  Then 파일은 `{"w":0.8,"method":"x","T_clip":1.7}`가 된다(기존 키 보존, 넘긴 키만 갱신).

### FR5. `eval.ipynb` #14 섹션 — 보정 전후 비교
- **FR5.1** `eval.ipynb`에 #14 섹션을 추가한다. **선형 로짓 기준** 검증셋에서 `_fit_temperature`로
  화가(artist)·화풍(style) 각각의 최적 T를 구해 비교하고, 최종 저장 `T_clip`은 **화가 기준**으로
  정한다. 같은 `T_clip`을 화풍에도 적용한다(화풍 동일 T, 팀 결정 Q1-C).
- **FR5.5 (R-01)** `T_clip`을 **맞추는** 집합은 **중복 포함 검증셋 전체(현재 1,035장)**다. 재분할하지
  않고 #12에서 C가 고른 집합과 같은 집합을 쓴다(팀 결정 #3). 이렇게 구한 `T_clip`을 `calibration.json`에
  저장하고, `predict_clip`에 반영한다. 중복 제외본은 T를 **다시 맞추지 않고** 평가 표에만 쓴다(FR5.3).
- **FR5.2** 보정 전(`T=1`)과 후(`T=T_clip`)의 **NLL·ECE**를 화가·화풍 각각 표로 보여준다.
- **FR5.6 (R-04)** 표의 "보정 후" 수치는 T를 맞춘 **같은 검증셋 기준(in-sample)**이라 낙관적일 수
  있다. 이 한계를 표/주석에 한 줄 적는다. 일반화 성능(테스트셋) 확인은 #26 최종 평가에서 한 번만 한다.
- **FR5.3** 지표를 **중복 포함/제외** 두 경우로 보여준다. 중복 제외본은 FR5.5의 `T_clip`(중복 포함
  전체로 맞춘 값)을 **그대로** 써서 평가만 다시 한다. 제외 기준(팀 결정 Q3):
  `artifacts/near_duplicates.csv`의 검증셋 id(현재 파일 기준 26장)를 제외한다. `pd.read_csv(..., dtype={"id": str, "train_id": str})`로
  읽고, 파일이 없으면 #9~#12 섹션과 같이 검증↔학습 코사인 `0.95`(`NEAR_DUPLICATE`) 이상을 직접 계산해 제외한다.
- **FR5.4** 정한 `T_clip`을 `_save_calibration`으로 `calibration.json`에 저장한다(넘긴 키만 병합).
- **AC(FR5)**: Given 검증셋, When #14 섹션을 끝까지 실행하면, Then 보정 후 NLL·ECE가 표로
  남고(중복 포함/제외 각각), `calibration.json`의 `T_clip`이 갱신되며 다른 키는 유지된다.

## Non-functional requirements

- **NFR1 (재현성)**: `_nll`·`_fit_temperature`·`_ece`는 순수 함수로, 같은 입력에 같은 값을
  돌려준다. 격자·동률 처리는 결정적이다.
- **NFR2 (계약 불변)**: `contracts/interfaces.md`의 함수 이름·입출력은 바꾸지 않는다. 새 함수는
  모두 비공개(`_` 접두)이며 계약 함수(`predict_clip` 등)의 시그니처를 건드리지 않는다.
- **NFR3 (데이터 분할)**: `T_clip`은 **검증셋으로만** 정한다. 테스트셋은 열지 않는다(#26 전용).
- **NFR4 (테스트/검증)**: 동작 테스트를 같은 PR의 `tests/test_classify.py`에 추가하고 `pytest`
  전체가 통과한다. `tests/test_smoke.py`(계약 형식 검사)는 그대로 통과한다. CI(`ci.yml`)도 통과한다.
- **NFR5 (코드 스타일)**: Ruff format+lint 통과, 타입 힌트, 한국어 docstring.

## Constraints

- `contracts/interfaces.md` 변경 금지(팀 합의 PR 없이는).
- 자기 Unit(B: `modules/classify.py`, `notebooks/eval.ipynb`) 밖의 `modules/` 파일은 수정하지 않는다.
- 온도·가중치·등급 경계값은 검증셋으로만, 테스트셋 사용 금지.

## Assumptions

- **A1**: `_fit_temperature`·`_nll`·`_ece`는 로짓+라벨을 받는 순수 함수이고, 검증셋 로짓·라벨
  조립(어느 split을 쓸지 포함)은 `eval.ipynb`가 담당한다. 근거: 기존 `_topk_accuracy`·`_knn_logits`가
  같은 패턴(순수 함수 + 노트북 조립)이다.
- **A2**: 검증셋 split 라벨 값은 기존 #9~#12 섹션이 쓰는 값과 동일하다(예: `meta["split"] == "val"`).
  실제 값은 Functional Design에서 `data`/notebook을 읽어 확정한다.
- **A3**: PR #82가 머지되어 `predict_clip`은 선형 로짓(`_linear_logits`) + `T_clip`을 쓴다
  (`PREDICT_METHOD="linear"`). 따라서 #14에서 저장한 `T_clip`은 그 선형 로짓에 적용되고 런타임에
  바로 반영된다. (코드 지식 베이스의 "centroid" 메모는 과거 상태.)
- **A4**: `_ece`는 다중분류 신뢰도 = 예측 최대확률을 비닝한다(top-label calibration).

## Out of scope

- `T_cv`(OpenCV 관점 온도) 보정 — 별도 작업, C의 PR #81 머지 후 진행.
- `fuse()`의 가중치 `w`·융합 방식 결정 — #15.
- `predict_clip`의 판정 방식 자체(선형 vs 중심점 vs kNN) 변경 — #12에서 이미 결정됨.
- 등급 경계값(신뢰 등급) — 별도 이슈.

## Open questions

- **OQ1**: 검증셋 split 라벨의 정확한 문자열 값(A2) — Functional Design에서 코드로 확정.
- **OQ2**: `_fit_temperature`/`_ece`의 최종 시그니처(인자가 로짓 `z`인지 확률인지, 키워드 이름) —
  Contract/Functional Design에서 확정(비공개 함수라 계약 외, B 재량).
