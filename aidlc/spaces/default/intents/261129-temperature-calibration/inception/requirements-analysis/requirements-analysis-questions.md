# Requirements Analysis — Clarifying Questions (#14 온도 보정)

요청이 상세해서 명확화 질문은 B(판정·융합) 담당자가 결정할 설계 지점 3개로 좁혔습니다.

## Q1. [개발자] T_clip을 맞출 검증셋 로짓 축

요청의 "선형 로짓 기준 T_clip" + "화풍 동일 T"는 화가·화풍이 하나의 T_clip을 공유한다는 뜻으로 읽힙니다. 그 하나의 T를 어느 검증셋 로짓으로 맞출까요?

- A. 화가(artist) 축 검증셋 로짓으로 T를 맞추고, 같은 T를 화풍(style)에도 적용 (Top-3 화가가 주 과제)
- B. 화가 + 화풍 로짓을 모두 모아(pool) 하나의 T로 맞춤
- C. 화가·화풍 각각 맞춘 뒤 비교만 하고, 최종 저장 T_clip은 화가 기준
- X. Other (please specify)

[Answer]: C. 화가·화풍 각각 맞춘 뒤 비교하고, 최종 저장 T_clip은 화가(artist) 기준. 같은 T를 화풍에도 적용(화풍 동일 T).

## Q2. [개발자] `_ece`가 돌려줄 "구간별 값"의 내용

`_ece`(10구간)가 구간별로 무엇을 돌려줄까요? (신뢰도 = 예측 최대확률 기준 비닝 가정)

- A. 전체 ECE(float)와 함께, 구간별 (구간 경계, 평균 신뢰도, 실제 정확도, 샘플 수) 목록
- B. 전체 ECE만 float로, 구간 세부는 생략
- C. 구간별 (평균 신뢰도, 정확도, 샘플 수)만, 전체 ECE는 호출부에서 합산
- X. Other (please specify)

[Answer]: A. 전체 ECE(float) + 구간별 (구간 경계, 평균 신뢰도, 실제 정확도, 샘플 수) 목록.

## Q3. [개발자] eval의 "중복 포함/제외"에서 중복 기준

eval.ipynb #14 섹션이 보정 전후 NLL·ECE를 "중복 포함/제외" 두 가지로 보여줄 때, 제외하는 "중복"의 기준은?

- A. 검증셋 샘플이 학습셋 임베딩과 코사인 유사도 0.95(`NEAR_DUPLICATE`) 이상이면 중복으로 보고 제외 (기존 near_duplicates.csv/임계값 재사용)
- B. 검증셋 내부끼리 near-duplicate인 것을 제외
- C. `artifacts/near_duplicates.csv`에 기록된 쌍만 제외
- X. Other (please specify)

[Answer]: X. artifacts/near_duplicates.csv의 검증셋 id(26장)를 제외한다(팀 결정 #3). pd.read_csv(..., dtype={"id": str, "train_id": str})로 읽고, 파일이 없으면 #9~#12 섹션과 같이 검증↔학습 코사인 0.95(NEAR_DUPLICATE) 이상으로 직접 계산한다.
