"""B — `classify.py` 동작 테스트.

- #8 `detect_type()`: CLIP zero-shot 유형 판별
- #13 `similar_works()`: 실제 색인 기준 코사인 검색
- #9 `_knn_logits()`·`_topk_accuracy()`: kNN 가중 투표 판정
- #10 `_centroid_logits()`: 중심점 방식 판정
- #11 `_fit_linear()`·`_linear_logits()` 등: 로지스틱 회귀 판정

`tests/test_smoke.py`는 형식만 검사하므로 동작은 여기서 확인한다. 모델 함수(`data.embed_image`,
`data.embed_text`)는 `tests/conftest.py`가 `tests/fakes.py`의 가짜로 바꿔 끼우므로 실제 CLIP은
내려받지 않는다(`@pytest.mark.model` 없음).
"""

from __future__ import annotations

import json
from contextlib import contextmanager

import numpy as np
import pandas as pd
import pytest

from modules import classify, data

# --- #8 detect_type() ------------------------------------------------------

TYPES = {"photo", "painting", "sketch"}


def _sample_emb() -> np.ndarray:
    """가짜 `data.embed_image`로 만든 결정적 이미지 임베딩."""
    img = np.random.default_rng(0).integers(0, 256, size=(64, 64, 3), dtype=np.uint8)
    return data.embed_image(img)


def test_detect_type_returns_valid_literal():
    # happy path: 반환은 계약이 정한 세 리터럴 중 하나.
    assert classify.detect_type(_sample_emb()) in TYPES


def test_detect_type_deterministic():
    # 같은 입력 → 같은 결과.
    emb = _sample_emb()
    assert classify.detect_type(emb) == classify.detect_type(emb)


def test_detect_type_matches_prompt_class(monkeypatch):
    # 각 유형을 한 축(one-hot)에 몰아주는 가짜로 바꿔, 그 축 벡터를 넣으면 해당 유형이
    # 나오는지 확인한다. 핵심 정확성: 프로토타입·코사인 argmax가 제대로 작동하는가.
    classes = list(classify.TYPE_PROMPTS)

    def stub(texts):
        if isinstance(texts, str):
            texts = [texts]
        rows = []
        for text in texts:
            vec = np.zeros(512, dtype=np.float32)
            cls = next(c for c in classes if text in classify.TYPE_PROMPTS[c])
            vec[classes.index(cls)] = 1.0
            rows.append(vec)
        return np.array(rows, dtype=np.float32)

    monkeypatch.setattr(data, "embed_text", stub)

    for i, cls in enumerate(classes):
        basis = np.zeros(512, dtype=np.float32)
        basis[i] = 1.0
        assert classify.detect_type(basis) == cls


def test_detect_type_scale_invariant():
    # 방향이 같고 크기만 다른 입력은 같은 유형으로 분류된다(코사인 기반).
    emb = _sample_emb()
    assert classify.detect_type(emb) == classify.detect_type(emb * 3.0)


def test_detect_type_nan_input_returns_valid_literal():
    # NaN·inf가 섞인 입력이어도 None이 아니라 세 리터럴 중 하나를 돌려준다(계약).
    emb = np.full(512, np.nan, dtype=np.float32)
    assert classify.detect_type(emb) in TYPES
    emb = _sample_emb().copy()
    emb[0] = np.inf
    assert classify.detect_type(emb) in TYPES


# --- #13 similar_works() ---------------------------------------------------


def _img() -> np.ndarray:
    """가짜 `embed_image`에 넣을 RGB uint8 이미지."""
    return np.random.default_rng(42).integers(0, 256, size=(64, 48, 3), dtype=np.uint8)


def _index(emb_rows: list[list[float]], ids: list[str]) -> dict:
    """monkeypatch용 작은 색인. meta는 계약대로 6개 열을 모두 가진다."""
    emb = np.array(emb_rows, dtype=np.float32)
    meta = pd.DataFrame(
        {
            "id": ids,
            "artist": [f"artist-{i}" for i in ids],
            "style": [f"style-{i}" for i in ids],
            "genre": ["landscape"] * len(ids),
            "path": [f"data/{i}.jpg" for i in ids],
            "split": ["train"] * len(ids),
        }
    )
    return {"emb": emb, "meta": meta}


# FR1 — 색인 전체 기준 코사인 유사도, 점수 내림차순
def test_similar_works_cosine_over_whole_index_descending():
    index = data.load_index()
    emb = data.embed_image(_img())
    works = classify.similar_works(emb, k=5)

    scores = [w["score"] for w in works]
    assert scores == sorted(scores, reverse=True)

    # split으로 거르지 않고 색인 전체에서 찾은 코사인 최댓값(0.95 미만)이 1위여야 한다.
    normalized = index["emb"] / np.linalg.norm(index["emb"], axis=1, keepdims=True)
    cos = normalized @ (emb / np.linalg.norm(emb))
    expected_top = float(cos[cos < classify.NEAR_DUPLICATE].max())
    assert works[0]["score"] == pytest.approx(expected_top, abs=1e-5)


# FR2 — 유사도 0.95 이상(자기 자신/사실상 같은 작품)은 제외
def test_similar_works_excludes_near_duplicates():
    index = data.load_index()
    works = classify.similar_works(index["emb"][7], k=3)
    assert index["meta"].at[7, "id"] not in {w["id"] for w in works}
    assert all(w["score"] < classify.NEAR_DUPLICATE for w in works)


# FR3.1 — 각 원소는 계약의 5개 키만 가진다
def test_similar_works_result_keys():
    works = classify.similar_works(data.embed_image(_img()), k=3)
    assert works
    assert all(set(w) == {"id", "artist", "style", "path", "score"} for w in works)


# FR3.2 — 네이티브 파이썬 타입(numpy 타입이 새어 나오지 않는다)
def test_similar_works_native_python_types():
    w = classify.similar_works(data.embed_image(_img()), k=3)[0]
    assert type(w["id"]) is str
    assert type(w["artist"]) is str
    assert type(w["style"]) is str
    assert type(w["path"]) is str
    assert type(w["score"]) is float


# FR4.1 — k <= 0이면 빈 리스트
def test_similar_works_k_zero_or_negative_returns_empty():
    emb = data.embed_image(_img())
    assert classify.similar_works(emb, k=0) == []
    assert classify.similar_works(emb, k=-1) == []


# FR4.2 — 남은 후보가 k보다 적으면 있는 만큼만 돌려준다(예외 없음)
def test_similar_works_k_exceeds_candidates_returns_all(monkeypatch):
    idx = _index([[0.6, 0.8, 0.0, 0.0], [0.3, float(np.sqrt(0.91)), 0.0, 0.0]], ["X", "Y"])
    monkeypatch.setattr(classify, "load_index", lambda: idx)
    query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

    works = classify.similar_works(query, k=50)
    assert [w["id"] for w in works] == ["X", "Y"]  # 코사인 0.6, 0.3 → 둘 다 반환


# FR4.3 — 동점은 색인 행 오름차순으로 결정적으로 끊는다
def test_similar_works_ties_broken_by_ascending_index(monkeypatch):
    s = float(np.sqrt(0.51))
    idx = _index(
        [[0.7, s, 0.0, 0.0], [0.7, 0.0, s, 0.0], [0.5, float(np.sqrt(0.75)), 0.0, 0.0]],
        ["A", "B", "C"],
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)
    query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

    works = classify.similar_works(query, k=2)
    assert [w["id"] for w in works] == ["A", "B"]  # 코사인 0.7로 동점 → 낮은 행(A)이 먼저
    assert works[0]["score"] == pytest.approx(works[1]["score"])


# FR3.1 — 계약은 "meta 행 순서 = emb 행 순서"(위치)만 보장한다. meta의 DataFrame 인덱스가
# 0..N-1이 아니어도 emb 행 위치에 맞춰 값을 읽어야 한다(라벨 인덱스 .at였다면 여기서 깨진다).
def test_similar_works_reads_by_position_not_label(monkeypatch):
    emb = np.array(
        [
            [0.9, float(np.sqrt(0.19)), 0.0, 0.0],
            [0.6, 0.8, 0.0, 0.0],
            [0.3, float(np.sqrt(0.91)), 0.0, 0.0],
        ],
        dtype=np.float32,
    )
    meta = pd.DataFrame(
        {
            "id": ["P0", "P1", "P2"],
            "artist": ["artist-P0", "artist-P1", "artist-P2"],
            "style": ["style-P0", "style-P1", "style-P2"],
            "genre": ["landscape"] * 3,
            "path": ["data/P0.jpg", "data/P1.jpg", "data/P2.jpg"],
            "split": ["train", "val", "test"],
        },
        index=[10, 20, 30],  # 일부러 0..N-1이 아닌 인덱스
    )
    monkeypatch.setattr(classify, "load_index", lambda: {"emb": emb, "meta": meta})
    query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

    works = classify.similar_works(query, k=1)
    assert [w["id"] for w in works] == ["P0"]  # 코사인 0.9가 1위(행 위치 0)
    assert works[0]["artist"] == "artist-P0"
    assert works[0]["path"] == "data/P0.jpg"


# --- #9 kNN 투표 방식 판정 (_knn_logits·_topk_accuracy) ------------------------------
#
# 작은 가짜 색인을 classify.load_index에 monkeypatch해 동작을 검증한다. 모델 다운로드가 없으므로
# @pytest.mark.model은 쓰지 않는다. 임베딩은 추론을 쉽게 하려고 2차원 벡터를 쓴다(_l2_normalize는
# 차원에 무관하므로 정상 동작한다).


def _knn_index(
    emb_rows: list[list[float]], artists: list[str], styles: list[str], splits: list[str]
) -> dict:
    """#9용 작은 가짜 색인. meta는 계약의 6개 열을 모두 가지고 attrs["fake"]=True."""
    emb = np.array(emb_rows, dtype=np.float32)
    n = len(emb_rows)
    meta = pd.DataFrame(
        {
            "id": [f"w{i}" for i in range(n)],
            "artist": artists,
            "style": styles,
            "genre": ["landscape"] * n,
            "path": [f"data/w{i}.jpg" for i in range(n)],
            "split": splits,
        }
    )
    meta.attrs["fake"] = True
    return {"emb": emb, "meta": meta}


# FR1.1/FR1.5/FR1.7 — 반환 형식 (이름 목록, (n, 이름 수) z), 이름은 색인에서 읽혀 정렬됨
def test_knn_logits_return_shape_and_sorted_names(monkeypatch):
    idx = _knn_index(
        [[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]],
        ["Bob", "Ann", "Bob"],
        ["s1", "s0", "s1"],
        ["train", "train", "train"],
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)
    E = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)

    names, z = classify._knn_logits(E, k=2, by="artist")
    assert names == ["Ann", "Bob"]  # 색인에서 읽어 정렬(개수 고정 아님)
    assert z.shape == (2, 2)
    assert np.all(np.isfinite(z))


# FR1.2 — 이웃은 학습셋에서만 찾는다(val/test 행은 투표에 포함되지 않고 이름 목록에도 없다)
def test_knn_logits_uses_train_only(monkeypatch):
    idx = _knn_index(
        [[0.6, 0.8], [1.0, 0.0], [1.0, 0.0]],
        ["Ann", "Zed", "Zed"],
        ["s0", "s1", "s1"],
        ["train", "val", "test"],
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)

    names, z = classify._knn_logits(np.array([[1.0, 0.0]], np.float32), k=1, by="artist")
    assert names == ["Ann"]  # Zed는 train이 아니므로 이름 목록에 없다
    assert z.shape == (1, 1)
    assert z[0, 0] == pytest.approx(np.log(0.6 + 1e-3), abs=1e-6)  # Ann 투표 = 코사인 0.6


# FR1.3/FR1.4 — 유사도 큰 이웃이 많은 이름의 z가 더 크다(가중 투표 합산)
def test_knn_logits_weighted_vote_accumulates(monkeypatch):
    idx = _knn_index(
        [[1.0, 0.0], [0.8, 0.6], [0.1, float(np.sqrt(0.99))]],
        ["Ann", "Ann", "Bob"],
        ["s0", "s0", "s1"],
        ["train", "train", "train"],
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)

    names, z = classify._knn_logits(np.array([[1.0, 0.0]], np.float32), k=3, by="artist")
    assert z[0, names.index("Ann")] > z[0, names.index("Bob")]
    assert z[0, names.index("Ann")] == pytest.approx(np.log(1.0 + 0.8 + 1e-3), abs=1e-6)


# FR1.4/FR1.5/NFR5 — 음수 유사도 clip → 모든 z 유한, 투표 0인 이름은 log(eps), eps 키워드 동작
def test_knn_logits_clip_negative_and_eps_floor(monkeypatch):
    idx = _knn_index(
        [[1.0, 0.0], [0.0, 1.0]],
        ["Ann", "Bob"],
        ["s0", "s1"],
        ["train", "train"],
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)

    # 질의는 Ann과 코사인 1, Bob과 코사인 0 → Bob 투표 0 → log(기본 eps 1e-3)
    names, z = classify._knn_logits(np.array([[1.0, 0.0]], np.float32), k=2, by="artist")
    assert np.all(np.isfinite(z))
    assert z[0, names.index("Bob")] == pytest.approx(np.log(1e-3), abs=1e-6)

    # 모든 이웃과 음의 코사인 → 전부 clip 0 → 모든 z = log(eps), eps 키워드가 먹힌다
    _, z_neg = classify._knn_logits(np.array([[-1.0, -1.0]], np.float32), k=2, by="artist", eps=0.5)
    assert np.allclose(z_neg, np.log(0.5))


# FR1.8/NFR1 — 이웃 선택 동점은 색인 행 위치가 앞선 쪽을 먼저(안정 정렬)
def test_knn_logits_neighbor_tie_broken_by_position(monkeypatch):
    idx = _knn_index(
        [[1.0, 0.0], [1.0, 0.0]],  # 두 이웃 모두 코사인 1.0으로 동점
        ["Ann", "Bob"],
        ["s0", "s1"],
        ["train", "train"],
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)

    names, z = classify._knn_logits(np.array([[1.0, 0.0]], np.float32), k=1, by="artist")
    assert z[0, names.index("Ann")] == pytest.approx(np.log(1.0 + 1e-3), abs=1e-6)  # 앞선 Ann
    assert z[0, names.index("Bob")] == pytest.approx(np.log(1e-3), abs=1e-6)  # Bob 투표 없음


# FR1.9 — 엣지 순서: k<=0 → ValueError, k 초과 → clamp, n==0 → (names, (0, 이름 수))
def test_knn_logits_edge_order(monkeypatch):
    idx = _knn_index(
        [[1.0, 0.0], [0.0, 1.0]],
        ["Ann", "Bob"],
        ["s0", "s1"],
        ["train", "train"],
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)

    with pytest.raises(ValueError):
        classify._knn_logits(np.array([[1.0, 0.0]], np.float32), k=0, by="artist")

    _, z = classify._knn_logits(np.array([[1.0, 0.0]], np.float32), k=99, by="artist")
    assert z.shape == (1, 2)  # k가 학습셋 크기 초과 → clamp, 오류 없음

    names0, z0 = classify._knn_logits(np.empty((0, 2), np.float32), k=1, by="artist")
    assert names0 == ["Ann", "Bob"]
    assert z0.shape == (0, 2)  # n==0 → 빈 z


# FR1.9 — 학습셋이 비면 n과 무관하게 ValueError(학습셋·k 검사를 n 처리보다 먼저)
def test_knn_logits_empty_train_raises_regardless_of_n(monkeypatch):
    idx = _knn_index(
        [[1.0, 0.0], [0.0, 1.0]],
        ["Ann", "Bob"],
        ["s0", "s1"],
        ["val", "test"],  # train 없음
    )
    monkeypatch.setattr(classify, "load_index", lambda: idx)

    with pytest.raises(ValueError):
        classify._knn_logits(np.array([[1.0, 0.0]], np.float32), k=1, by="artist")
    with pytest.raises(ValueError):  # 입력 0장이어도 학습셋이 비면 ValueError
        classify._knn_logits(np.empty((0, 2), np.float32), k=1, by="artist")


# FR2.2/FR2.4 — dict {k: 정확도} 반환, 상위 선택 동점은 이름순, 미지 label은 오답
def test_topk_accuracy_counts_name_order_tie_and_unknown_label():
    names = ["Ann", "Bob", "Cindy"]
    z = np.array(
        [
            [2.0, 1.0, 0.0],  # 최고 Ann
            [0.0, 1.0, 1.0],  # Bob·Cindy 동점 최고 → 이름순으로 Bob이 Top-1
            [0.0, 0.0, 2.0],  # 최고 Cindy
        ]
    )
    labels = ["Ann", "Bob", "Zed"]  # Zed는 names에 없음 → 오답(오류 아님)
    acc = classify._topk_accuracy(z, names, labels, ks=(1,))
    assert acc == {1: pytest.approx(2 / 3)}  # Ann·Bob 정답, Zed 오답


# FR2.4/FR2.5 — ks 초과 clamp, 행 수≠labels·ks<=0 → ValueError
def test_topk_accuracy_clamp_and_value_errors():
    names = ["Ann", "Bob"]
    z = np.array([[2.0, 1.0], [1.0, 2.0]])
    labels = ["Ann", "Bob"]

    acc = classify._topk_accuracy(z, names, labels, ks=(1, 5))
    assert acc[1] == pytest.approx(1.0)
    assert acc[5] == pytest.approx(1.0)  # ks=5 → 이름 수 2로 clamp, 키는 5 유지

    with pytest.raises(ValueError):  # 행 수 != labels 길이
        classify._topk_accuracy(z, names, ["Ann"], ks=(1,))
    with pytest.raises(ValueError):  # ks<=0
        classify._topk_accuracy(z, names, labels, ks=(0,))


# --- #10 centroid


def _centroid_index(rows: list[tuple]) -> dict:
    """중심점 테스트용 작은 색인. rows는 (id, artist, style, split, emb_row) 튜플 목록.
    meta는 계약대로 6개 열(id, artist, style, genre, path, split)을 모두 가진다."""
    ids = [r[0] for r in rows]
    meta = pd.DataFrame(
        {
            "id": ids,
            "artist": [r[1] for r in rows],
            "style": [r[2] for r in rows],
            "genre": ["landscape"] * len(rows),
            "path": [f"data/{i}.jpg" for i in ids],
            "split": [r[3] for r in rows],
        }
    )
    emb = np.array([r[4] for r in rows], dtype=np.float32)
    return {"emb": emb, "meta": meta}


@contextmanager
def _fake_centroids(monkeypatch, idx: dict):
    """가짜 색인을 끼우고, `_centroids`가 `lru_cache`이므로 전후로 캐시를 비운다."""
    monkeypatch.setattr(classify, "load_index", lambda: idx)
    classify._centroids.cache_clear()
    try:
        yield
    finally:
        classify._centroids.cache_clear()


# FR3.2 — 중심점에는 학습셋(split=="train")만 쓰인다(비학습 행이 섞이면 결과가 달라짐)
def test_centroid_logits_uses_train_split_only(monkeypatch):
    # artist "A": train 2행([1,0,0])과 val 1행([0,1,0]). val이 섞이면 A 중심점이 [0,1,0] 쪽으로 이동.
    idx = _centroid_index(
        [
            ("a1", "A", "sA", "train", [1.0, 0.0, 0.0]),
            ("a2", "A", "sA", "train", [1.0, 0.0, 0.0]),
            ("a3", "A", "sA", "val", [0.0, 1.0, 0.0]),
            ("b1", "B", "sB", "train", [0.0, 0.0, 1.0]),
        ]
    )
    with _fake_centroids(monkeypatch, idx):
        names, z = classify._centroid_logits(np.array([[1.0, 0.0, 0.0]]), "artist", scale=1.0)
        assert names == ["A", "B"]
        # 학습셋만 쓰면 A 중심점은 [1,0,0] → [1,0,0]과 코사인 1.0. val이 섞였다면 ~0.894로 줄어든다.
        assert z[0, names.index("A")] == pytest.approx(1.0)


# FR3.3 — 어떤 중심점에 가장 가까운 입력이면 그 이름의 z가 최댓값(argmax)이다
def test_centroid_logits_nearest_centroid_has_largest_z(monkeypatch):
    idx = _centroid_index(
        [
            ("a", "A", "sA", "train", [1.0, 0.0, 0.0]),
            ("b", "B", "sB", "train", [0.0, 1.0, 0.0]),
            ("c", "C", "sC", "train", [0.0, 0.0, 1.0]),
        ]
    )
    with _fake_centroids(monkeypatch, idx):
        names, z = classify._centroid_logits(np.array([[0.9, 0.1, 0.0]]), "artist")
        assert names[int(np.argmax(z[0]))] == "A"  # A 중심점에 가장 가깝다


# FR3.4 — scale은 z에 선형으로 반영된다(2배 → z 2배)
def test_centroid_logits_scale_is_linear(monkeypatch):
    idx = _centroid_index(
        [
            ("a", "A", "sA", "train", [1.0, 0.0, 0.0]),
            ("b", "B", "sB", "train", [0.0, 1.0, 0.0]),
        ]
    )
    E = np.array([[0.8, 0.6, 0.0]])
    with _fake_centroids(monkeypatch, idx):
        _, z1 = classify._centroid_logits(E, "artist", scale=5.0)
        _, z2 = classify._centroid_logits(E, "artist", scale=10.0)
        assert z2 == pytest.approx(2.0 * z1)


# FR2.1/FR3.5 — 1차원 입력이면 ValueError
def test_centroid_logits_rejects_1d_input(monkeypatch):
    idx = _centroid_index([("a", "A", "sA", "train", [1.0, 0.0, 0.0])])
    with _fake_centroids(monkeypatch, idx), pytest.raises(ValueError):
        classify._centroid_logits(np.array([1.0, 0.0, 0.0]), "artist")


# FR2.2/FR3.5 — 0장 입력이면 예외 없이 (이름 목록, (0, 이름 수) z)를 돌려준다
def test_centroid_logits_zero_rows_returns_empty_z(monkeypatch):
    idx = _centroid_index(
        [
            ("a", "A", "sA", "train", [1.0, 0.0, 0.0]),
            ("b", "B", "sB", "train", [0.0, 1.0, 0.0]),
        ]
    )
    with _fake_centroids(monkeypatch, idx):
        names, z = classify._centroid_logits(np.zeros((0, 3), dtype=np.float32), "artist")
        assert z.shape == (0, len(names))


# FR2.3/FR3.5 — scale <= 0이면 ValueError
def test_centroid_logits_rejects_non_positive_scale(monkeypatch):
    idx = _centroid_index([("a", "A", "sA", "train", [1.0, 0.0, 0.0])])
    with _fake_centroids(monkeypatch, idx):
        E = np.array([[1.0, 0.0, 0.0]])
        with pytest.raises(ValueError):
            classify._centroid_logits(E, "artist", scale=0.0)
        with pytest.raises(ValueError):
            classify._centroid_logits(E, "artist", scale=-1.0)


# --- #11 logreg -------------------------------------------------------------
# 선형 분류기(로지스틱 회귀) `_fit_linear`/`_save_linear`/`_load_linear`/`_linear_logits`
# 동작 테스트. 형식 검사는 `tests/test_smoke.py`가 하므로 건드리지 않는다.


def _linear_index(dim: int = 8) -> dict:
    """train/val 섞인 가짜 색인. 학습셋은 class A(0번 축)·B(1번 축) 두 개,
    검증셋은 학습에 없는 class C(2번 축)로 둬서 "학습셋만 사용"을 확인할 수 있게 한다."""
    rng = np.random.default_rng(0)
    emb_rows: list[np.ndarray] = []
    artist: list[str] = []
    style: list[str] = []
    split: list[str] = []

    def add(axis: int, cls: str, sp: str, n: int) -> None:
        for _ in range(n):
            v = rng.normal(0.0, 0.03, size=dim).astype(np.float32)
            v[axis] += 1.0
            emb_rows.append(v)
            artist.append(cls)
            style.append(f"s{cls}")
            split.append(sp)

    add(0, "A", "train", 6)
    add(1, "B", "train", 6)
    add(2, "C", "val", 4)  # 학습에 없는 라벨: 클래스에 영향 주면 안 됨
    emb = np.array(emb_rows, dtype=np.float32)
    meta = pd.DataFrame(
        {
            "id": [str(i) for i in range(len(artist))],
            "artist": artist,
            "style": style,
            "genre": ["landscape"] * len(artist),
            "path": [f"data/{i}.jpg" for i in range(len(artist))],
            "split": split,
        }
    )
    return {"emb": emb, "meta": meta}


def _biased(dim: int, axis: int) -> np.ndarray:
    """특정 축 쪽으로 치우친 입력 1장 (shape (1, dim))."""
    v = np.zeros((1, dim), dtype=np.float32)
    v[0, axis] = 1.0
    return v


# FR2.1 — 학습셋(train)만으로 학습한다: val 라벨 "C"는 클래스에 들어가지 않는다
def test_fit_linear_uses_train_split_only(monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)

    model = classify._fit_linear("artist")
    assert list(model.classes_) == ["A", "B"]  # "C"(val) 없음

    style_model = classify._fit_linear("style")
    assert list(style_model.classes_) == ["sA", "sB"]  # "sC"(val) 없음


# FR5.4 — 특정 클래스 쪽으로 치우친 입력은 그 이름의 z가 최대
def test_linear_logits_biased_input_argmax(monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)
    model = classify._fit_linear("artist")

    names, z = classify._linear_logits(_biased(8, 0), "artist", model=model)
    assert names[int(np.argmax(z[0]))] == "A"  # 0번 축 → A

    names, z = classify._linear_logits(_biased(8, 1), "artist", model=model)
    assert names[int(np.argmax(z[0]))] == "B"  # 1번 축 → B


# FR3, FR4, NFR1 — 저장→로드 라운드트립 후 로짓이 동일
def test_linear_logits_save_load_roundtrip(tmp_path, monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)
    models = {"artist": classify._fit_linear("artist"), "style": classify._fit_linear("style")}

    path = tmp_path / "linear.pkl"
    classify._save_linear(models, path=path)
    assert path.exists()

    loaded = classify._load_linear(path)
    assert loaded["sklearn_version"] == __import__("sklearn").__version__
    assert loaded["C"] == {"artist": 1.0, "style": 1.0}

    E = _biased(8, 0)
    names_fit, z_fit = classify._linear_logits(E, "artist", model=models["artist"])
    names_load, z_load = classify._linear_logits(E, "artist", model=loaded["artist"])
    assert names_fit == names_load
    assert np.array_equal(z_fit, z_load)


# FR5.5 — 반환 모양: (이름 목록, z), z.shape == (n, 이름 수), 이름 = classes_ 정렬
def test_linear_logits_shape(monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)
    model = classify._fit_linear("artist")

    E = np.concatenate([_biased(8, 0), _biased(8, 1)], axis=0)  # n=2
    names, z = classify._linear_logits(E, "artist", model=model)
    assert names == list(model.classes_) == ["A", "B"]
    assert isinstance(names, list)
    assert z.shape == (2, len(names))  # 이진 분류를 (n, 이름 수)로 맞춤


# FR5.2 — 1차원 입력이면 ValueError
def test_linear_logits_rejects_1d(monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)
    model = classify._fit_linear("artist")

    with pytest.raises(ValueError):
        classify._linear_logits(np.zeros(8, dtype=np.float32), "artist", model=model)


# FR5.3 — 0장 입력이면 (이름 목록, (0, 이름 수))
def test_linear_logits_empty_input(monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)
    model = classify._fit_linear("artist")

    names, z = classify._linear_logits(np.zeros((0, 8), dtype=np.float32), "artist", model=model)
    assert names == ["A", "B"]
    assert z.shape == (0, 2)


# FR4.2 — 없는 경로로 로드하면 알기 쉬운 FileNotFoundError
def test_load_linear_missing_file(tmp_path):
    classify._load_linear.cache_clear()
    missing = tmp_path / "does-not-exist.pkl"
    with pytest.raises(FileNotFoundError) as exc:
        classify._load_linear(missing)
    assert str(missing) in str(exc.value)  # 경로를 알려 준다


# FR5.4, NFR2 (R1) — [0, z]로 쌓은 덕에 softmax(z)가 model.predict_proba와 일치한다
def test_linear_logits_softmax_matches_predict_proba(monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)
    model = classify._fit_linear("artist")  # 2클래스(A, B)

    E = np.concatenate([_biased(8, 0), _biased(8, 1)], axis=0)  # n=2
    _, z = classify._linear_logits(E, "artist", model=model)
    e = np.exp(z - z.max(axis=1, keepdims=True))
    softmax = e / e.sum(axis=1, keepdims=True)
    proba = model.predict_proba(classify._l2_normalize(E))
    assert np.allclose(softmax, proba)


# FR3.1 (R2) — 같은 경로 재저장 시 cache_clear 덕에 새 C가 다시 읽힌다
def test_save_linear_resave_updates_cache(tmp_path, monkeypatch):
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "load_index", _linear_index)
    path = tmp_path / "linear.pkl"

    m1 = {
        "artist": classify._fit_linear("artist", C=1.0),
        "style": classify._fit_linear("style", C=1.0),
    }
    classify._save_linear(m1, path=path)
    assert classify._load_linear(path)["C"] == {"artist": 1.0, "style": 1.0}

    m2 = {
        "artist": classify._fit_linear("artist", C=0.1),
        "style": classify._fit_linear("style", C=0.1),
    }
    classify._save_linear(m2, path=path)
    assert classify._load_linear(path)["C"] == {"artist": 0.1, "style": 0.1}


# --- #12 predict_clip -------------------------------------------------------
# predict_clip()을 #12에서 로지스틱 회귀 방식으로 교체했다. 실제 artifacts/linear.pkl에 쓰지 않고
# 작은 가짜 색인(_linear_index, dim=8)으로 _fit_linear한 모델을 classify._load_linear에 monkeypatch로
# 끼운다. predict_clip은 _linear_logits(E, by)를 model 인자 없이 부르므로 _load_linear()[by]를 쓴다.

DIM = 8


def _fake_linear_models(monkeypatch):
    """`_linear_index`로 학습한 모델을 `classify._load_linear`에 끼운다(실제 파일 미사용).

    predict_clip은 `_linear_logits(E, by)`를 model 인자 없이 부르므로 `_load_linear()[by]`가
    이 모델을 돌려주게 한다. `_load_linear`는 `@lru_cache`라 바꿔 끼우기 전에 캐시를 비운다.
    """
    monkeypatch.setattr(classify, "load_index", _linear_index)
    model = classify._fit_linear("artist")  # classes_ = ["A", "B"]
    classify._load_linear.cache_clear()
    monkeypatch.setattr(classify, "_load_linear", lambda *a, **k: {"artist": model, "style": model})
    return model


# FR3.1 ① — artists·styles 확률이 각각 합 1
def test_predict_clip_probs_sum_to_one(monkeypatch):
    _fake_linear_models(monkeypatch)
    out = classify.predict_clip(_biased(DIM, 0)[0])  # 1차원 (8,)
    assert out["artists"] and out["styles"]
    assert sum(out["artists"].values()) == pytest.approx(1.0)
    assert sum(out["styles"].values()) == pytest.approx(1.0)


# FR3.1 ② — 학습 클래스 쪽으로 치우친 입력의 1위가 그 이름
def test_predict_clip_biased_input_is_top1(monkeypatch):
    _fake_linear_models(monkeypatch)
    out_a = classify.predict_clip(_biased(DIM, 0)[0])
    assert max(out_a["artists"], key=out_a["artists"].get) == "A"  # 0번 축 → A
    out_b = classify.predict_clip(_biased(DIM, 1)[0])
    assert max(out_b["artists"], key=out_b["artists"].get) == "B"  # 1번 축 → B


# FR3.1 ③ — T_clip을 키우면 분포가 평평해진다(1위 확률이 작아진다)
def test_predict_clip_higher_temperature_flattens(monkeypatch):
    _fake_linear_models(monkeypatch)
    emb = _biased(DIM, 0)[0]

    monkeypatch.setattr(
        classify, "load_calibration", lambda: {**classify.DEFAULT_CALIBRATION, "T_clip": 1.0}
    )
    low_t_top = max(classify.predict_clip(emb)["artists"].values())

    monkeypatch.setattr(
        classify, "load_calibration", lambda: {**classify.DEFAULT_CALIBRATION, "T_clip": 100.0}
    )
    high_t_top = max(classify.predict_clip(emb)["artists"].values())

    assert high_t_top < low_t_top  # T가 크면 1위 확률이 작아진다


# FR3.1 ④ — 1차원 (dim,) 입력을 예외 없이 받는다(내부에서 (1, dim)으로 감싼다)
def test_predict_clip_accepts_1d_input(monkeypatch):
    _fake_linear_models(monkeypatch)
    emb = np.zeros(DIM, dtype=np.float32)
    emb[0] = 1.0
    out = classify.predict_clip(emb)  # 예외가 나면 실패
    assert set(out) == {"artists", "styles"}


# FR3.1 ⑤ — 반환 확률 값은 파이썬 float, 이름은 str
def test_predict_clip_returns_native_python_types(monkeypatch):
    _fake_linear_models(monkeypatch)
    out = classify.predict_clip(_biased(DIM, 0)[0])
    for side in ("artists", "styles"):
        assert all(type(p) is float for p in out[side].values())
        assert all(type(n) is str for n in out[side])


# FR3.2 — 저장된 sklearn_version이 현재와 다르면 _load_linear가 경고를 남긴다(로드는 성공)
def test_load_linear_warns_on_sklearn_version_mismatch(tmp_path, monkeypatch):
    import joblib

    monkeypatch.setattr(classify, "load_index", _linear_index)
    models = {"artist": classify._fit_linear("artist"), "style": classify._fit_linear("style")}
    path = tmp_path / "linear.pkl"
    classify._save_linear(models, path=path)

    # 저장된 payload의 sklearn_version만 현재와 다른 값으로 바꿔 다시 저장한다.
    payload = joblib.load(path)
    payload["sklearn_version"] = "0.0.0-test"
    joblib.dump(payload, path)

    classify._load_linear.cache_clear()
    with pytest.warns(UserWarning, match="scikit-learn"):
        loaded = classify._load_linear(path)
    assert loaded["artist"] is not None  # 경고가 나도 로드는 성공한다
    classify._load_linear.cache_clear()


# --- #14 온도 보정 (_nll · _fit_temperature · _ece · _save_calibration) -----------------
# 순수 수치 함수라 모델 로드가 없다. _save_calibration은 tmp_path로 CALIBRATION_PATH를
# monkeypatch해 실제 artifacts/calibration.json을 건드리지 않는다.

CALIB_FUNCS = [classify._nll, classify._ece]  # (z, labels, names, T) 동일 시그니처


# FR1 / BR1.1~BR1.3 — T=1 손계산 NLL(softmax=[0.75,0.25]) 일치, 미지 라벨은 -log(EPS)(발산 안 함)
def test_nll_hand_calculation_and_unknown_label_floor():
    z = np.array([[np.log(3.0), 0.0], [np.log(3.0), 0.0]])
    expected = (-np.log(0.75) - np.log(0.25)) / 2
    assert classify._nll(z, ["A", "B"], ["A", "B"], 1.0) == pytest.approx(expected, abs=1e-9)
    floored = classify._nll(np.array([[0.0, 0.0]]), ["Z"], ["A", "B"], 1.0)
    assert floored == pytest.approx(-np.log(classify.CALIB_EPS), abs=1e-6)


# BR1.4 — T<=0·비유한 → ValueError 조기 실패(_nll·_ece 공통)
@pytest.mark.parametrize("func", CALIB_FUNCS)
@pytest.mark.parametrize("bad_t", [0.0, -1.0, np.inf, -np.inf, np.nan])
def test_calib_rejects_non_positive_or_nonfinite_temperature(func, bad_t):
    with pytest.raises(ValueError):
        func(np.zeros((2, 2)), ["A", "B"], ["A", "B"], bad_t)


# BR1.1·BR3.4 — n==0·행수 불일치 → ValueError(_nll·_ece 공통)
@pytest.mark.parametrize("func", CALIB_FUNCS)
def test_calib_rejects_empty_and_length_mismatch(func):
    with pytest.raises(ValueError):
        func(np.zeros((0, 2)), [], ["A", "B"], 1.0)
    with pytest.raises(ValueError):
        func(np.zeros((2, 2)), ["A"], ["A", "B"], 1.0)


# FR2.1·FR2.3 / BR2.1 — 반환 T가 격자 안·[0.5,5.0]이고 격자 최소 NLL이다
def test_fit_temperature_returns_grid_minimum_in_range():
    names = ["A", "B", "C"]
    z = np.random.default_rng(0).normal(size=(30, 3))
    labels = [names[i % 3] for i in range(30)]
    with pytest.warns(UserWarning, match="가장자리"):
        t = classify._fit_temperature(z, labels, names)
    grid = [round(0.5 + 0.05 * i, 2) for i in range(91)]
    assert 0.5 <= t <= 5.0 and t in grid
    nlls = [classify._nll(z, labels, names, g) for g in grid]
    assert classify._nll(z, labels, names, t) == pytest.approx(min(nlls), abs=1e-12)


# FR2 / BR2.1 — 과신 입력(절반만 정답)은 T>1로 완화돼 NLL이 준다
def test_fit_temperature_softens_overconfident_logits():
    names = ["A", "B"]
    z = np.tile([5.0, 0.0], (10, 1))  # 전부 A로 과신
    labels = ["A"] * 5 + ["B"] * 5  # 실제로는 절반만 A
    with pytest.warns(UserWarning, match="가장자리"):
        t = classify._fit_temperature(z, labels, names)
    assert t > 1.0
    assert classify._nll(z, labels, names, t) <= classify._nll(z, labels, names, 1.0)


# FR2.2 / BR2.2 — NLL 동률(균등 로짓)이면 가장 작은 T(0.5), 격자 끝이라 경고 허용
def test_fit_temperature_tie_returns_smallest_t():
    names = ["A", "B", "C"]
    z = np.zeros((5, 3))  # 균등 softmax → 전 격자 동률
    labels = [names[i % 3] for i in range(5)]
    with pytest.warns(UserWarning, match="가장자리"):
        t = classify._fit_temperature(z, labels, names)
    assert t == 0.5


# FR2.1 / BR2.4 — 과신 입력의 최적 T가 격자 끝(5.0)이면 가장자리 경고를 낸다
def test_fit_temperature_warns_at_grid_edge():
    names = ["A", "B"]
    z = np.tile([50.0, 0.0], (10, 1))  # 극단 과신 → 최적 T=5.0
    labels = ["A"] * 5 + ["B"] * 5
    with pytest.warns(UserWarning, match="가장자리"):
        t = classify._fit_temperature(z, labels, names)
    assert t == 5.0  # 경고와 무관하게 값은 그대로 반환


# FR3 / BR3.1·BR3.3 — 완전 보정(신뢰도=정확도)된 입력은 ECE≈0
def test_ece_near_zero_for_perfectly_calibrated():
    logit = np.log(0.95 / 0.05)  # softmax=[0.95,0.05] → conf 0.95, 전부 마지막 구간
    z = np.tile([logit, 0.0], (20, 1))
    labels = ["A"] * 19 + ["B"] * 1  # 정확도 19/20 = 0.95 = 평균 신뢰도
    ece, bins = classify._ece(z, labels, ["A", "B"], 1.0)
    assert ece == pytest.approx(0.0, abs=1e-9)
    assert bins[9]["count"] == 20
    assert bins[9]["mean_confidence"] == pytest.approx(0.95, abs=1e-9)
    assert bins[9]["accuracy"] == pytest.approx(0.95, abs=1e-9)


# FR3.2 / BR3.2 — conf==1.0은 마지막(10번째) 구간에 들어간다
def test_ece_confidence_one_goes_to_last_bin():
    z = np.array([[0.0, -np.inf]])  # softmax=[1.0,0.0] → conf 정확히 1.0
    ece, bins = classify._ece(z, ["A"], ["A", "B"], 1.0)
    assert bins[9]["count"] == 1
    assert bins[9]["mean_confidence"] == pytest.approx(1.0)
    assert bins[9]["accuracy"] == pytest.approx(1.0)
    assert ece == pytest.approx(0.0)  # conf 1.0 = 정확도 1.0


# FR3.1·FR3.3 / BR3.1·BR3.3 — 구간 10개, count 합 = n, BinStat 키 형식
def test_ece_bin_structure_and_count_sum():
    names = ["A", "B", "C"]
    z = np.random.default_rng(1).normal(size=(50, 3))
    labels = [names[i % 3] for i in range(50)]
    ece, bins = classify._ece(z, labels, names, 1.3)
    assert len(bins) == 10
    assert sum(b["count"] for b in bins) == 50
    assert all(set(b) == {"lower", "upper", "mean_confidence", "accuracy", "count"} for b in bins)
    assert bins[0]["lower"] == pytest.approx(0.0) and bins[0]["upper"] == pytest.approx(0.1)
    assert 0.0 <= ece <= 1.0


# FR4.1 / BR4.1 — 기존 키(w·method)를 보존하며 T_clip만 갱신한다
def test_save_calibration_preserves_other_keys(tmp_path, monkeypatch):
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps({"w": 0.8, "method": "x"}), encoding="utf-8")
    monkeypatch.setattr(classify, "CALIBRATION_PATH", path)
    classify._save_calibration(T_clip=1.7)
    assert json.loads(path.read_text(encoding="utf-8")) == {"w": 0.8, "method": "x", "T_clip": 1.7}


# FR4.1·FR4.3 / BR4.1 — 파일(상위 폴더 포함)이 없으면 만들고, 넘긴 키만 쓴다
def test_save_calibration_creates_file_when_missing(tmp_path, monkeypatch):
    path = tmp_path / "nested" / "calibration.json"
    monkeypatch.setattr(classify, "CALIBRATION_PATH", path)
    classify._save_calibration(T_clip=2.0)
    assert path.exists()
    assert json.loads(path.read_text(encoding="utf-8")) == {"T_clip": 2.0}


# FR4.1 / BR4.2 — 손상 JSON·비-dict는 덮어쓰지 않고 ValueError
def test_save_calibration_corrupt_or_non_dict_raises(tmp_path, monkeypatch):
    path = tmp_path / "calibration.json"
    monkeypatch.setattr(classify, "CALIBRATION_PATH", path)
    path.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError):
        classify._save_calibration(T_clip=1.0)
    assert path.read_text(encoding="utf-8") == "{not valid json"  # 덮어쓰지 않았다
    path.write_text("[1, 2, 3]", encoding="utf-8")  # 파싱되나 최상위가 dict 아님
    with pytest.raises(ValueError):
        classify._save_calibration(T_clip=1.0)
    assert path.read_text(encoding="utf-8") == "[1, 2, 3]"


# BR4.4 — 0 이하·비유한 T_clip/T_cv는 ValueError, 파일을 건드리지 않는다
@pytest.mark.parametrize("bad_t", [0.0, -1.0, float("inf"), float("nan")])
def test_save_calibration_rejects_invalid_temperature(tmp_path, monkeypatch, bad_t):
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps({"w": 0.8}), encoding="utf-8")
    monkeypatch.setattr(classify, "CALIBRATION_PATH", path)
    with pytest.raises(ValueError):
        classify._save_calibration(T_clip=bad_t)
    assert json.loads(path.read_text(encoding="utf-8")) == {"w": 0.8}  # 미변경
    with pytest.raises(ValueError):  # T_cv도 같은 검사
        classify._save_calibration(T_cv=bad_t)
    assert json.loads(path.read_text(encoding="utf-8")) == {"w": 0.8}


# BR4.5 — 저장한 JSON 파일 끝에 줄바꿈 하나를 둔다
def test_save_calibration_file_ends_with_newline(tmp_path, monkeypatch):
    path = tmp_path / "calibration.json"
    monkeypatch.setattr(classify, "CALIBRATION_PATH", path)
    classify._save_calibration(T_clip=1.4)
    assert path.read_text(encoding="utf-8").endswith("\n")
