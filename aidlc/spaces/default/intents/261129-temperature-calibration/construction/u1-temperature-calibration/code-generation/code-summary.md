# Code Summary — U1 u1-temperature-calibration (#14 온도 보정) · rev4

## 변경 파일

- `modules/classify.py` — 비공개 보정 함수 4개 + 헬퍼. 계약 함수(`predict_clip` 등) 불변.
  - `_nll(z, labels, names, T) -> float` (FR1/BR1): 벡터화(`_softmax2d`)된 평균 NLL. 미지 라벨 `-log(EPS)`(`CALIB_EPS=1e-12`). `T<=0`·비유한 → `ValueError`(BR1.4). `n==0`·행수 불일치 → `ValueError`.
  - `_fit_temperature(z, labels, names) -> float` (FR2/BR2): 91점 격자, 최소 NLL, 동률 시 작은 T. 선택 T가 `0.5`/`5.0`이면 `warnings.warn`(BR2.4).
  - `_ece(z, labels, names, T, n_bins=10) -> tuple[float, list[dict]]` (FR3/BR3): 벡터화. `bin=min(floor(conf*n_bins), n_bins-1)`, 빈 구간 0, count 합=n, `T<=0`·비유한·`n==0`·행수 불일치 → `ValueError`.
  - `_save_calibration(**updates) -> None` (FR4/BR4): 쓰기 전 `T_clip`/`T_cv` `float()` 변환 후 `>0`·유한 검사(실패 시 미변경 `ValueError`, BR4.4). 넘긴 키만 병합, 손상 JSON·비-dict → `ValueError`, 끝 줄바꿈(BR4.5), UTF-8, 상위 폴더 생성.
  - 헬퍼: `_check_temperature(T)`(검증), `_softmax2d(z, T)`(행 최댓값 빼기 + 정규화, 행 루프 제거).
- `tests/test_classify.py` — `#14` 섹션 동작 테스트(rev1 13개 + rev2 신규: T 검증 parametrize, 격자 끝 `pytest.warns`, `_save_calibration` 잘못된 T·끝 줄바꿈). 기존 동작 전부 보존.
  - **rev4**: `test_fit_temperature_returns_grid_minimum_in_range`·`test_fit_temperature_softens_overconfident_logits`의 `classify._fit_temperature(...)` 호출 2곳을 `with pytest.warns(UserWarning, match="가장자리"):`로 감쌌다(기존 `_warns_at_grid_edge`·`_tie_returns_smallest_t`와 동일 방식). 두 입력 모두 T=5.0으로 결정론적으로 수렴해 match 성립. 각 테스트의 기존 단언(격자 최소·범위, `t>1.0`·NLL 감소)은 전부 그대로. pytest 요약 warnings **2건 → 0건**. `modules/classify.py` 불변. 줄 수는 두 `with` 한 줄씩 tests +2(165→167, 합계 300→302).
- `notebooks/eval.ipynb` — rev1 #14 섹션 그대로(출력 비움). rev2·rev4에서 변경 없음.

## 핵심 구현 결정

- `_check_temperature`·`_softmax2d`를 헬퍼로 분리해 `_nll`/`_ece`가 공유(DRY).
- 미지 라벨: `name_to_col.get(lab, -1)`로 벡터화, -1은 `p_true=0` → `-log(EPS)` 기여(rev1 수치 동일).
- 격자 끝 경고는 양성 신호. `pyproject.toml`에 `filterwarnings=error`가 없어 기존 격자-최소 테스트 2개가 경고를 내도 통과(계약 그대로 검증).

## 테스트 커버리지 (실제 실행 결과)

- Unit 범위 `.venv/Scripts/python -m pytest tests/test_classify.py`: **71 passed in 15.14s, 0 warnings**(rev4; rev3의 2 warnings를 `pytest.warns`로 흡수).
- 전체 `.venv/Scripts/python -m pytest`: **217 passed, 5 skipped in 22.43s, 0 warnings**. 5 skip = `@pytest.mark.model`. `tests/test_smoke.py` green.
- ruff format + check: 29 files left unchanged / All checks passed.

## 크기 (rev3 축소 결과)

- `git diff --numstat HEAD` 추가 라인: `modules/classify.py` **+135**(rev2 154→135), `tests/test_classify.py` **+167**(rev2 198→rev3 165→rev4 +2). **합계 302줄**(rev4에서 두 테스트에 `with pytest.warns` 한 줄씩 +2). AGENTS.md PR ~300줄 가이드라인을 2줄 초과하며 사람이 승인 게이트에서 수용. **PR 하나 유지**.
- 축소 방법(테스트/검사 케이스·동작 그대로 유지): 공통 검증을 `_check_temperature(z, labels, T)` 헬퍼 하나로 모음(T 양수·유한 + n==0 + 행수 불일치), `_nll`/`_ece` 중복 제거. 같은 모양 오류·경고 테스트를 `pytest.mark.parametrize`로 묶음(`func`×`bad_t`). 오류 메시지 1줄 축약, 주석 1줄화.
- per-file ~120 하위 목표(135/167)는 미달: 더 줄이려면 케이스 삭제나 플랜이 정한 docstring(3~5줄) 축소가 필요해 중단(검사 약화 금지). 사람이 요청한 바인딩 제약(PR 하나)은 충족하며, PR 라인 수는 302줄로 ~300 가이드라인을 2줄 초과(승인 게이트에서 수용).
- 테스트 수 72→71(targeted), 218→217(full): `_nll` 해피패스 2개를 한 함수로 합친 것뿐, 두 assertion 모두 실행(케이스 손실 없음).

## 실행하지 않은 것

- `notebooks/eval.ipynb` #14 셀은 출력 없이 커밋(팀 관행). 공식 NLL·ECE 수치와 실제 `artifacts/calibration.json` 저장은 담당자(B)가 실제 색인으로 실행해 기록. 참고 수치(rev1): T_clip=0.8, artist ECE 0.0772→0.0254 개선.

## 계획 대비 편차

- 크기 목표(Step 12) 미달(위). 그 외 승인된 12단계 수행.
