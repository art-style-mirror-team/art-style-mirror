"""data/images에 없는 이미지를 데이터셋에서 받아 저장한다. meta.csv·embeddings.npy는 건드리지 않는다.

meta.csv의 id는 데이터셋의 행 번호(6자리)다. 그 행의 이미지를 받아 긴 변 512px로 줄여
meta.csv의 path 위치에 저장한다(build_index.py의 meta 단계와 같은 처리).
받은 뒤 몇 장을 다시 임베딩해 artifacts/embeddings.npy와 같은 그림인지 확인한다.

사용법:
  python scripts/fetch_images.py --split val            # 검증셋 이미지만 (기본)
  python scripts/fetch_images.py --split val --check 10 # 확인 장수 바꾸기
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build_index import resize_long_side  # 같은 폴더(scripts/)의 모듈

from modules import data as D

MATCH_COS = 0.99  # 받은 이미지의 임베딩과 저장된 임베딩의 코사인이 이 값 이상이어야 같은 그림이다


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "val", "test"], default="val")
    ap.add_argument("--dataset", default="slpkl/wikiart-subsample")
    ap.add_argument("--hf-split", default="train")
    ap.add_argument("--check", type=int, default=5, help="받은 뒤 임베딩으로 확인할 장수")
    a = ap.parse_args()

    from datasets import load_dataset

    idx = D.load_index()
    meta = idx["meta"]
    if meta.attrs.get("fake"):
        sys.exit("실제 색인(artifacts/)이 없어 중단합니다.")
    sub = meta[meta["split"] == a.split]
    todo = sub[[not (D.ROOT / p).exists() for p in sub["path"]]]
    print(f"{a.split} {len(sub)}장 중 없는 이미지 {len(todo)}장")

    if len(todo):
        ds = load_dataset(a.dataset, split=a.hf_split)
        img_col = "image" if "image" in ds.column_names else "img"
        for n, (rid, path) in enumerate(zip(todo["id"], todo["path"], strict=True), 1):
            out = D.ROOT / path
            out.parent.mkdir(parents=True, exist_ok=True)
            im = ds[int(rid)][img_col].convert("RGB")
            resize_long_side(im).save(out, quality=95)
            if n % 100 == 0:
                print(f"  저장 {n}/{len(todo)}")

    # 확인: 저장된 임베딩과 같은 그림인가
    pick = sub.sample(n=min(a.check, len(sub)), random_state=D.SEED)
    sims = []
    for i in pick.index:
        img = np.asarray(Image.open(D.ROOT / meta.loc[i, "path"]).convert("RGB"), dtype=np.uint8)
        sims.append(float(D.embed_image(img) @ idx["emb"][i]))
    print("저장 임베딩과의 코사인:", [round(s, 4) for s in sims])
    if min(sims) < MATCH_COS:
        sys.exit(
            f"일부가 {MATCH_COS} 미만입니다. 데이터셋 버전이 다를 수 있으니 측정하지 말고 알려 주세요."
        )
    print("확인 완료: 색인과 같은 그림입니다.")


if __name__ == "__main__":
    main()
