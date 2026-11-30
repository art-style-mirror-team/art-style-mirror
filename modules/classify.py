"""B — 판정·융합 (담당: 홍예원).

1일차 스텁: contracts/interfaces.md와 똑같은 모양의 가짜 결과를 돌려준다.
가짜 색인(load_index)의 학습셋 중심점으로 확률을 만들기 때문에 형식뿐 아니라 흐름도 실제와 비슷하다.
실제 구현(#8~#15)에서 함수 이름·입출력 형식은 그대로 두고 내용만 바꾼다.
"""

from __future__ import annotations

import json
import math
import warnings
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression

from modules import data
from modules.data import load_index

CALIBRATION_PATH = Path(__file__).resolve().parent.parent / "artifacts" / "calibration.json"
# #11 선형 분류기(로지스틱 회귀) 저장 위치. CALIBRATION_PATH와 같은 방식.
LINEAR_PATH = Path(__file__).resolve().parent.parent / "artifacts" / "linear.pkl"
# calibration.json이 없을 때 쓰는 기본값 (plan.md 9.5 플랜 B: T = 1, 가중합 w = 0.8)
DEFAULT_CALIBRATION = {"T_clip": 1.0, "T_cv": 1.0, "w": 0.8, "method": "weighted_sum"}
LOGIT_SCALE = 20.0  # 코사인 유사도 → 점수 배율 (중심점 방식)
NEAR_DUPLICATE = 0.95  # similar_works()에서 이 값 이상은 같은 작품으로 보고 제외
# #12 검증셋 3종 비교(kNN·중심점·로지스틱 회귀)에서 고른 predict_clip() 판정 방식.
PREDICT_METHOD = "linear"

# detect_type()의 CLIP zero-shot 프롬프트. 유형별 영어 문장 앙상블(여러 변형)을
# 임베딩해 평균한 프로토타입과 입력 임베딩의 코사인 유사도로 유형을 고른다.
# CLIP이 영어 캡션으로 학습돼 프롬프트를 영어로 둔다.
# 순서는 고정한다(argmax 동률 시 앞의 유형이 뽑혀 결정적으로 동작하게).
# photo는 실제 장면으로 좁혀 종이 그림을 폰으로 찍은 입력이 끌려가지 않게 하고,
# 직접 그린 색 그림은 painting에 포함한다.
TYPE_PROMPTS: dict[str, list[str]] = {
    "photo": [
        "a photo of a real-world scene",
        "a photograph of people, objects or places",
        "a snapshot taken with a camera",
    ],
    "painting": [
        "a painting",
        "an oil painting",
        "a watercolor painting",
        "a colored drawing on paper",
    ],
    "sketch": [
        "a pencil sketch",
        "a black and white line drawing",
        "a charcoal sketch on paper",
    ],
}


def load_calibration() -> dict:
    if CALIBRATION_PATH.exists():
        return {**DEFAULT_CALIBRATION, **json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))}
    return dict(DEFAULT_CALIBRATION)


def _softmax(z: np.ndarray, T: float) -> np.ndarray:
    z = z / T
    e = np.exp(z - z.max())
    return e / e.sum()


def _l2_normalize(v: np.ndarray) -> np.ndarray:
    """마지막 축 기준 L2 정규화. 1D(질의 shape (512,))·2D(색인 shape (N, 512)) 모두 처리한다.
    영벡터는 norm을 1e-12로 눌러 나눗셈을 안전하게 하고, 원본을 바꾸지 않는 새 배열을 돌려준다
    (`load_index()["emb"]`는 읽기 전용이다)."""
    v = np.asarray(v, dtype=np.float32)
    norm = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(norm, 1e-12)


@lru_cache(maxsize=1)
def _centroids() -> dict:
    index = load_index()
    emb, meta = index["emb"], index["meta"]
    train = (meta["split"] == "train").to_numpy()
    out = {}
    for col in ("artist", "style"):
        names = sorted(meta.loc[train, col].unique())
        cents = np.stack([emb[train & (meta[col] == n).to_numpy()].mean(axis=0) for n in names])
        out[col] = (names, cents / np.linalg.norm(cents, axis=1, keepdims=True))
    return out


def _centroid_logits(E: np.ndarray, by: str, scale: float = LOGIT_SCALE) -> tuple[list, np.ndarray]:
    """중심점(centroid) 방식 판정 로짓.

    학습셋 중심점(`_centroids()`)과 입력 임베딩의 코사인 유사도에 `scale`을 곱해 로짓을 만든다.
    중심점을 새로 계산하지 않고 `_centroids()[by]`의 `(이름 목록, 중심점)`을 그대로 재사용한다.

    인자:
        E: 입력 임베딩 여러 장, shape `(n, 512)`. 1장이라도 2차원이어야 한다.
        by: 축 키. "artist" 또는 "style".
        scale: 코사인 유사도 → 로짓 배율(기본 `LOGIT_SCALE`). 양수여야 한다.

    반환:
        `(이름 목록, z)`. 이름 목록은 `_centroids()`가 준 정렬된 목록 그대로이고,
        `z`의 shape는 `(n, 이름 수)`다(#9 `_knn_logits`와 같은 모양).

    예외:
        `scale <= 0`이거나 `E`가 2차원이 아니면 `ValueError`.
    """
    E = np.asarray(E, dtype=np.float32)
    if scale <= 0:
        raise ValueError(f"scale는 양수여야 합니다. 받은 값: {scale}")
    if E.ndim != 2:
        raise ValueError(f"E는 2차원 (n, 512) 배열이어야 합니다. 받은 shape: {E.shape}")
    names, cents = _centroids()[by]
    En = _l2_normalize(E)
    z = scale * (En @ cents.T)
    return names, z


def detect_type(img_emb: np.ndarray) -> str:
    """입력 유형 판별. "photo" | "painting" | "sketch".

    CLIP zero-shot: `TYPE_PROMPTS`의 유형별 영어 문장을 `data.embed_text`로 임베딩해
    유형당 프로토타입(문장 임베딩 평균 후 L2 재정규화) 하나를 만들고, 입력 이미지
    임베딩(L2 정규화)과 코사인 유사도가 가장 큰 유형을 돌려준다.

    프롬프트 임베딩은 매 호출 계산한다(유형 10문장으로 작다). 그래서 테스트가
    `data.embed_text`를 가짜로 바꿔 끼워도 그대로 반영된다. 모델 함수는 반드시
    모듈 경유(`data.embed_text`)로 부른다.
    """
    types = list(TYPE_PROMPTS)  # dict는 삽입 순서 보존 → 결정적
    prototypes = np.stack(
        [
            _l2_normalize(np.asarray(data.embed_text(TYPE_PROMPTS[t]), dtype=np.float32).mean(0))
            for t in types
        ]
    )
    # 입력은 list 등으로 와도 받는다. 방향만 보므로 L2 정규화해 크기에 불변이게 한다.
    # NaN·inf가 섞인 입력은 계산 중 경고 대신 NaN 점수가 되게 한다(아래에서 처리).
    with np.errstate(invalid="ignore"):
        sims = prototypes @ _l2_normalize(img_emb)
    # NaN(입력에 NaN·inf가 섞인 경우)은 가장 낮은 점수로 보고, 모두 NaN이어도 세 값 중 하나를
    # 돌려준다(계약). argmax는 동률이면 앞의 유형을 고르므로 같은 입력에 같은 결과가 나온다.
    sims = np.nan_to_num(sims, nan=-np.inf)
    return types[int(np.argmax(sims))]


def predict_clip(emb: np.ndarray) -> dict:
    """CLIP 관점 확률. {"artists": {name: prob}, "styles": {name: prob}}, 각각 합 1, 온도 보정 적용.

    #12 검증셋 비교에서 고른 로지스틱 회귀 방식(`PREDICT_METHOD`)으로 판정한다. 저장된 선형
    분류기(`_load_linear()`)의 `decision_function` 로짓을 온도 `T_clip`로 나눈 소프트맥스를 쓴다.
    입력 한 장 `(512,)`를 `(1, 512)`로 감싸 `_linear_logits(E, by)`를 부르고 첫 행에 `_softmax`를
    적용한다. 이름은 `model.classes_` 값 그대로(화풍은 `Post_Impressionism`처럼 원래 값)다.
    `T_clip`은 `load_calibration()`에서 가져오며, `calibration.json`이 없으면 기본값 1.0이다(#14).
    """
    T = load_calibration()["T_clip"]
    E = np.asarray(emb, dtype=np.float32).reshape(1, -1)  # 한 장 (512,) → (1, 512)
    result = {}
    for key, by in (("artists", "artist"), ("styles", "style")):
        names, z = _linear_logits(E, by)
        probs = _softmax(z[0], T)
        result[key] = {str(name): float(prob) for name, prob in zip(names, probs)}
    return result


def similar_works(emb: np.ndarray, k: int = 3) -> list[dict]:
    """비슷한 명화 k점. [{"id", "artist", "style", "path", "score"}], score 내림차순, 길이 ≤ k.

    색인 전체(split으로 거르지 않음)에서 코사인 유사도로 찾는다. 입력 `emb`와 색인 임베딩을 각각
    L2 정규화한 뒤 내적으로 코사인을 구하고, 유사도 0.95(`NEAR_DUPLICATE`) 이상은 자기 자신 또는
    사실상 같은 작품으로 보고 제외한다. 동점은 색인 행 오름차순으로 끊어 결과가 결정적이다.
    `k <= 0`이면 `[]`, 남은 후보가 k보다 적으면 있는 만큼만 돌려준다.
    """
    if k <= 0:
        return []
    index = load_index()
    scores = _l2_normalize(index["emb"]) @ _l2_normalize(emb)
    meta = index["meta"]
    results: list[dict] = []
    for i in np.argsort(-scores, kind="stable"):
        if scores[i] >= NEAR_DUPLICATE:
            continue
        row = int(i)
        # 계약은 "meta 행 순서 = emb 행 순서"(위치)만 보장한다. meta의 DataFrame 인덱스가
        # 0..N-1이라는 보장은 없으므로 라벨 인덱스(.at)가 아니라 위치 기준(.iloc)으로 읽는다.
        meta_row = meta.iloc[row]
        results.append(
            {
                "id": str(meta_row["id"]),
                "artist": str(meta_row["artist"]),
                "style": str(meta_row["style"]),
                "path": str(meta_row["path"]),
                "score": float(scores[row]),
            }
        )
        if len(results) >= k:
            break
    return results


def fuse(p_clip: dict, p_cv: dict) -> list[tuple]:
    """두 관점 합치기. p_clip = predict_clip()["artists"], p_cv = predict_cv() 결과.
    [(artist, prob) × 3], 확률 내림차순. calibration.json의 w·방식을 쓴다. (스텁: 가중합만 구현)"""
    # TODO(#15): 스텁 — #15 가중합·가중곱·RRF 비교 후 calibration.json의 방식 적용 (담당 B)
    w = load_calibration()["w"]
    names = sorted(set(p_clip) | set(p_cv))
    fused = {a: w * p_clip.get(a, 0.0) + (1 - w) * p_cv.get(a, 0.0) for a in names}
    total = sum(fused.values()) or 1.0
    return sorted(((a, p / total) for a, p in fused.items()), key=lambda x: -x[1])[:3]


def _knn_logits(E: np.ndarray, k: int, by: str, eps: float = 1e-3) -> tuple[list[str], np.ndarray]:
    """kNN 가중 투표 로짓. (#9)

    학습셋(`split == "train"`) 이웃만으로, 질의 `E`와 색인 임베딩의 코사인 유사도 상위 `k`개를
    고른 뒤 `max(유사도, 0)`으로 clip해 `by`("artist"|"style") 이름별로 더한 가중 투표를 구하고,
    `z = log(투표 + eps)`를 돌려준다.

    Args:
        E: `(n, 512)` 질의 임베딩 여러 장.
        k: 이웃 수. 학습셋 크기보다 크면 학습셋 크기로 제한한다.
        by: "artist" 또는 "style". 색인 메타의 해당 열로 투표한다.
        eps: 투표 합에 더하는 바닥값(키워드 인자, 기본 1e-3). 투표가 0인 이름은 `log(eps)`가 되어
            모든 z 원소가 유한하다(NaN·-inf 없음).

    Returns:
        `(names, z)`. `names`는 학습셋에서 읽어 정렬한 이름 목록, `z`는 `(n, len(names))` 로짓.

    Raises:
        ValueError: `k <= 0`이거나 학습셋이 비어 있을 때(둘 다 `n`과 무관하게 먼저 검사한다).

    이름 순위 동점은 이름순(FR1.6), 이웃 선택 동점은 색인 행 위치가 앞선 쪽을 먼저(FR1.8,
    안정 정렬)로 끊어 결과가 결정적이다. 색인 메타는 위치 기준으로만 읽는다(라벨 인덱스 가정 금지).
    """
    index = load_index()
    emb, meta = index["emb"], index["meta"]
    # 메타는 emb와 행 위치만 일치한다. 라벨 인덱스로 읽지 않고 열을 위치 순 numpy 배열로 뽑는다.
    split = meta["split"].to_numpy()
    by_values = meta[by].to_numpy()
    train_mask = split == "train"

    # FR1.9: k·학습셋 검사를 n 처리보다 먼저 한다(학습셋이 비면 n과 무관하게 ValueError).
    if k <= 0 or not train_mask.any():
        raise ValueError("k는 1 이상이어야 하고 학습셋(split=='train')이 비어 있으면 안 됩니다.")

    names = sorted(np.unique(by_values[train_mask]).tolist())
    name_to_col = {name: col for col, name in enumerate(names)}

    k = min(k, int(train_mask.sum()))  # FR1.9: 학습셋 크기로 제한

    n = int(np.asarray(E).shape[0])
    if n == 0:  # FR1.9: 입력 0장이면 (names, (0, 이름 수)) 빈 z
        return names, np.empty((0, len(names)), dtype=np.float64)

    train_emb = _l2_normalize(emb[train_mask])  # (m, 512), 행 순서 = 원래 색인 위치 순서
    train_cols = np.array([name_to_col[v] for v in by_values[train_mask]])
    sims = _l2_normalize(E) @ train_emb.T  # (n, m) 코사인 유사도

    # 유사도 내림차순 + 동점은 위치 앞선 이웃 먼저(안정 정렬) → 상위 k개
    order = np.argsort(-sims, axis=1, kind="stable")[:, :k]
    votes = np.zeros((n, len(names)), dtype=np.float64)
    for i in range(n):
        neigh = order[i]
        np.add.at(votes[i], train_cols[neigh], np.maximum(sims[i, neigh], 0.0))
    return names, np.log(votes + eps)


def _topk_accuracy(
    z: np.ndarray,
    names: list[str],
    labels: list[str],
    ks: tuple[int, ...] = (1, 3),
) -> dict[int, float]:
    """Top-k 정확도. (#9, #10·#11 재사용)

    각 입력에 대해 `z`가 큰 상위 `k`개 이름 안에 정답 이름(`labels[i]`)이 있으면 맞힌 것으로 센다.
    `_knn_logits`의 반환 형식(`names`, `z`)에만 의존하므로 `by`나 특정 이름 집합에 묶이지 않는다.

    Args:
        z: `(n, len(names))` 로짓 행렬.
        names: `z`의 열에 대응하는 이름 목록.
        labels: 각 행의 정답 이름 리스트(길이 n). `names`에 없는 이름은 오답으로 센다(FR2.4).
        ks: 평가할 k 값들. 이름 수보다 크면 이름 수로 제한해 계산한다(FR2.4).

    Returns:
        `{k: 정확도}` 딕셔너리. 키는 원래 `ks` 값을 그대로 쓴다.

    Raises:
        ValueError: `z` 행 수와 `labels` 길이가 다르거나 `ks`에 0 이하 값이 있을 때(FR2.5).

    상위 선택의 동점은 이름순(열 위치 오름차순, FR1.6)으로 끊어 결정적이다.
    """
    z = np.asarray(z, dtype=np.float64)
    n = z.shape[0]
    if n != len(labels):
        raise ValueError("z의 행 수와 labels 길이가 같아야 합니다.")
    if any(k <= 0 for k in ks):
        raise ValueError("ks의 모든 원소는 1 이상이어야 합니다.")

    num = len(names)
    name_to_col = {name: col for col, name in enumerate(names)}
    # 유사도 큰 순, 동점은 이름순(열 위치 오름차순) → 안정 정렬
    order = np.argsort(-z, axis=1, kind="stable")
    result: dict[int, float] = {}
    for k in ks:
        kk = min(k, num)  # FR2.4: 이름 수로 제한
        topk = order[:, :kk]
        hits = 0
        for i in range(n):
            col = name_to_col.get(labels[i])  # FR2.4: 미지 이름이면 None → 오답
            if col is not None and col in topk[i]:
                hits += 1
        result[k] = hits / n if n > 0 else 0.0
    return result


def _fit_linear(by: str, C: float = 1.0) -> LogisticRegression:
    """학습셋만으로 `by`(="artist" 또는 "style") 라벨을 맞히는 로지스틱 회귀를 학습한다. (#11)

    `load_index()`에서 `split=="train"`인 행만 쓰고, 입력 임베딩은 기존 `_l2_normalize`로
    정규화한다. 라벨은 `meta`에서 그대로 읽어 클래스 수·이름을 하드코딩하지 않는다. 학습셋 추출은
    `meta`의 라벨 인덱스가 아니라 위치(불리언 마스크)로 `emb`를 걸러 행 순서를 맞춘다(`_centroids`와 같은 방식).
    학습된 모델 객체 하나를 돌려준다.
    """
    index = load_index()
    emb, meta = index["emb"], index["meta"]
    train = (meta["split"] == "train").to_numpy()
    X = _l2_normalize(emb[train])
    y = meta.loc[train, by].to_numpy()
    model = LogisticRegression(C=C, max_iter=1000, random_state=0)
    model.fit(X, y)
    return model


def _save_linear(models: dict, path: Path = LINEAR_PATH) -> None:
    """학습된 모델 dict를 joblib로 저장한다. (#11)

    `models`는 `{"artist": LogisticRegression, "style": LogisticRegression}` 꼴이다. 각 모델의 `C`와
    학습에 쓴 scikit-learn 버전을 함께 적어, 로드 쪽에서 재현 조건을 확인할 수 있게 한다.
    상위 폴더가 없으면 만든다.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "artist": models["artist"],
        "style": models["style"],
        "C": {"artist": models["artist"].C, "style": models["style"].C},
        "sklearn_version": sklearn.__version__,
    }
    joblib.dump(payload, path)
    # 같은 경로에 다시 저장하면 캐시된 옛 모델이 아니라 새 모델이 읽히도록 캐시를 비운다. (#11)
    _load_linear.cache_clear()


@lru_cache(maxsize=1)
def _load_linear(path: Path = LINEAR_PATH) -> dict:
    """저장된 선형 분류기 dict를 읽어 돌려준다. (#11)

    파일이 없으면 어떻게 학습·저장하는지 힌트를 담은 `FileNotFoundError`를 던진다. `@lru_cache`라
    테스트에서는 `_load_linear.cache_clear()`로 캐시를 비운다.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"선형 분류기 파일이 없습니다: {path}\n"
            '`_fit_linear("artist")`·`_fit_linear("style")`로 학습한 뒤 '
            "`_save_linear({'artist': ..., 'style': ...})`로 저장하세요 (#11)."
        )
    payload = joblib.load(path)
    # 저장 당시와 현재 scikit-learn 버전이 다르면 경고만 남기고 로드는 계속한다(#12). 버전이
    # 다르면 pickle 호환성·재현성이 깨질 수 있으니 재학습을 권한다. @lru_cache라 경로당 한 번 뜬다.
    saved = payload.get("sklearn_version")
    if saved != sklearn.__version__:
        warnings.warn(
            f"선형 분류기가 scikit-learn {saved}로 저장됐는데 현재는 {sklearn.__version__}입니다. "
            "결과가 달라질 수 있으니 현재 버전으로 다시 학습하세요 (#11·#12).",
            stacklevel=2,
        )
    return payload


def _linear_logits(
    E: np.ndarray, by: str, model: LogisticRegression | None = None
) -> tuple[list, np.ndarray]:
    """선형 분류기의 로짓. `(이름 목록, z)`를 돌려주며 `z.shape == (n, 이름 수)`. (#11)

    이름 목록은 `model.classes_`(정렬 순서)로, #9 `_knn_logits`·#10 `_centroid_logits`와 같은 모양이다.
    `model`이 없으면 저장된 모델(`_load_linear()[by]`)을 쓴다. `E`가 2차원이 아니면 `ValueError`.
    0장 입력이면 `(이름 목록, (0, 이름 수) 영배열)`. 그 외에는 `_l2_normalize(E)` 뒤
    `decision_function`을 쓴다. 이진 분류 시 sklearn은 `(n,)`을 주므로 `classes_` 순서에 맞춰 `(n, 2)`로 맞춘다.
    """
    if model is None:
        model = _load_linear()[by]
    E = np.asarray(E, dtype=np.float32)
    if E.ndim != 2:
        raise ValueError(f"E는 2차원 (n, 512)이어야 합니다. 받은 차원: {E.ndim}")
    names = list(model.classes_)
    if E.shape[0] == 0:
        return names, np.zeros((0, len(names)), dtype=np.float32)
    z = model.decision_function(_l2_normalize(E))
    if z.ndim == 1:
        # 이진 분류 시 decision_function은 (n,)을 준다. 양수는 classes_[1] 쪽이므로
        # column 0 = classes_[0], column 1 = classes_[1] 점수로 쌓아 (n, 2)로 맞춘다.
        # [0, z]로 쌓으면 softmax(z) = [sigmoid(-z), sigmoid(z)]가 되어 model.predict_proba와 일치한다.
        z = np.column_stack([np.zeros_like(z), z])
    return names, z


# #14 온도 보정. 확률 바닥값(log(0) 방지). 모듈 상수로 고정한다(BR1.3).
CALIB_EPS = 1e-12


def _check_temperature(z: np.ndarray, labels: list, T: float) -> int:
    """`_nll`·`_ece` 공통 검증: T 양의 유한값(BR1.4), n>0·행수 일치(BR1.1·BR3.4). 행 수 n을 돌려준다."""
    if not (T > 0) or not math.isfinite(T):
        raise ValueError(f"온도 T는 양의 유한값이어야 합니다: {T}")
    n = z.shape[0]
    if n == 0:
        raise ValueError("빈 입력(n==0)이라 지표를 정의할 수 없습니다.")
    if n != len(labels):
        raise ValueError(f"z 행 수({n})와 labels 길이({len(labels)})가 다릅니다.")
    return n


def _softmax2d(z: np.ndarray, T: float) -> np.ndarray:
    """2차원 로짓 `(n, 이름 수)`의 행별 소프트맥스(온도 T). 행 최댓값을 빼 수치 안정화한다."""
    scaled = np.asarray(z, dtype=np.float64) / T
    scaled = scaled - scaled.max(axis=1, keepdims=True)
    e = np.exp(scaled)
    return e / e.sum(axis=1, keepdims=True)


def _nll(z: np.ndarray, labels: list[str], names: list, T: float) -> float:
    """온도 T 소프트맥스의 평균 음의 로그우도(NLL). (#14 FR1 / BR1)

    각 행 `softmax(z/T)`의 정답 열 확률에 `-log(p + CALIB_EPS)`를 매겨 평균한다(벡터화).
    미지 라벨은 정답 확률 0으로 보아 `-log(EPS)`로 발산을 막는다(BR1.2·BR1.3).
    T·행수 검증은 `_check_temperature`에 위임한다(BR1.1·BR1.4).
    """
    z = np.asarray(z, dtype=np.float64)
    n = _check_temperature(z, labels, T)
    probs = _softmax2d(z, T)
    name_to_col = {name: col for col, name in enumerate(names)}
    cols = np.array([name_to_col.get(lab, -1) for lab in labels])  # 미지 라벨 → -1
    known = cols >= 0
    p_true = np.zeros(n, dtype=np.float64)  # 미지 라벨은 정답 확률 0
    p_true[known] = probs[np.arange(n)[known], cols[known]]
    return float(np.mean(-np.log(p_true + CALIB_EPS)))


def _fit_temperature(z: np.ndarray, labels: list[str], names: list) -> float:
    """검증 NLL을 최소화하는 온도 T를 91점 격자(0.5~5.0, 0.05 간격)에서 찾는다. (#14 FR2 / BR2)

    `T_i = round(0.5 + 0.05*i, 2)`, `i=0..90`을 정수 인덱스로 생성한다(BR2.1). strict less-than
    갱신이라 NLL 동률이면 작은 T가 남는다(BR2.2). 선택 T가 격자 끝(0.5·5.0)이면 가장자리 경고(BR2.4).
    """
    best_t, best_nll = 0.5, None
    for i in range(91):
        t = round(0.5 + 0.05 * i, 2)
        cur = _nll(z, labels, names, t)
        if best_nll is None or cur < best_nll:  # strict less-than → 동률 시 작은 T
            best_nll, best_t = cur, t
    if best_t in (0.5, 5.0):  # BR2.4: 최적이 탐색 범위 밖일 수 있음
        warnings.warn(
            f"최적 T={best_t}가 탐색 범위 가장자리(0.5/5.0)입니다 (#14 BR2.4).", stacklevel=2
        )
    return float(best_t)


def _ece(
    z: np.ndarray, labels: list[str], names: list, T: float, n_bins: int = 10
) -> tuple[float, list[dict]]:
    """기대 보정 오차(ECE)와 구간별 통계 `(ece, bins)`를 돌려준다(벡터화). (#14 FR3 / BR3)

    행별 `softmax(z/T)`의 신뢰도를 `bin=min(floor(conf*n_bins), n_bins-1)`로 귀속해(conf==1.0은
    마지막 구간, BR3.2) `ECE=Σ_j (count_j/n)·|mean_conf_j−acc_j|`를 구한다. 빈 구간은 0 기여(BR3.3).
    `bins`는 `lower/upper/mean_confidence/accuracy/count` dict 10개(count 합=n). 검증은 `_check_temperature`.
    """
    z = np.asarray(z, dtype=np.float64)
    n = _check_temperature(z, labels, T)
    probs = _softmax2d(z, T)
    confs = probs.max(axis=1)
    pred = np.asarray(names, dtype=object)[probs.argmax(axis=1)]
    hits = (pred == np.asarray(labels, dtype=object)).astype(np.float64)
    bin_idx = np.minimum(np.floor(confs * n_bins).astype(np.int64), n_bins - 1)

    ece = 0.0
    bins: list[dict] = []
    for j in range(n_bins):
        sel = bin_idx == j
        count = int(sel.sum())
        if count == 0:
            mean_conf = acc = 0.0
        else:
            mean_conf = float(confs[sel].mean())
            acc = float(hits[sel].mean())
            ece += (count / n) * abs(mean_conf - acc)
        bins.append(
            {
                "lower": j / n_bins,
                "upper": (j + 1) / n_bins,
                "mean_confidence": mean_conf,
                "accuracy": acc,
                "count": count,
            }
        )
    return float(ece), bins


def _save_calibration(**updates) -> None:
    """보정 파라미터를 `CALIBRATION_PATH`에 넘긴 키만 병합 저장한다. (#14 FR4 / BR4)

    기존 파일을 읽어(없으면 `{}`) `updates` 키만 덮어쓰고 나머지는 보존해 UTF-8로 쓴다(상위 폴더
    생성, 끝에 줄바꿈 하나: BR4.1·BR4.5). `T_clip`·`T_cv`가 있으면 쓰기 전 `float` 변환 후 양의
    유한값 검사(BR4.4). 손상 JSON·비-dict·잘못된 온도는 파일을 건드리지 않고 `ValueError`(BR4.2·BR4.4).
    """
    for key in ("T_clip", "T_cv"):  # BR4.4: 쓰기 전 온도 키 수치화·검사
        if key in updates:
            v = float(updates[key])
            if not (v > 0) or not math.isfinite(v):
                raise ValueError(f"{key}는 0보다 크고 유한해야 합니다: {updates[key]!r}")
            updates[key] = v
    if CALIBRATION_PATH.exists():
        try:
            existing = json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"기존 calibration.json이 손상돼 덮어쓰지 않습니다: {CALIBRATION_PATH}"
            ) from exc
        if not isinstance(existing, dict):
            raise ValueError(
                f"기존 calibration.json 최상위가 dict가 아니라 덮어쓰지 않습니다: {CALIBRATION_PATH}"
            )
    else:
        existing = {}
    existing.update(updates)  # 넘긴 키만 병합, 나머지 기존 키 보존
    CALIBRATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    CALIBRATION_PATH.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
