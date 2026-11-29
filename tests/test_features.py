from __future__ import annotations

import cv2
import numpy as np
import pytest

from modules import features

LINE_FEATURES = (
    "edge_density",
    "direction",
    "straight_ratio",
    "roughness",
    "stroke_length",
)


def _geometric_image(size: int = 256) -> np.ndarray:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    for position in range(24, size, 32):
        cv2.line(image, (position, 8), (position, size - 8), (255, 255, 255), 2)
        cv2.line(image, (8, position), (size - 8, position), (255, 255, 255), 2)
    return image


def _parallel_line_image(angle_degrees: float = 0, size: int = 256) -> np.ndarray:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    angle = np.deg2rad(angle_degrees)
    direction = np.array([np.cos(angle), np.sin(angle)])
    normal = np.array([-direction[1], direction[0]])
    center = np.array([(size - 1) / 2, (size - 1) / 2])
    for offset in range(-size // 2, size // 2 + 1, 24):
        start = np.rint(center + offset * normal - size * direction).astype(int)
        end = np.rint(center + offset * normal + size * direction).astype(int)
        cv2.line(image, tuple(start), tuple(end), (255, 255, 255), 2)
    return image


def _multi_direction_segments_image(size: int = 256) -> np.ndarray:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    angles = (0, 45, 90, 135)
    length = 20
    for row, y in enumerate(range(24, size - 16, 32)):
        for col, x in enumerate(range(24, size - 16, 32)):
            angle = np.deg2rad(angles[(row + col) % len(angles)])
            delta = np.array([np.cos(angle), np.sin(angle)]) * (length / 2)
            start = np.rint([x, y] - delta).astype(int)
            end = np.rint([x, y] + delta).astype(int)
            cv2.line(image, tuple(start), tuple(end), (255, 255, 255), 2)
    return image


def _curved_stroke_image(size: int = 256) -> np.ndarray:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    for y in range(20, size - 20, 32):
        for x in range(20, size - 20, 32):
            cv2.ellipse(image, (x, y), (8, 8), 0, 20, 320, (255, 255, 255), 2)
            cv2.line(image, (x + 8, y + 8), (x + 14, y + 12), (255, 255, 255), 2)
    return image


def test_line_features_are_floats_in_unit_interval():
    result = features.extract_features(_geometric_image())

    for name in LINE_FEATURES:
        assert type(result[name]) is float
        assert 0.0 <= result[name] <= 1.0


def test_direction_is_high_for_parallel_lines():
    result = features.extract_features(_parallel_line_image())

    assert result["direction"] >= 0.8


def test_direction_is_lower_for_lines_in_multiple_directions():
    parallel = features.extract_features(_parallel_line_image())
    varied = features.extract_features(_multi_direction_segments_image())

    assert varied["direction"] < parallel["direction"] - 0.3


def test_direction_is_continuous_across_horizontal_angle_boundary():
    positive = features.extract_features(_parallel_line_image(angle_degrees=3))
    negative = features.extract_features(_parallel_line_image(angle_degrees=-3))

    assert abs(positive["direction"] - negative["direction"]) < 0.05


def test_straight_ratio_separates_geometric_lines_from_curved_strokes():
    geometric = features.extract_features(_geometric_image())
    curved = features.extract_features(_curved_stroke_image())

    assert geometric["straight_ratio"] >= curved["straight_ratio"] + 0.20


def test_line_features_are_calculated_for_grayscale_sketches():
    sketch = cv2.cvtColor(_curved_stroke_image(), cv2.COLOR_RGB2GRAY)
    sketch = np.repeat(sketch[:, :, np.newaxis], 3, axis=2)

    gray_result = features.extract_features(sketch, gray=True)
    color_mode_result = features.extract_features(sketch, gray=False)

    assert all(type(gray_result[name]) is float for name in LINE_FEATURES)
    assert all(0.0 <= gray_result[name] <= 1.0 for name in LINE_FEATURES)
    assert gray_result["edge_density"] > 0.0
    assert all(gray_result[name] == color_mode_result[name] for name in LINE_FEATURES)


def test_uniform_image_returns_finite_zero_line_features():
    image = np.full((128, 128, 3), 127, dtype=np.uint8)
    result = features.extract_features(image)

    for name in LINE_FEATURES:
        assert np.isfinite(result[name])
        assert type(result[name]) is float
        assert result[name] == 0.0


def _sketch_image(
    light: tuple[int, int, int] = (235, 215, 175), shape: tuple[int, int] = (240, 320)
) -> np.ndarray:
    height, width = shape
    img = np.empty((height, width, 3), dtype=np.uint8)
    img[:] = light
    line = tuple(np.rint(np.array(light) * 0.3).astype(np.uint8).tolist())
    for y in range(20, height, max(24, height // 7)):
        cv2.line(img, (10, y), (width - 10, min(height - 1, y + 20)), line, 2)
    cv2.ellipse(img, (width // 2, height // 2), (width // 4, height // 4), 0, 0, 300, line, 2)
    return img


def _add_noise(img: np.ndarray, sigma: float, seed: int) -> np.ndarray:
    noise = np.random.default_rng(seed).normal(0, sigma, img.shape)
    return np.clip(img.astype(np.float32) + noise, 0, 255).astype(np.uint8)


@pytest.mark.parametrize("light", [(235, 215, 175), (240, 200, 140), (225, 230, 240)])
def test_preprocess_neutralizes_full_frame_sketches(light):
    out = features.preprocess_input(_sketch_image(light))

    assert features.is_grayscale(out)


def test_preprocess_neutralizes_sketch_with_uneven_light_and_noise():
    img = _sketch_image()
    img[:, img.shape[1] // 2 :] = (img[:, img.shape[1] // 2 :].astype(np.float32) * 0.75).astype(
        np.uint8
    )

    out = features.preprocess_input(_add_noise(img, sigma=4, seed=10))

    assert features.is_grayscale(out)


def test_preprocess_neutralizes_noisy_4000px_sketch():
    img = cv2.resize(_sketch_image(shape=(512, 640)), (4000, 3200), interpolation=cv2.INTER_CUBIC)

    out = features.preprocess_input(_add_noise(img, sigma=4, seed=11))

    assert features.is_grayscale(out)


def test_preprocess_neutralizes_sketch_on_desk():
    img = np.full((280, 360, 3), (70, 55, 40), dtype=np.uint8)
    img[35:245, 45:315] = _sketch_image(shape=(210, 270))

    out = features.preprocess_input(img)

    assert features.is_grayscale(out)


def test_preprocess_keeps_grayscale_input_grayscale():
    gray = np.full((240, 320), 230, dtype=np.uint8)
    cv2.line(gray, (20, 20), (300, 220), 50, 3)

    out = features.preprocess_input(gray)

    assert features.is_grayscale(out)


def test_preprocess_crops_paper_and_neutralizes_white_balance():
    img = np.full((240, 320, 3), [25, 35, 45], dtype=np.uint8)
    img[30:210, 50:270] = [230, 210, 190]
    img[85:90, 90:230] = [69, 63, 57]
    img[130:135, 90:230] = [69, 63, 57]
    original = img.copy()

    out = features.preprocess_input(img)

    assert out.shape[1] == 512
    assert out.shape[0] / out.shape[1] == pytest.approx(180 / 220, abs=0.01)
    corner = out[10, 10].astype(int)
    assert corner.min() > 200
    assert corner.max() - corner.min() <= 2
    assert np.array_equal(img, original)


def test_preprocess_crops_low_light_paper_from_desk_background():
    img = np.full((300, 420, 3), (100, 70, 40), dtype=np.uint8)
    img[15:285, 20:400] = (145, 142, 135)
    cv2.line(img, (40, 70), (370, 220), (43, 43, 41), 3)

    out = features.preprocess_input(img)

    assert features.is_grayscale(out)


def test_preprocess_without_paper_keeps_image_bounds():
    img = np.full((300, 400, 3), [100, 10, 120], dtype=np.uint8)

    out = features.preprocess_input(img)

    assert out.shape == (384, 512, 3)
    assert np.array_equal(out[0, 0], [100, 10, 120])


@pytest.mark.parametrize(
    "color",
    [
        [100, 110, 120],
        [150, 165, 184],
        [239, 224, 169],
        [234, 200, 184],
        [255, 0, 0],
        [255, 255, 0],
    ],
)
def test_preprocess_preserves_uniform_nonpaper_colors(color):
    img = np.full((300, 400, 3), color, dtype=np.uint8)

    out = features.preprocess_input(img)

    assert np.array_equal(out, np.full_like(out, color))
    assert not features.is_grayscale(out)


def test_preprocess_preserves_grayscale_after_paper_crop():
    img = np.full((240, 320), 35, dtype=np.uint8)
    img[30:210, 50:270] = 235
    img[70:170, 90:230] = 40

    out = features.preprocess_input(img)

    assert out.shape[1] == 512
    assert np.array_equal(out[:, :, 0], out[:, :, 1])
    assert np.array_equal(out[:, :, 1], out[:, :, 2])


def _pastel_landscape(shape: tuple[int, int]) -> np.ndarray:
    height, width = shape
    img = np.empty((height, width, 3), dtype=np.uint8)
    img[: height // 3] = (230, 195, 205)
    img[height // 3 : 2 * height // 3] = (190, 220, 238)
    img[2 * height // 3 :] = (195, 225, 190)
    for x in range(width // 8, width, width // 6):
        cv2.line(img, (x, height), (x + width // 10, height // 3), (65, 60, 55), 4)
    return img


@pytest.mark.parametrize(
    "shape,uneven_light,noise",
    [((512, 512), False, 0), ((2048, 2048), False, 0), ((512, 512), True, 4)],
)
def test_preprocess_preserves_colored_pastel_landscape(shape, uneven_light, noise):
    img = _pastel_landscape(shape)
    if uneven_light:
        img[:, img.shape[1] // 2 :] = (
            img[:, img.shape[1] // 2 :].astype(np.float32) * 0.75
        ).astype(np.uint8)
    img = _add_noise(img, sigma=noise, seed=12) if noise else img
    expected = (
        img
        if max(shape) == features.LONG_SIDE
        else cv2.resize(
            img,
            (
                round(shape[1] * features.LONG_SIDE / max(shape)),
                round(shape[0] * features.LONG_SIDE / max(shape)),
            ),
            interpolation=cv2.INTER_AREA,
        )
    )

    out = features.preprocess_input(img)

    assert not features.is_grayscale(out)
    assert np.array_equal(out, expected)


@pytest.mark.parametrize("noise", [0, 3])
def test_preprocess_preserves_colored_watercolor_with_outline(noise):
    img = np.full((320, 320, 3), (250, 250, 250), dtype=np.uint8)
    cv2.circle(img, (100, 140), 65, (235, 190, 205), -1)
    cv2.circle(img, (220, 145), 65, (185, 215, 235), -1)
    cv2.ellipse(img, (160, 155), (130, 105), 0, 0, 360, (50, 45, 40), 3)
    if noise:
        img = _add_noise(img, sigma=noise, seed=13)

    out = features.preprocess_input(img)

    assert not features.is_grayscale(out)


@pytest.mark.parametrize("art", ["pens", "apple", "random"])
def test_preprocess_keeps_color_illustrations_colored(art):
    if art == "pens":
        img = np.full((300, 400, 3), (250, 250, 250), dtype=np.uint8)
        cv2.line(img, (30, 50), (360, 250), (230, 25, 35), 18)
        cv2.line(img, (30, 250), (360, 50), (20, 60, 235), 18)
    elif art == "apple":
        img = np.full((300, 400, 3), (245, 235, 215), dtype=np.uint8)
        cv2.ellipse(img, (200, 175), (85, 95), 0, 0, 360, (220, 35, 40), -1)
        cv2.line(img, (200, 85), (210, 55), (55, 100, 40), 8)
    else:
        img = np.random.default_rng(14).integers(0, 256, (300, 400, 3), dtype=np.uint8)

    out = features.preprocess_input(img)

    assert not features.is_grayscale(out)


def test_color_features_differ_between_bright_and_dark_images():
    bright = np.empty((40, 40, 3), dtype=np.uint8)
    bright[:20, :20] = [255, 200, 50]
    bright[:20, 20:] = [255, 100, 30]
    bright[20:, :20] = [220, 80, 40]
    bright[20:, 20:] = [255, 230, 100]

    dark = np.full((40, 40, 3), [20, 22, 24], dtype=np.uint8)
    dark[:4, :4] = [30, 32, 34]

    bright_features = features.extract_features(bright)
    dark_features = features.extract_features(dark)
    color_keys = ("brightness", "contrast", "saturation", "warmth", "color_diversity", "palette")

    assert all(bright_features[key] != dark_features[key] for key in color_keys)
    assert bright_features["brightness"] > dark_features["brightness"]
    assert bright_features["contrast"] > dark_features["contrast"]
    assert bright_features["saturation"] > dark_features["saturation"]
    assert bright_features["warmth"] > dark_features["warmth"]
    assert bright_features["color_diversity"] > dark_features["color_diversity"]


def _synthetic_profiles() -> dict[str, dict[str, tuple[float, float]]]:
    """판별력이 높은 특징과 약한 특징(contrast)이 섞인 테스트용 프로필."""
    base_a = {
        "brightness": (0.20, 0.05),
        "contrast": (0.50, 0.20),
        "saturation": (0.20, 0.05),
        "warmth": (0.30, 0.05),
        "color_diversity": (0.25, 0.05),
        "edge_density": (0.15, 0.04),
        "direction": (0.20, 0.05),
        "straight_ratio": (0.10, 0.04),
        "roughness": (0.20, 0.05),
        "stroke_length": (0.15, 0.04),
    }
    base_b = {
        "brightness": (0.80, 0.05),
        "contrast": (0.52, 0.20),  # 피셔 점수 0.0025 (< 0.10)
        "saturation": (0.80, 0.05),
        "warmth": (0.75, 0.05),
        "color_diversity": (0.80, 0.05),
        "edge_density": (0.70, 0.04),
        "direction": (0.80, 0.05),
        "straight_ratio": (0.85, 0.04),
        "roughness": (0.75, 0.05),
        "stroke_length": (0.70, 0.04),
    }
    return {"Artist A": base_a, "Artist B": base_b}


def test_compute_fisher_scores_separates_strong_and_weak_features():
    profiles = _synthetic_profiles()
    scores = features.compute_fisher_scores(profiles)

    assert scores["contrast"] < features.FISHER_THRESHOLD
    assert scores["brightness"] > features.FISHER_THRESHOLD
    assert scores["straight_ratio"] > features.FISHER_THRESHOLD


def test_select_features_excludes_weak_features_and_respects_gray():
    profiles = _synthetic_profiles()

    color_selected = features.select_features(profiles, gray=False)
    gray_selected = features.select_features(profiles, gray=True)

    assert "contrast" not in color_selected
    assert "brightness" in color_selected
    assert set(gray_selected) == set(LINE_FEATURES)


def test_select_features_falls_back_when_all_features_below_threshold():
    identical = {
        "Artist A": {f: (0.5, 0.2) for f in features.NUMERIC_FEATURES},
        "Artist B": {f: (0.5, 0.2) for f in features.NUMERIC_FEATURES},
    }

    assert features.select_features(identical, gray=False) == list(features.NUMERIC_FEATURES)
    assert features.select_features(identical, gray=True) == list(LINE_FEATURES)


def test_predict_cv_returns_valid_probabilities_and_ignores_weak_features():
    profiles = _synthetic_profiles()
    sample = {
        f: profiles["Artist A"][f][0] * 0.52 + profiles["Artist B"][f][0] * 0.48
        for f in features.NUMERIC_FEATURES
    }
    sample_extreme_contrast = {**sample, "contrast": 9.9}

    probs_base = features.predict_cv(sample, temperature=1.0, profiles=profiles)
    probs_extreme = features.predict_cv(sample_extreme_contrast, temperature=1.0, profiles=profiles)
    probs_unfiltered = features.predict_cv(
        sample_extreme_contrast, temperature=1.0, fisher_threshold=0.0, profiles=profiles
    )

    assert set(probs_base) == {"Artist A", "Artist B"}
    assert all(type(v) is float and 0.0 <= v <= 1.0 for v in probs_base.values())
    assert sum(probs_base.values()) == pytest.approx(1.0)
    assert probs_base["Artist A"] > probs_base["Artist B"]
    assert probs_base == pytest.approx(probs_extreme)
    assert probs_unfiltered["Artist A"] != pytest.approx(probs_base["Artist A"], abs=1e-3)


def test_predict_cv_grayscale_ignores_color_features():
    profiles = _synthetic_profiles()
    sample_a = {f: profiles["Artist A"][f][0] for f in features.NUMERIC_FEATURES}
    sample_color_flipped = {
        **sample_a,
        **{f: profiles["Artist B"][f][0] for f in features.COLOR_FEATURES},
    }

    probs_original = features.predict_cv(sample_a, gray=True, profiles=profiles)
    probs_flipped = features.predict_cv(sample_color_flipped, gray=True, profiles=profiles)

    assert probs_original["Artist A"] > probs_original["Artist B"]
    assert probs_original == pytest.approx(probs_flipped)


def test_predict_cv_temperature_sharpness_and_validation():
    profiles = _synthetic_profiles()
    sample = {
        f: profiles["Artist A"][f][0] * 0.52 + profiles["Artist B"][f][0] * 0.48
        for f in features.NUMERIC_FEATURES
    }

    sharp = features.predict_cv(sample, temperature=0.5, profiles=profiles)
    flat = features.predict_cv(sample, temperature=2.0, profiles=profiles)

    assert sharp["Artist A"] > flat["Artist A"]
    with pytest.raises(ValueError):
        features.predict_cv(sample, temperature=0.0, profiles=profiles)


def test_predict_cv_integrates_with_loaded_profiles():
    feats = features.extract_features(_geometric_image())
    probs = features.predict_cv(feats, gray=False)

    assert len(probs) == len(features.load_profiles())
    assert sum(probs.values()) == pytest.approx(1.0)
    assert all(np.isfinite(v) and v >= 0.0 for v in probs.values())
    if features.PROFILES_PATH.exists():
        selected = features.select_features(features.load_profiles(), gray=False)
        assert "contrast" not in selected


def test_predict_cv_reads_temperature_from_calibration_file(tmp_path, monkeypatch):
    profiles = _synthetic_profiles()
    sample = {
        f: profiles["Artist A"][f][0] * 0.52 + profiles["Artist B"][f][0] * 0.48
        for f in features.NUMERIC_FEATURES
    }
    missing_cal = tmp_path / "missing_calibration.json"
    monkeypatch.setattr(features, "CALIBRATION_PATH", missing_cal)

    default_probs = features.predict_cv(sample, profiles=profiles)
    unit_probs = features.predict_cv(sample, temperature=1.0, profiles=profiles)
    assert default_probs == pytest.approx(unit_probs)

    cal_file = tmp_path / "calibration.json"
    cal_file.write_text('{"T_clip": 1.2, "T_cv": 0.4, "w": 0.8}', encoding="utf-8")
    monkeypatch.setattr(features, "CALIBRATION_PATH", cal_file)

    loaded_probs = features.predict_cv(sample, profiles=profiles)
    explicit_probs = features.predict_cv(sample, temperature=0.4, profiles=profiles)
    assert loaded_probs == pytest.approx(explicit_probs)
    assert loaded_probs["Artist A"] > unit_probs["Artist A"]


def test_predict_cv_log_sigma_penalizes_high_variance_artist():
    tight = {f: (0.5, 0.1) for f in features.NUMERIC_FEATURES}
    wide = {f: (0.5, 2.0) for f in features.NUMERIC_FEATURES}
    tight["contrast"] = (0.5, 1.0)
    wide["contrast"] = (0.51, 1.0)
    profiles = {"Tight Artist": tight, "Wide Artist": wide}
    sample = {f: 0.5 for f in features.NUMERIC_FEATURES}

    probs = features.predict_cv(sample, temperature=1.0, profiles=profiles)
    assert probs["Tight Artist"] > probs["Wide Artist"]
