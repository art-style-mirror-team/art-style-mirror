<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->
- 2026-11-30 — STALE 저장소라 사용자가 Focused scan을 선택. #14 영역(B: modules/classify.py, notebooks/eval.ipynb)과 그 맥락만 깊게 스캔, 나머지 prose는 보존.

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-11-30 — Focused merge라 이전 저장소의 app.py·tests/test_explain.py·requirements.txt 깊은 커버리지는 재검증 못 해 shallow로 강등(NARROWER). 추후 D 영역/전체 재스캔 때 복구.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
