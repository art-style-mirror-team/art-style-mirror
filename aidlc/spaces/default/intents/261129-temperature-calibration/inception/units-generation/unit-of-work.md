# Unit of Work — #14 온도 보정

> 출처: `../requirements-analysis/requirements.md`의 FR1~FR5 + NFR1~NFR5를 단위로 묶는다.

## Units

| Unit ID | Directory | Kind | Deployment | Complexity |
|---|---|---|---|---|
| U1 | u1-temperature-calibration | library | embedded | M |

> U1은 이 intent(#14)의 작업 단위일 뿐, 새 팀 Unit이 아니다. 소유 Unit은 팀 고정 구조의
> **B 판정·융합**(`modules/classify.py`, `notebooks/eval.ipynb`, 담당 홍예원)이며, A·B·C·D
> 4-Unit 구조는 그대로다(`AGENTS.md`).

### U1 — u1-temperature-calibration

- **설명**: CLIP 선형 분류기 확률의 온도 보정. `modules/classify.py`에 비공개 수치 함수를 추가하고
  `notebooks/eval.ipynb`에 보정 전후 비교 섹션(#14)을 더한다.
- **경계**: B 판정·융합 Unit(`modules/classify.py`, `notebooks/eval.ipynb`) 안에서만 작업한다.
  `contracts/interfaces.md`와 다른 `modules/` 파일은 건드리지 않는다.
- **책임(소유)**:
  - `_nll(z, labels, T)` — 검증셋 음의 로그우도 (FR1)
  - `_fit_temperature(z, labels, ...)` — `0.5~5.0`, `0.05` 간격 격자에서 검증 NLL 최소 T (FR2)
  - `_ece(z, labels, T, n_bins=10)` — 기대 보정 오차 + 구간별 값 (FR3)
  - `_save_calibration(...)` — 기존 `calibration.json`에 넘긴 키만 병합 저장 (FR4)
  - `eval.ipynb` #14 섹션 — 선형 로짓 기준 T_clip, 보정 전후 NLL·ECE, 중복 포함/제외, 화풍 동일 T (FR5)
- **배포 모델**: embedded — 기존 패키지 안의 재사용 코드이며 독립 실행 런타임이 없다(library).
- **구현 노트/제약**:
  - 기존 훅 재사용: `_softmax(z, T)`, `_linear_logits(E, by)`, `load_calibration()`, `CALIBRATION_PATH`, `DEFAULT_CALIBRATION`.
  - 새 수치 함수는 비공개(`_` 접두)이며 계약 함수 시그니처를 바꾸지 않는다(NFR2).
  - T는 검증셋으로만 정한다(NFR3). 동작 테스트는 같은 PR의 `tests/test_classify.py`에 추가한다(NFR4).
