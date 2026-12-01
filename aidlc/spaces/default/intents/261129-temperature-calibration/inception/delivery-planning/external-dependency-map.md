# External Dependency Map — #14 온도 보정

작업은 AI가 리포지터리 안에서 완결한다. 외부 API·데이터 반입 창구·승인 리드타임·타 팀 핸드오프에
막히는 항목은 없다.

| 항목 | 소유 | 상태 | 막는 Bolt | 비고 |
|---|---|---|---|---|
| `artifacts/linear.pkl` (선형 분류기, #11) | B | 이미 존재(merged) | — | `_linear_logits`가 읽음 |
| `artifacts/near_duplicates.csv` (#3) | A/C | 이미 존재(merged) | — | eval 중복 제외에 사용 |
| `predict_clip` 선형 로짓화 (PR #82) | B | 이미 머지됨 | — | `T_clip`이 런타임에 반영(A3) |

## #14 범위 밖(참고)

- `T_cv`(OpenCV 관점 온도) 보정은 C의 PR #81 머지 **후** 별도 작업으로 한다. #14의 B1을 막지
  않는다(B1은 `T_clip`만 다룸, `T_cv`는 기본 1.0 유지).
