# Business Rules — U1 u1-temperature-calibration (#14 온도 보정)

```yaml
rules:
  # --- BR1: _nll (FR1) ---
  - id: BR1.1
    statement: "온도 T로 스케일한 소프트맥스의 정답 클래스 확률에 대한 평균 음의 로그우도를 돌려준다."
    category: calculation
    applies_to: _nll(z, labels, names, T)
    trigger: "검증셋 로짓 z (n×이름수), 정답 labels(길이 n), 열 이름 names, 온도 T 입력"
    logic: >
      각 행 i에 대해 p_i = _softmax(z_i / T)(행 단위 적용). true_col = names.index(labels[i]).
      NLL = mean_i( -log(p_i[true_col] + EPS) ). 반환은 float 하나. names는 _linear_logits가 준 목록.
    violation: "n==0이면 ValueError (평균 정의 불가). z 행수 != len(labels)이면 ValueError."
    source: FR1.1
  - id: BR1.2
    statement: "정답 이름이 names(model.classes_)에 없으면 오답으로 처리하되 수치가 발산하지 않는다."
    category: constraint
    applies_to: _nll, _ece
    trigger: "labels[i]가 names에 없음"
    logic: >
      해당 샘플의 정답 확률을 0으로 보고 EPS 바닥값으로 -log(EPS)를 더한다(발산 방지).
      _ece에서는 해당 샘플의 적중(accuracy) 0으로 센다.
    violation: "없음(정의된 처리)."
    source: FR1.2
  - id: BR1.3
    statement: "확률 바닥값 EPS = 1e-12로 고정한다."
    category: constraint
    applies_to: _nll
    trigger: "log 계산 시 (_nll에만 해당; _ece는 log를 쓰지 않음)"
    logic: "p + EPS로 log(0)을 막는다. EPS는 모듈 상수 또는 함수 기본 인자로 고정."
    violation: "없음."
    source: FR1.2
  - id: BR1.4
    statement: "온도 T가 0 이하이거나 유한하지 않으면 ValueError로 조기 실패한다."
    category: validation
    applies_to: _nll, _ece
    trigger: "함수 진입 시 T 검사"
    logic: "not (T > 0) 또는 not isfinite(T)이면 ValueError. 소프트맥스 온도는 양의 유한값이어야 한다."
    violation: "T<=0, NaN, inf 입력은 계산 전에 ValueError."
    source: FR1.1, FR3.1

  # --- BR2: _fit_temperature (FR2) ---
  - id: BR2.1
    statement: "0.5~5.0, 0.05 간격 격자에서 검증 NLL이 최소인 T를 돌려준다."
    category: calculation
    applies_to: _fit_temperature(z, labels, names, ...)
    trigger: "검증셋 로짓·라벨·열 이름 입력"
    logic: >
      후보 T_i = round(0.5 + 0.05*i, 2), i = 0..90 (총 91개, 양 끝 0.5·5.0 포함).
      정수 인덱스로 생성해 부동소수 누적오차를 피한다. 각 T_i에 _nll(z, labels, names, T_i)을 구해 최소를 고른다.
    violation: "입력이 _nll의 제약(n>0, 행수 일치)을 어기면 그 ValueError가 전파된다."
    source: FR2.1
  - id: BR2.2
    statement: "NLL 동률이면 더 작은 T를 고른다(결정적)."
    category: policy
    applies_to: _fit_temperature
    trigger: "둘 이상의 T가 같은 최소 NLL"
    logic: "격자를 오름차순으로 훑고 strict less-than로만 최소를 갱신 → 가장 작은 T가 남는다."
    violation: "없음."
    source: FR2.2
  - id: BR2.3
    statement: "반환은 최소 NLL을 주는 온도 T(float) 하나다."
    category: constraint
    applies_to: _fit_temperature
    trigger: "탐색 종료"
    logic: "보정 전후 NLL은 호출부(eval.ipynb)가 _nll로 따로 구한다."
    violation: "없음."
    source: FR2.3
  - id: BR2.4
    statement: "선택된 T가 격자 양 끝(0.5 또는 5.0)이면 범위 가장자리 경고를 낸다."
    category: policy
    applies_to: _fit_temperature
    trigger: "최소 NLL T가 0.5 또는 5.0"
    logic: >
      warnings.warn로 '최적 T가 탐색 범위 가장자리(0.5/5.0)라 실제 최적이 범위 밖일 수 있다'를 알린다.
      경고일 뿐 값은 그대로 돌려준다. 동률로 0.5가 선택되는 경우에도 경고가 날 수 있으므로, 동률 테스트는
      경고를 허용한다(pytest.warns 또는 warnings 필터).
    violation: "없음(경고, 예외 아님)."
    source: FR2.1

  # --- BR3: _ece (FR3) ---
  - id: BR3.1
    statement: "예측 최대확률(신뢰도)을 [0,1] 균등 10구간으로 비닝해 ECE와 구간별 통계를 돌려준다."
    category: calculation
    applies_to: _ece(z, labels, names, T, n_bins=10)
    trigger: "검증셋 로짓·라벨·열 이름·온도 입력"
    logic: >
      각 샘플 p_i = _softmax(z_i / T)(행 단위), conf_i = max(p_i), pred_i = names[argmax(p_i)],
      적중 = (pred_i == labels[i]). 구간 j = [j/10, (j+1)/10).
      ECE = sum_j (count_j / n) * |mean_conf_j - acc_j|. 반환: (ece_float, BinStat[10]).
      BinStat은 lower/upper/mean_confidence/accuracy/count 키를 갖는 dict(또는 NamedTuple).
    violation: "n==0이면 ValueError (BR3.4). 반환 형식은 분기 없이 항상 (float, BinStat[10])."
    source: FR3.1, FR3.2
  - id: BR3.2
    statement: "구간은 좌측 포함·우측 배타 [lo, hi)로 하고, conf==1.0은 마지막(10번째) 구간에 넣는다."
    category: constraint
    applies_to: _ece
    trigger: "신뢰도가 정확히 구간 경계 또는 1.0"
    logic: >
      bin = min(floor(conf * 10), 9). 이렇게 하면 conf==1.0 → bin 9(마지막, 우측 닫힘 효과).
      경계값 conf==j/10은 위쪽 구간 j에 들어간다. 구간별 count 합 = n이 보장된다.
    violation: "없음(결정적 귀속)."
    source: FR3.2, FR3.3
  - id: BR3.3
    statement: "빈 구간(샘플 0)은 ECE 가중합에 0 기여, 통계는 count 0·평균 0."
    category: constraint
    applies_to: _ece
    trigger: "어떤 구간에 샘플이 없음"
    logic: "count_j==0이면 그 항은 0, BinStat에 (count=0, mean_confidence=0, accuracy=0)."
    violation: "없음."
    source: FR3.3
  - id: BR3.4
    statement: "빈 입력(n==0)은 ValueError로 막는다."
    category: validation
    applies_to: _nll, _ece
    trigger: "z의 행 수가 0"
    logic: "평균·ECE가 정의되지 않으므로 명확한 ValueError로 조기 실패한다."
    violation: "호출부가 빈 검증셋을 넘기면 즉시 ValueError."
    source: FR3.3, FR1.1

  # --- BR4: _save_calibration (FR4) ---
  - id: BR4.1
    statement: "기존 calibration.json을 읽어 넘긴 키만 덮어쓰고 나머지 기존 키는 보존해 저장한다."
    category: policy
    applies_to: _save_calibration(**updates) in modules/classify.py
    trigger: "보정 파라미터 저장 요청"
    logic: >
      existing = 파일이 있으면 json.load(파일), 없으면 {}. existing.update(updates) 후
      CALIBRATION_PATH에 UTF-8로 쓴다. DEFAULT_CALIBRATION을 파일에 쓰지 않는다(읽기 시점에 채움).
    violation: "상위 폴더 없으면 생성."
    source: FR4.1, FR4.2, FR4.3
  - id: BR4.2
    statement: "기존 파일이 손상되었거나(파싱 불가) dict가 아니면 덮어쓰지 않고 예외로 알린다."
    category: validation
    applies_to: _save_calibration
    trigger: "기존 calibration.json이 json.load에서 실패하거나 최상위가 dict가 아님"
    logic: >
      JSONDecodeError를 삼키지 않고 전파한다(또는 명확한 메시지로 감싸 raise). 파싱은 됐지만 최상위가
      dict가 아니면 ValueError/TypeError로 알린다. 임의 덮어쓰기로 다른 키를 잃지 않게 한다.
      쓰기는 단순 write로 충분하다(원자성은 요구하지 않음; 단일 로컬 사용자, 작은 파일).
    violation: "손상 파일/비-dict 위에 조용히 덮어쓰기 금지."
    source: FR4.1
  - id: BR4.3
    statement: "_save_calibration은 modules/classify.py에 둔다(비공개 함수)."
    category: constraint
    applies_to: _save_calibration
    trigger: "함수 배치"
    logic: "eval.ipynb는 classify._save_calibration(...)로 모듈 경유 호출한다(테스트 용이성)."
    violation: "noteboook에 로직 복제 금지."
    source: FR4.1
  - id: BR4.4
    statement: "updates에 T_clip 또는 T_cv가 있으면 0보다 크고 유한한지 파일을 쓰기 전에 검사한다."
    category: validation
    applies_to: _save_calibration
    trigger: "병합 전 온도 키 검사"
    logic: >
      updates의 T_clip·T_cv 각각에 대해 not (v > 0) 또는 not isfinite(v)이면 ValueError로 조기 실패하고
      파일을 쓰지 않는다. 다른 키는 검사하지 않는다.
    violation: "잘못된 온도가 파일에 기록되지 않는다."
    source: FR4.1
  - id: BR4.5
    statement: "저장 파일 끝에 줄바꿈 하나를 둔다."
    category: constraint
    applies_to: _save_calibration
    trigger: "JSON 쓰기"
    logic: "json.dumps 결과 끝에 '\\n'을 붙여 UTF-8로 쓴다(POSIX 텍스트 파일 관례)."
    violation: "없음."
    source: FR4.3

  # --- BR5: eval.ipynb #14 섹션 (FR5) ---
  - id: BR5.1
    statement: "T_clip은 중복 포함 검증셋 전체로 _fit_temperature해서 정하고, 같은 T를 화풍에도 쓴다."
    category: policy
    applies_to: eval.ipynb #14
    trigger: "#14 섹션 실행"
    logic: >
      화가(artist)·화풍(style) 로짓 각각 _fit_temperature로 최적 T를 구해 비교 표에 보여주되,
      저장·반영하는 최종 T_clip은 화가 기준(중복 포함 전체 1,035장). 화풍도 같은 T_clip 적용.
    violation: "테스트셋 사용 금지(검증셋만)."
    source: FR5.1, FR5.5
  - id: BR5.2
    statement: "보정 전(T=1)·후(T=T_clip) NLL·ECE를 화가·화풍, 중복 포함/제외 두 경우로 표시한다."
    category: calculation
    applies_to: eval.ipynb #14
    trigger: "#14 섹션 실행"
    logic: >
      중복 제외본은 T를 다시 맞추지 않고 BR5.1의 T_clip을 그대로 써서 평가만 다시 한다.
      제외 기준: near_duplicates.csv의 검증셋 id(현재 26장) 제외, dtype id/train_id=str,
      파일 없으면 검증↔학습 코사인 0.95(NEAR_DUPLICATE) 이상 직접 계산.
    violation: "없음."
    source: FR5.2, FR5.3
  - id: BR5.3
    statement: "'보정 후' 수치가 in-sample(T를 맞춘 같은 검증셋)이라는 한계를 한 줄 명시한다."
    category: policy
    applies_to: eval.ipynb #14
    trigger: "결과 표 출력"
    logic: "표/주석에 in-sample 한계와 테스트셋 확인은 #26임을 적는다."
    violation: "없음."
    source: FR5.6
  - id: BR5.4
    statement: "정한 T_clip을 _save_calibration으로 calibration.json에 병합 저장한다."
    category: policy
    applies_to: eval.ipynb #14
    trigger: "#14 섹션 끝"
    logic: "classify._save_calibration(T_clip=<값>) 호출(넘긴 키만 병합, BR4.1)."
    violation: "없음."
    source: FR5.4
```

## 요약 표

| BR | 대상 | 핵심 | 출처 FR |
|---|---|---|---|
| BR1.1–1.4 | `_nll` | 평균 NLL(벡터화), 미지 라벨·EPS, T>0·유한 검사 | FR1.1·FR1.2 |
| BR2.1–2.4 | `_fit_temperature` | 91점 격자, 동률 시 작은 T, T 반환, 격자 끝 경고 | FR2.1·FR2.2·FR2.3 |
| BR3.1–3.4 | `_ece` | 10구간 비닝(벡터화), conf==1.0·경계·빈 구간·n=0·T>0·유한 | FR3.1·FR3.2·FR3.3 |
| BR4.1–4.5 | `_save_calibration` | 넘긴 키만 병합, 손상/비-dict 예외, T_clip/T_cv>0·유한 검사, 끝 줄바꿈 | FR4.1·FR4.2·FR4.3 |
| BR5.1–5.4 | `eval.ipynb` #14 | T 고정·비교·in-sample 한계·저장 | FR5.1·FR5.2·FR5.3·FR5.4·FR5.5·FR5.6 |
