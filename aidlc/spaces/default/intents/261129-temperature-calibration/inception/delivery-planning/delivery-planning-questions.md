# Delivery Planning — Questions (#14 온도 보정)

작업 단위가 U1 하나뿐이라 Bolt 순서·병렬·크기에 결정할 자유도가 없다. 아래 전략 질문은 단일
Unit DAG로 이미 결정되어 사람에게 따로 묻지 않는다(묻는 유일한 결정은 Construction 검증 명령이며
별도 보호 질문으로 확인한다).

## 전략 질문 — 단일 Unit으로 결정됨

- **무엇을 먼저?**: 단일 Bolt(B1). 순서 선택 없음.
- **점수 모델(WSJF 등)?**: 항목 1개라 적용하지 않음.
- **Bolt 크기?**: U1 하나 = B1 하나.
- **병렬 빌드?**: 단일 Bolt라 해당 없음(serial).
- **외부 의존 지연?**: 없음(`external-dependency-map.md`). linear.pkl·near_duplicates.csv·PR #82 모두 머지됨.
- **가장 큰 걱정?**: `risk-and-sequencing-rationale.md`의 위험 표 참조(검증셋 조립 일치, 병합 보존, in-sample 한계, 격자 재현성).

## Construction 설정

- **Construction Iteration**: unit-major(기본). 단일 Unit이라 사실상 영향 없음.
- **검증 명령**: `.venv/Scripts/python -m pytest` 제안 → 보호 질문으로 사람 승인 받음.
