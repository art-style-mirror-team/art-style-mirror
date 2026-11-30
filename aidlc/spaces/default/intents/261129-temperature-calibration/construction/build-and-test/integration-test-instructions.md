# Integration Test Instructions — #14 온도 보정 (Standard)

> #14는 단일 Unit(B: `modules/classify.py`, `notebooks/eval.ipynb`)이라 유닛 간 통합 경계가 좁다.
> 통합 성격의 검사는 (1) 전체 파이프라인 스모크 테스트와 (2) 보정 함수가 기존 `predict_clip` 경로에
> 끼치는 영향이다.

## 프레임워크 / 실행

```bash
.venv/Scripts/python -m pytest          # 전체 스위트(조립된 프로젝트)
```

- 추가 설치 없음. pytest 9.2.0, `pyproject.toml`의 `testpaths = tests`.

## 통합 경계와 검사

1. **파이프라인 스모크(`tests/test_smoke.py`)**: 입력 이미지 → 전처리 → CLIP·OpenCV 두 관점 →
   `fuse()` → 신뢰 등급 → 결과 카드까지 끝까지 돈다. `contracts/interfaces.md`의 반환 형식을 검사한다.
   #14의 비공개 보정 함수 추가가 이 계약 형식을 깨지 않아야 한다(통과 = 통합 OK).
2. **보정 ↔ 판정 경로**: `_save_calibration`이 쓴 `T_clip`을 `load_calibration()`가 읽어
   `predict_clip`(선형 로짓 + `T_clip`, A3)에 반영한다. 이 경계는 `tests/test_classify.py`의
   `_save_calibration` 동작 테스트(기존 키 보존·넘긴 키만 병합)와 스모크 테스트로 검증된다.
3. **노트북 통합(`eval.ipynb` #14)**: 검증셋 로짓 조립 → `_fit_temperature` → 보정 전후 NLL·ECE →
   `_save_calibration`. 노트북은 실제 색인이 필요하므로 CI/이 단계에서 실행하지 않는다. 공식 수치는
   담당자(B)가 실제 색인으로 실행해 기록한다(아래 한계 참고).

## 커버리지 기대치

- 팀 규칙상 커버리지 하한은 없다. `pytest` 전체 통과가 기준이다.
- 통합 테스트 별도 러너·환경 없음(동일 pytest 스위트가 계약·파이프라인 경계를 함께 검사한다).

## 한계

- `eval.ipynb` #14 셀은 실제 색인(로짓·라벨)이 있어야 수치가 나온다. 이 단계는 노트북을 실행하지
   않으며, NLL·ECE 공식 수치는 B의 실제 실행 결과로 PR에 기록된다. 함수 수준 동작은 `tests/test_classify.py`가 검증한다.
