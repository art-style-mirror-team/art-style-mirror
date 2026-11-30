"""변형 안정성 측정 (#27): 변형 5종을 적용한 뒤 1위 화가가 그대로인 비율.

방식별(CLIP 단독, OpenCV 단독, 합친 결과)로 "원본의 1위 == 변형의 1위"인 이미지 비율을 센다.
- 대상은 검증셋(val)뿐이다. 테스트셋은 열지 않는다(AGENTS.md 규칙 6).
- 앱과 같은 경로를 쓰도록 원본과 변형 모두 preprocess_input()을 거친다. 비교 대상이 같은 경로라서
  차이는 변형 때문에만 생긴다.
- 중복 목록(artifacts/near_duplicates.csv)에 있는 작품을 뺀 수치도 같이 낸다(#3 리뷰 결정).
- 합친 결과는 그때의 artifacts/calibration.json(w, method, T)을 쓴다. 보정(#14·#15) 뒤에 다시 돌린다.

사용법 (이미지는 data/images에 있어야 한다. build_index.py의 meta 단계로 만든다):
  python scripts/measure_stability.py --limit 100     # 빠른 확인, 파일은 저장하지 않는다
  python scripts/measure_stability.py                 # 검증셋 전체, artifacts/stability.csv 저장
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modules import classify as C
from modules import data as D
from modules import features as F

BRIGHTNESS = 0.10  # 밝기 ±10%
ROTATE_DEG = 5.0  # 살짝 회전
CROP_FRAC = 0.05  # 가장자리를 사방에서 5%씩 자른다
JPEG_QUALITY = 50  # 다시 압축

NEAR_DUP_CSV = D.ARTIFACTS / "near_duplicates.csv"
OUT_CSV = D.ARTIFACTS / "stability.csv"
METHODS = ("clip", "cv", "fused")


def brightness(img: np.ndarray, factor: float) -> np.ndarray:
    return np.clip(img.astype(np.float32) * factor, 0, 255).astype(np.uint8)


def rotate(img: np.ndarray, deg: float = ROTATE_DEG) -> np.ndarray:
    """크기를 그대로 두고 가운데를 축으로 돌린다. 빈 모서리는 가장자리를 비춰 채운다."""
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    return cv2.warpAffine(img, m, (w, h), borderMode=cv2.BORDER_REFLECT_101)


def crop_edges(img: np.ndarray, frac: float = CROP_FRAC) -> np.ndarray:
    h, w = img.shape[:2]
    dy, dx = max(1, round(h * frac)), max(1, round(w * frac))
    return np.ascontiguousarray(img[dy : h - dy, dx : w - dx])


def jpeg(img: np.ndarray, quality: int = JPEG_QUALITY) -> np.ndarray:
    ok, buf = cv2.imencode(".jpg", img[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("JPEG 인코딩에 실패했습니다.")
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)[:, :, ::-1].copy()


VARIANTS = {
    "밝기 +10%": lambda x: brightness(x, 1 + BRIGHTNESS),
    "밝기 -10%": lambda x: brightness(x, 1 - BRIGHTNESS),
    "회전 5도": rotate,
    "가장자리 자르기": crop_edges,
    "JPEG 재압축": jpeg,
}


def top1_each(img: np.ndarray, emb: np.ndarray) -> dict[str, str]:
    """이미지 한 장의 방식별 1위 화가."""
    gray = F.is_grayscale(img)
    p_clip = C.predict_clip(emb)["artists"]
    p_cv = F.predict_cv(F.extract_features(img, gray=gray), gray=gray)
    fused = C.fuse(p_clip, p_cv)
    return {
        "clip": max(p_clip, key=p_clip.get),
        "cv": max(p_cv, key=p_cv.get),
        "fused": fused[0][0],
    }


def keep_table(top1: dict, dup_mask: np.ndarray) -> pd.DataFrame:
    """top1[방식][변형 이름]은 길이 n 목록이고, 원본은 top1[방식]["원본"]이다.

    돌려주는 표의 열: method, variant, n, keep_ratio, n_excl_dup, keep_ratio_excl_dup
    """
    rows = []
    for method in METHODS:
        base = np.asarray(top1[method]["원본"])
        for name in VARIANTS:
            kept = np.asarray(top1[method][name]) == base
            clean = ~dup_mask
            rows.append(
                {
                    "method": method,
                    "variant": name,
                    "n": len(kept),
                    "keep_ratio": round(float(kept.mean()), 4),
                    "n_excl_dup": int(clean.sum()),
                    "keep_ratio_excl_dup": round(float(kept[clean].mean()), 4)
                    if clean.any()
                    else float("nan"),
                }
            )
    return pd.DataFrame(rows)


def load_val(limit: int | None, seed: int) -> pd.DataFrame:
    idx = D.load_index()
    if idx["meta"].attrs.get("fake"):
        sys.exit("실제 색인(artifacts/)이 없어 중단합니다.")
    val = idx["meta"][idx["meta"]["split"] == "val"].reset_index(drop=True)
    if limit:
        val = val.sample(n=min(limit, len(val)), random_state=seed).reset_index(drop=True)
    missing = [p for p in val["path"] if not (D.ROOT / p).exists()]
    if missing:
        sys.exit(
            f"이미지가 없습니다({len(missing)}장, 예: {missing[0]}). "
            "scripts/build_index.py --stage meta로 data/images를 만든 뒤 다시 실행하세요."
        )
    return val


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="검증셋에서 무작위로 N장만")
    ap.add_argument("--seed", type=int, default=D.SEED)
    a = ap.parse_args()

    val = load_val(a.limit, a.seed)
    dup_ids = set()
    if NEAR_DUP_CSV.exists():
        dup_ids = set(pd.read_csv(NEAR_DUP_CSV, dtype={"id": str})["id"])
    dup_mask = val["id"].isin(dup_ids).to_numpy()
    print(f"검증셋 {len(val)}장 (중복 {int(dup_mask.sum())}장), 보정값 {C.load_calibration()}")

    names = ["원본", *VARIANTS]
    top1 = {m: {n: [] for n in names} for m in METHODS}
    for i, path in enumerate(val["path"]):
        img = np.asarray(Image.open(D.ROOT / path).convert("RGB"), dtype=np.uint8)
        batch = [img, *(fn(img) for fn in VARIANTS.values())]
        batch = [F.preprocess_input(x) for x in batch]  # 앱과 같은 경로
        embs = D.embed_images(batch)
        for name, x, e in zip(names, batch, embs, strict=True):
            for method, who in top1_each(x, e).items():
                top1[method][name].append(who)
        if (i + 1) % 100 == 0:
            print(f"  {i + 1}/{len(val)}")

    table = keep_table(top1, dup_mask)
    print(table.to_string(index=False))
    if a.limit is None:
        table.to_csv(OUT_CSV, index=False)
        print(f"{OUT_CSV.name} 저장")
    else:
        print("(--limit 사용: 파일은 저장하지 않았습니다)")


if __name__ == "__main__":
    main()
