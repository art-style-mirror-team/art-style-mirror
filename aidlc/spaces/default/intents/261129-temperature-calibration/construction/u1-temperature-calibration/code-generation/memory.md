<!-- INVARIANT: examples are single-line HTML comments so a fresh template parses to total=0 (MEMORY_EMPTY). Do NOT un-comment or split across lines. t100 guards this. -->
> This file is kept up to date automatically while the stage runs.

## Interpretations
<!-- example: 2026-05-29T10:14:32Z — chose REST over GraphQL; the consuming team only needs CRUD, revisit if subscriptions land -->

## Deviations
<!-- example: 2026-05-29T10:14:32Z — skipped the optional caching layer the stage prose suggested; the dataset is small enough that it adds risk -->
- 2026-11-30T13:34Z — 체크포인트 거절(테스트 전용 변경)로 rev4 재진입. 줄 수는 rev3 그대로 유지, `modules/classify.py` 불변. 변경은 테스트 2건의 격자 끝 `UserWarning` 누출을 `pytest.warns(UserWarning, match="가장자리")`로 감싸 pytest 요약 warnings를 2→0건으로 만드는 것뿐.

## Tradeoffs
<!-- example: 2026-05-29T10:14:32Z — picked TDD over BDD this run; the team is unit-first and the domain is well-understood -->

## Open questions
<!-- example: 2026-05-29T10:14:32Z — confirm the retention window with compliance before the next stage hardens the schema -->
