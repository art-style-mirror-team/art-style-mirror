"""scripts/measure_stability.py의 변형 함수와 유지 비율 계산 검사 (모델 없이)."""

import importlib.util
from pathlib import Path

import numpy as np

_SPEC = importlib.util.spec_from_file_location(
    "measure_stability", Path(__file__).resolve().parent.parent / "scripts" / "measure_stability.py"
)
S = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(S)


def _img():
    rng = np.random.default_rng(0)
    return rng.integers(30, 200, size=(60, 80, 3), dtype=np.uint8)


def test_variants_keep_format():
    img = _img()
    for name, fn in S.VARIANTS.items():
        out = fn(img)
        assert out.dtype == np.uint8 and out.ndim == 3 and out.shape[2] == 3, name


def test_brightness_direction_and_clip():
    img = _img()
    assert S.VARIANTS["밝기 +10%"](img).mean() > img.mean()
    assert S.VARIANTS["밝기 -10%"](img).mean() < img.mean()
    assert S.brightness(np.full((4, 4, 3), 250, np.uint8), 1.1).max() == 255


def test_rotate_keeps_size_and_crop_shrinks():
    img = _img()
    assert S.rotate(img).shape == img.shape
    c = S.crop_edges(img)
    assert c.shape[0] < img.shape[0] and c.shape[1] < img.shape[1]


def test_keep_table_counts():
    top1 = {m: {"원본": ["a", "b", "c", "d"]} for m in S.METHODS}
    for m in S.METHODS:
        for i, name in enumerate(S.VARIANTS):
            top1[m][name] = ["a", "b", "c", "d"] if i == 0 else ["a", "b", "x", "x"]
    dup = np.array([False, False, True, True])
    t = S.keep_table(top1, dup)
    first = t[(t["method"] == "clip") & (t["variant"] == "밝기 +10%")].iloc[0]
    other = t[(t["method"] == "clip") & (t["variant"] == "밝기 -10%")].iloc[0]
    assert first["keep_ratio"] == 1.0 and other["keep_ratio"] == 0.5
    assert other["n_excl_dup"] == 2 and other["keep_ratio_excl_dup"] == 1.0
