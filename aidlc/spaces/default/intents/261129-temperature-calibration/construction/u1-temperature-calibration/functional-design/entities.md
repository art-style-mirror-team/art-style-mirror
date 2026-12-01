# Entities — U1 u1-temperature-calibration (#14 온도 보정)

> 출처: `../../../inception/units-generation/unit-of-work.md`(U1 정의),
> `../../../inception/requirements-analysis/requirements.md`(FR1~FR5, NFR). 계약은 `contract-summary.md`.

기술 중립 논리 모델. #14가 다루는 데이터 모양만 담는다. 실제 코드는 code-generation에서 쓴다.

```yaml
entities:
  - name: CalibrationConfig
    description: >
      보정 파라미터 묶음. 디스크에서는 artifacts/calibration.json으로 저장/로드된다.
      load_calibration()이 읽기 시점에 DEFAULT_CALIBRATION으로 빠진 키를 채운다.
    attributes:
      - { name: T_clip, type: number, required: false, default: 1.0, min_exclusive: 0,
          constraints: "CLIP(선형 로짓) 소프트맥스 온도. #14가 검증셋 NLL 최소로 정함" }
      - { name: T_cv, type: number, required: false, default: 1.0, min_exclusive: 0,
          constraints: "OpenCV 관점 온도. #14 범위 밖(C PR #81 이후). #14는 건드리지 않음" }
      - { name: w, type: number, required: false, default: 0.8,
          constraints: "fuse() 가중합 가중치. #14는 건드리지 않음" }
      - { name: method, type: string, required: false, default: weighted_sum,
          constraints: "융합 방식. #14는 건드리지 않음" }
    constraints:
      - "_save_calibration은 넘긴 키만 갱신하고 나머지 기존 키를 보존한다(부분 쓰기)."
    relationships: []

  - name: EvalSample
    description: >
      검증셋 한 장의 평가 단위. 순수 함수(_nll/_fit_temperature/_ece)의 입력을 이루는
      논리 묶음이며, eval.ipynb가 배열로 조립한다. 디스크 엔티티가 아니다.
    attributes:
      - { name: logits, type: "number[]", required: true,
          constraints: "이름 수 길이의 선형 로짓 z. _linear_logits(E, by)의 한 행" }
      - { name: true_label, type: string, required: true,
          constraints: "정답 이름. model.classes_(=names)에 없으면 오답 처리" }
      - { name: is_near_duplicate, type: boolean, required: false, default: false,
          constraints: "near_duplicates.csv의 검증셋 id면 true. 중복 제외 평가에서 빠짐" }
    relationships:
      - "각 EvalSample의 logits 열 순서는 names(model.classes_)와 1:1 대응."

  - name: BinStat
    description: >
      _ece(10구간)가 돌려주는 구간별 통계 한 칸. 전체 ECE와 함께 반환된다.
    attributes:
      - { name: lower, type: number, required: true, constraints: "구간 하한(포함)" }
      - { name: upper, type: number, required: true, constraints: "구간 상한" }
      - { name: mean_confidence, type: number, required: true,
          constraints: "구간 내 예측 최대확률 평균. 샘플 0이면 0" }
      - { name: accuracy, type: number, required: true,
          constraints: "구간 내 실제 정확도(top-1 적중률). 샘플 0이면 0" }
      - { name: count, type: integer, required: true, min: 0, constraints: "구간 샘플 수" }
    relationships:
      - "BinStat 10개의 count 합 = 전체 샘플 수 n."
```

## 요약

- **CalibrationConfig**: 디스크 영속(`artifacts/calibration.json`). #14는 `T_clip`만 실제 값으로
  갱신하고 넘긴 키만 병합. 나머지(`T_cv`·`w`·`method`)는 보존.
- **EvalSample**: 검증셋 평가용 논리 묶음(로짓·정답·중복 여부). 디스크 엔티티 아님.
- **BinStat**: `_ece`의 구간별 반환 한 칸. 10개의 count 합 = n.
