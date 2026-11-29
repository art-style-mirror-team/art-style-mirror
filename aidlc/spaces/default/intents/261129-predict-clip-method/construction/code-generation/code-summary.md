# Code Summary — #12 `predict_clip()` 최종 방식 선정

## Files created/modified

| 파일 | 변경 |
|---|---|
| `modules/classify.py` | `import warnings` 추가; `PREDICT_METHOD = "linear"` 상수 추가; `predict_clip(emb)` 본문을 로지스틱 회귀 방식으로 교체(스텁·`TODO(#9–#12)` 제거); `_load_linear`에 sklearn 버전 불일치 경고 추가 |
| `requirements.txt` | `joblib==1.6.0` 추가(scikit-learn 아래, 과학 스택 그룹) |
| `notebooks/eval.ipynb` | 맨 아래 "#12 판정 3종 비교" 절 추가(세팅 셀 + 비교 표 셀 + 설명), 셀 출력 비움 |
| `tests/test_classify.py` | 끝에 `# --- #12 predict_clip` 절, 테스트 6개 추가 |

변경하지 않음: `contracts/interfaces.md`(계약 고정), `tests/test_smoke.py`(형식 검사 유지), 다른 `modules/`.

## Key implementation decisions

- `predict_clip(emb)`: 입력 `(512,)`를 `reshape(1, -1)`로 감싸 `_linear_logits(E, "artist")`·
  `_linear_logits(E, "style")`를 호출하고 각 `z[0]`에 `_softmax(z, T_clip)` 적용. 이름은
  `model.classes_` 값 그대로(`Post_Impressionism` 등), 확률은 파이썬 `float`, 반환 형식은 계약
  그대로. `T_clip`은 `load_calibration()["T_clip"]`(파일 없으면 기본 1.0, #14 확정 예정).
- `PREDICT_METHOD = "linear"`: 검증셋 비교에서 가장 높았던 방식을 모듈 상수로 기록.
- `_load_linear` 경고: payload의 `sklearn_version`이 현재 버전과 다르면 `warnings.warn`(로드는 성공).
  `@lru_cache`라 경로당 1회 발생.
- joblib 배치: `requirements.txt`가 알파벳순이 아니라 주제별 그룹이라, scikit-learn 직렬화 백엔드인
  joblib을 `scikit-learn` 바로 아래 과학 스택 그룹에 넣음(플랜의 "알파벳 순서"는 그룹 구조에 맞춰 조정).

## Test coverage summary

- 신규 테스트 6개(`tests/test_classify.py` `# --- #12 predict_clip`): 확률 합 1, 치우친 입력 Top-1,
  `T_clip`↑ 분포 평탄화, 1차원 입력 허용, 반환 `float`, `_load_linear` 버전 경고(`pytest.warns`).
- 실제 실행 결과:
  - 스코프(`tests/test_classify.py tests/test_smoke.py`): 변경 전 53 passed·2 skipped → 변경 후 59 passed·2 skipped(+6).
  - 전체 스위트(`pytest -q`, NFR1): 180 passed·5 skipped.
  - ruff: `format` 1건 재포매팅(노트북 추가 셀) 후 `check --fix` All checks passed.
  - joblib 확인: `1.6.0`.

## Tests written but not executed in this stage

- 없음. 추가한 테스트는 모두 기본 `pytest`에서 실행된다(모델 가짜 교체로 `@pytest.mark.model` 불필요).
- skip 5건은 기존 `@pytest.mark.model` 실제 모델 테스트로, 설계상 `--run-model` 없이는 건너뛴다.

## Deviations from the plan

- 노트북 "#12 판정 3종 비교" 표의 **수치 칸은 비어 있다**. 가짜 색인에서는 수치를 기록하지 않는
  #10/#11 절 관례를 따랐고, 실제 색인 수치는 담당자(B)가 노트북을 실제 실행해 채운다(테스트셋 미사용).
  로지스틱 회귀 행은 커밋된 `artifacts/linear.pkl`(C=30)을 읽는다.
