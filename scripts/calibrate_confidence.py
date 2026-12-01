"""신뢰 등급 경계값 정하기 (#24): 검증셋에서 지표별 정답률을 보고 등급 경계값을 고른다.

- 대상은 검증셋(val)뿐이다. 학습셋 작품과 거의 같은 검증 작품(artifacts/near_duplicates.csv)은 뺀다
  (#3 결정: #24는 중복을 뺀 검증셋으로 정한다). 테스트셋은 열지 않는다(AGENTS.md 규칙 6).
- 앱과 같은 경로로 계산한다: CLIP은 색인 임베딩으로 predict_clip(), OpenCV는 preprocess_input() →
  is_grayscale() → extract_features() → predict_cv(), 합치기는 fuse(), 지표는 assess_confidence().
  온도·가중치는 그때의 artifacts/calibration.json을 쓴다.
- 데이터셋 유사도(max_sim)는 similar_works()와 같은 기준(코사인 NEAR_DUPLICATE 이상은 같은 작품으로
  보고 제외)으로 구하되, 학습셋 안에서만 찾는다. 검증·테스트 작품이 섞이지 않게 하기 위해서다.

사용법 (이미지는 data/images에 있어야 한다):
  python scripts/calibrate_confidence.py                  # 검증셋 전체, 표와 제안 경계값 출력
  python scripts/calibrate_confidence.py --limit 100      # 빠른 확인
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modules import classify as C
from modules import data as D
from modules import explain as X
from modules import features as F

NEAR_DUP_CSV = D.ARTIFACTS / "near_duplicates.csv"
HIGH_TARGET = 0.95  # 높음 등급 정답률 목표. 완료 기준(80%)보다 여유를 둔다("20번 중 19번").
LOW_TARGET = 0.30  # 낮음 등급은 Top 3를 숨기므로, 정답률이 이 값 이하인 구간만 낮음으로 본다.
GRID = np.round(np.arange(0.05, 0.951, 0.05), 2)


def _l2(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def measure(limit: int | None, seed: int) -> pd.DataFrame:
    """검증 작품마다 지표와 정답 여부를 돌려준다."""
    idx = D.load_index()
    meta = idx["meta"]
    if meta.attrs.get("fake"):
        sys.exit("실제 색인(artifacts/)이 없어 중단합니다.")
    train = (meta["split"] == "train").to_numpy()
    train_emb = _l2(idx["emb"][train])
    val = meta[meta["split"] == "val"]
    if NEAR_DUP_CSV.exists():
        dup = set(pd.read_csv(NEAR_DUP_CSV, dtype={"id": str})["id"])
        val = val[~val["id"].isin(dup)]
    if limit:
        val = val.sample(n=min(limit, len(val)), random_state=seed)
    print(f"검증셋 {len(val)}장(중복 제외), 보정값 {C.load_calibration()}", flush=True)

    rows = []
    for n, (pos, r) in enumerate(zip(val.index, val.itertuples()), 1):
        emb = idx["emb"][meta.index.get_loc(pos)]
        img = np.asarray(Image.open(D.ROOT / r.path).convert("RGB"), dtype=np.uint8)
        x = F.preprocess_input(img)
        gray = F.is_grayscale(x)
        p_clip = C.predict_clip(emb)["artists"]
        p_cv = F.predict_cv(F.extract_features(x, gray=gray), gray=gray)
        top3 = C.fuse(p_clip, p_cv)
        sims = train_emb @ _l2(emb)
        sims = sims[sims < C.NEAR_DUPLICATE]
        conf = X.assess_confidence(top3, p_clip, p_cv, float(sims.max()) if sims.size else 0.0)
        rows.append({"id": r.id, "ok": top3[0][0] == r.artist, "gray": gray, **conf})
        if n % 100 == 0:
            print(f"  {n}/{len(val)}", flush=True)
    return pd.DataFrame(rows)


def suggest(df: pd.DataFrame) -> tuple[float, float]:
    """1·2위 차이(margin) 경계값 두 개를 고른다.

    높음: margin >= t인 판정의 정답률이 HIGH_TARGET 이상이 되는 가장 작은 t.
    낮음: margin < t인 판정의 정답률이 LOW_TARGET 이하인 가장 큰 t.
    """
    high = next((t for t in GRID if df.loc[df.margin >= t, "ok"].mean() >= HIGH_TARGET), GRID[-1])
    lows = [
        t
        for t in GRID
        if t < high and (df.margin < t).any() and df.loc[df.margin < t, "ok"].mean() <= LOW_TARGET
    ]
    low = max(lows) if lows else GRID[0]
    return float(high), float(low)


def report(df: pd.DataFrame) -> None:
    n = len(df)
    print(f"\n전체 1위 정답률 {df.ok.mean():.3f} ({n}장, 흑백 판정 {int(df.gray.sum())}장)")
    print("\n지금 등급별:")
    print(df.groupby("level").agg(n=("ok", "size"), acc=("ok", "mean")).round(3).to_string())

    bins = [-0.001, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0]
    by_m = df.groupby(pd.cut(df.margin, bins), observed=True).agg(
        n=("ok", "size"), acc=("ok", "mean")
    )
    print("\n1·2위 차이 구간별 정답률:")
    print(by_m.round(3).to_string())

    jbins = [-0.001, 0.4, 0.55, 0.7, 1.0]
    print("\n1·2위 차이 × 두 관점 차이(JSD) 정답률 (JSD가 정보를 더 주는지):")
    tab = df.assign(m=pd.cut(df.margin, [-0.001, 0.3, 0.6, 1.0]), j=pd.cut(df.jsd, jbins))
    print(
        tab.pivot_table(index="m", columns="j", values="ok", aggfunc="mean", observed=True).round(3)
    )
    print("\n데이터셋 유사도 분위수:", df.max_sim.quantile([0.01, 0.1, 0.5]).round(3).tolist())

    high, low = suggest(df)
    hi, lo = df.margin >= high, df.margin < low
    print(
        f"\n제안: HIGH_MARGIN = {high} (높음 {hi.mean():.1%}, 정답률 {df.loc[hi, 'ok'].mean():.3f}), "
        f"LOW_MARGIN = {low} (낮음 {lo.mean():.1%}, 정답률 {df.loc[lo, 'ok'].mean():.3f}), "
        f"보통 {(~hi & ~lo).mean():.1%} (정답률 {df.loc[~hi & ~lo, 'ok'].mean():.3f})"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="검증셋에서 무작위로 N장만")
    ap.add_argument("--seed", type=int, default=D.SEED)
    ap.add_argument("--save", type=Path, default=None, help="장별 지표를 CSV로 저장(커밋하지 않음)")
    a = ap.parse_args()
    df = measure(a.limit, a.seed)
    if a.save:
        df.to_csv(a.save, index=False)
    report(df)


if __name__ == "__main__":
    main()
