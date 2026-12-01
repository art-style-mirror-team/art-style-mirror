"""D — 신뢰도·UI·통합 (담당: 김현승).

contracts/interfaces.md와 똑같은 모양의 결과를 돌려준다.
지표(1·2위 차이, 정규화 엔트로피, JSD)는 plan.md 6.3 식대로 계산하고,
등급은 1·2위 차이와 데이터셋 유사도로 정한다(경계값은 #24에서 검증셋으로 확정).
해석 문장(#22)은 입력 유형 × 등급 9칸 문구표(LEVEL_TEXT)를 쓰고, 흑백(gray)이면 색을 말하지 않으며,
CLIP 키워드는 점수 없이 문장으로 보여준다. 조사는 _josa()가 받침을 보고 고른다.
"""

from __future__ import annotations

import json
import logging
import math
import numbers
import os
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import numpy as np
from matplotlib import font_manager
from matplotlib.figure import Figure
from PIL import Image
from scipy.spatial.distance import jensenshannon

logger = logging.getLogger(__name__)

EPS = 0.01

# 엇갈림 사례 자동 저장 (#25, plan.md 6.3). 등급 "낮음"이거나 두 관점 차이(JSD)가 이 값 이상이면
# 그림과 결과를 samples/disagree/에 남긴다(.gitignore에 있어 커밋되지 않는다). 검증셋에서 JSD 0.85
# 이상은 상위 약 7%였다. 환경변수 ASM_SAVE_DISAGREE=0이면 저장하지 않는다.
DISAGREE_DIR = Path(__file__).resolve().parent.parent / "samples" / "disagree"
DISAGREE_JSD = 0.85
DISAGREE_IMAGE_SIDE = 512
GAP_TOL = 1e-9  # compare(): |z| 차이가 이보다 작으면 1·2위 어느 쪽에도 넣지 않는다(부동소수 잡음)

# 등급 경계값 (#24, scripts/calibrate_confidence.py로 검증셋 1,009장(중복 제외)에서 정함,
# calibration.json: T_clip 0.8, T_cv 0.3125, 가중합 w 0.8).
# 높음: 1·2위 차이 0.50 이상 → 검증셋의 68%, 정답률 95.3%. 낮음: 0.15 미만 → 10%, 정답률 29.8%.
# 유사도 경계는 검증셋이 모두 명화라(1% 분위수 0.78) 정할 수 없어 데이터셋 밖 입력을 거르는 값으로 둔다.
HIGH_MARGIN, HIGH_SIM_MIN = 0.50, 0.75
LOW_MARGIN, LOW_SIM_MAX = 0.15, 0.50

FEATURE_KO = {
    "brightness": "밝기",
    "contrast": "대비",
    "saturation": "채도",
    "warmth": "색온도",
    "color_diversity": "색 다양성",
    "edge_density": "선 밀도",
    "direction": "선 방향 일관성",
    "straight_ratio": "직선 비율",
    "roughness": "거칠기",
    "stroke_length": "윤곽선 길이",
}
TYPE_INTRO = {
    "photo": "사진을 그림처럼 놓고 보면",
    "painting": "이 그림은",
    "sketch": "이 스케치의 선을 보면",
}
DEFAULT_INTRO = "이 이미지는"  # 계약 밖 input_type의 제목
DEFAULT_TYPE = "painting"  # 계약 밖 input_type은 그림 문구를 쓴다
DEFAULT_LEVEL = "보통"  # 계약 밖 level은 보통 문구를 쓰고 Top 3를 보여준다

# 입력 유형 × 등급 9칸 문구 (#22). 흑백 입력에도 쓰이므로 색 표현을 넣지 않는다.
LEVEL_TEXT = {
    ("photo", "높음"): "사진 속 장면의 분위기가 1위 화가의 그림과 뚜렷하게 닮았어요.",
    ("photo", "보통"): "사진이라 붓질은 없지만, 장면의 분위기가 위 화가들과 어느 정도 닮았어요.",
    ("photo", "낮음"): "사진을 그림에 견주기 어려워 뚜렷하게 닮은 화가가 없어요.",
    ("painting", "높음"): "붓질과 화면 구성이 1위 화가의 작품과 뚜렷하게 닮았어요.",
    ("painting", "보통"): "여러 화가의 특징이 섞여 있어 한 명으로 딱 잘라 말하기는 어려워요.",
    ("painting", "낮음"): "학습한 화가들 중에서는 뚜렷하게 닮은 화가가 없어요.",
    ("sketch", "높음"): "선의 방향과 밀도가 1위 화가의 선과 뚜렷하게 닮았어요.",
    ("sketch", "보통"): "선의 특징이 여러 화가와 조금씩 겹쳐 애매한 부분이 있어요.",
    ("sketch", "낮음"): "선만으로는 뚜렷하게 닮은 화가를 찾기 어려워요.",
}
LOW_TAIL = " 두 관점의 결과를 따로 보여드릴게요."  # "낮음" 문구 뒤에 붙인다
KEYWORD_TAIL = "두드러져요."  # CLIP 키워드 문장 끝
DISCLAIMER = "픽셀 수치 기반의 통계적 해석이며 미술사적 평가가 아닙니다."
_KO_FONT_CANDIDATES = [
    "Malgun Gothic",
    "AppleGothic",
    "NanumGothic",
    "Noto Sans CJK KR",
    "Noto Sans KR",
]


def _ranked(p) -> list[tuple]:
    items = p.items() if isinstance(p, dict) else p
    return sorted(((str(a), float(v)) for a, v in items), key=lambda x: -x[1])


def _normalized_entropy(ranked: list[tuple], K: int) -> float:
    """H = −Σ p log p / log K. fuse()가 Top 3만 주므로 나머지 확률은 남은 화가에 고르게 나눈다고 본다."""
    if K <= 1:
        return 0.0
    probs = [p for _, p in ranked if p > 0]
    h = -sum(p * math.log(p) for p in probs)
    rest, n_rest = max(0.0, 1.0 - sum(probs)), K - len(probs)
    if rest > 1e-12 and n_rest > 0:
        h -= rest * math.log(rest / n_rest)
    return float(min(1.0, max(0.0, h / math.log(K))))


def _jsd(p: dict, q: dict) -> float:
    """JSD(p, q), 밑 2, 0~1. SciPy는 제곱근을 돌려주므로 제곱한다."""
    names = sorted(set(p) | set(q))
    a = np.array([p.get(n, 0.0) for n in names], dtype=float)
    b = np.array([q.get(n, 0.0) for n in names], dtype=float)
    if a.sum() <= 0 or b.sum() <= 0:
        return 1.0
    return float(jensenshannon(a, b, base=2) ** 2)


def assess_confidence(p_fused, p_clip: dict, p_cv: dict, max_sim: float) -> dict:
    """결과 신뢰 등급. {"level": "높음|보통|낮음", "margin", "entropy", "jsd", "max_sim"}.
    p_fused = fuse() 결과, p_clip = predict_clip()["artists"], p_cv = predict_cv() 결과,
    max_sim = 가장 비슷한 명화와의 코사인 유사도."""
    ranked = _ranked(p_fused)
    margin = ranked[0][1] - ranked[1][1] if len(ranked) > 1 else (ranked[0][1] if ranked else 0.0)
    K = max(len(p_clip), len(p_cv), len(ranked))
    entropy = _normalized_entropy(ranked, K)
    jsd = _jsd(p_clip, p_cv)
    max_sim = float(max_sim)

    # 등급은 1·2위 차이와 데이터셋 유사도로 정한다(#24). JSD는 계산해 돌려주지만 등급에는 쓰지 않는다.
    # 검증셋에서 OpenCV가 약해 두 관점이 거의 늘 엇갈렸고(JSD 중간값 약 0.64), 같은 1·2위 차이 안에서는
    # JSD가 커도 정답률이 낮아지지 않았다.
    if margin < LOW_MARGIN or max_sim < LOW_SIM_MAX:
        level = "낮음"
    elif margin >= HIGH_MARGIN and max_sim >= HIGH_SIM_MIN:
        level = "높음"
    else:
        level = "보통"
    return {
        "level": level,
        "margin": float(margin),
        "entropy": entropy,
        "jsd": jsd,
        "max_sim": max_sim,
    }


def _finite_number(v) -> bool:
    """bool이 아닌 유한한 실수인지. numpy 실수(np.float32 등)도 받는다."""
    return isinstance(v, numbers.Real) and not isinstance(v, bool) and math.isfinite(float(v))


def _usable_stat(stat) -> bool:
    """프로필 값 (mean, std)가 쓸 수 있는 모양인지."""
    return (
        isinstance(stat, (tuple, list))
        and len(stat) == 2
        and _finite_number(stat[0])
        and _finite_number(stat[1])
    )


def compare(features: dict, profiles: dict, top1: str, top2: str) -> dict:
    """1·2위 대조. {"why_top1": [특징 이름 ≤2], "toward_top2": [특징 이름 ≤2], "z": {feature: 1위 기준 z값}}.
    why_top1 = 1위 평균에 더 가까운 특징, toward_top2 = 2위 평균에 더 가까운 특징 (차이가 큰 순).

    - 비교 대상은 features와 두 화가 프로필에 모두 있고 유한한 수인 특징뿐이다. palette처럼 수가 아닌
      값, NaN·inf, 모양이 틀린 프로필 값은 건너뛴다. 스케치일 때 색 특징을 빼는 일은 호출하는 쪽
      (app.analyze)이 features에서 미리 빼서 한다.
    - top1 == top2이면 대조할 상대가 없으므로 두 목록은 비우고 z만 채운다.
    - 차이가 같으면(동점) 특징 이름 순으로 정해 결과가 매번 같게 한다.
    - 프로필에 없는 화가가 오면 KeyError를 낸다(조용히 빈 설명을 내지 않는다).
    """
    missing = [a for a in (top1, top2) if a not in profiles]
    if missing:
        raise KeyError(f"compare(): 프로필에 없는 화가 {missing}")
    p1, p2 = profiles[top1], profiles[top2]
    usable = [
        f
        for f in p1
        if f in p2
        and _finite_number(features.get(f))
        and _usable_stat(p1[f])
        and _usable_stat(p2[f])
    ]
    x = {f: float(features[f]) for f in usable}
    z1 = {f: (x[f] - float(p1[f][0])) / max(float(p1[f][1]), EPS) for f in usable}
    if top1 == top2:
        return {"why_top1": [], "toward_top2": [], "z": z1}
    z2 = {f: (x[f] - float(p2[f][0])) / max(float(p2[f][1]), EPS) for f in usable}
    gap = {f: abs(z2[f]) - abs(z1[f]) for f in usable}  # 양수 = 1위 쪽이 더 가까움
    why_top1 = [f for f in sorted(usable, key=lambda f: (-gap[f], f)) if gap[f] > GAP_TOL][:2]
    toward_top2 = [f for f in sorted(usable, key=lambda f: (gap[f], f)) if gap[f] < -GAP_TOL][:2]
    return {
        "why_top1": why_top1,
        "toward_top2": toward_top2,
        "z": z1,
    }


@lru_cache(maxsize=1)
def _korean_font() -> str | None:
    available = {f.name for f in font_manager.fontManager.ttflist}
    return next((n for n in _KO_FONT_CANDIDATES if n in available), None)


def _radar_value(value: float) -> float:
    """레이더 축 값. 모든 수치 특징이 0~1이라(direction은 #45부터 방향 일관성) 범위만 자른다."""
    return float(min(1.0, max(0.0, value)))


def _radar(features: dict, profile: dict, artist: str) -> Figure:
    names = [f for f in FEATURE_KO if f in profile and isinstance(features.get(f), (int, float))]
    mine = [_radar_value(features[f]) for f in names]
    theirs = [_radar_value(profile[f][0]) for f in names]
    angles = np.linspace(0, 2 * np.pi, len(names), endpoint=False).tolist()
    font = _korean_font()

    fig = Figure(figsize=(5, 5), dpi=100)
    ax = fig.add_subplot(projection="polar")
    for vals, label, color, style in (
        (mine, "내 그림", "#d9480f", "-"),
        (theirs, f"{artist} 평균", "#1c7ed6", "--"),
    ):
        ax.plot(angles + angles[:1], vals + vals[:1], style, color=color, linewidth=2, label=label)
        ax.fill(angles + angles[:1], vals + vals[:1], color=color, alpha=0.15)
    ax.set_xticks(angles)
    ax.set_xticklabels([FEATURE_KO[f] for f in names], fontfamily=font)
    ax.set_ylim(0, 1)
    ax.set_yticklabels([])
    ax.legend(
        loc="upper right", bbox_to_anchor=(1.25, 1.12), prop={"family": font} if font else None
    )
    fig.tight_layout()
    return fig


def _pct(p: float) -> str:
    return f"{p * 100:.0f}%"


def _ko_list(features: list[str]) -> str:
    return ", ".join(FEATURE_KO.get(f, f) for f in features)


def _josa(word: str, pair: str) -> str:
    """word에 받침을 보고 조사를 붙여 돌려준다. pair는 "이/가", "은/는", "과/와", "을/를" 중 하나.

    끝 글자가 한글 음절(가~힣)이면 받침이 있을 때 앞쪽, 없을 때 뒤쪽 조사를 쓴다.
    끝 글자가 한글이 아니면(영문·숫자 등) 받침 없는 뒤쪽 조사를 쓴다.
    """
    with_final, without_final = pair.split("/")
    last = word[-1] if word else ""
    if "가" <= last <= "힣" and (ord(last) - ord("가")) % 28:
        return word + with_final
    return word + without_final


def _level_text(input_type: str, level: str) -> tuple[str, str]:
    """(제목 도입부, 등급 문구). 계약 밖 input_type·level이 와도 KeyError 없이 기본 문구를 쓴다."""
    intro = TYPE_INTRO.get(input_type, DEFAULT_INTRO)
    kind = input_type if input_type in TYPE_INTRO else DEFAULT_TYPE
    lv = level if (kind, level) in LEVEL_TEXT else DEFAULT_LEVEL
    return intro, LEVEL_TEXT[(kind, lv)]


def render_card(result: dict) -> tuple[str, Figure]:
    """결과 카드. (해석 문장 Markdown, 레이더 차트 Figure). result 형식은 contracts/interfaces.md 참고."""
    top3 = result["top3"]
    conf = result["confidence"]
    level = conf["level"]
    top1 = top3[0][0]
    top2 = top3[1][0] if len(top3) > 1 else None
    gray = bool(result.get("gray", False))
    intro, level_text = _level_text(result["input_type"], level)
    lines = [f"### {intro} 이런 화가와 닮았어요", ""]

    if level == "낮음":
        lines.append(f"**신뢰 등급: {level}** — {level_text}{LOW_TAIL}")
        lines.append("")
        lines.append(
            "- 소재·분위기·양식(CLIP): "
            + ", ".join(f"{a} {_pct(p)}" for a, p in result["p_clip_top"])
        )
        cv_label = "선(OpenCV)" if gray else "색·선(OpenCV)"
        lines.append(f"- {cv_label}: " + ", ".join(f"{a} {_pct(p)}" for a, p in result["p_cv_top"]))
    else:
        for i, (artist, p) in enumerate(top3, 1):
            lines.append(f"{i}. **{artist}** — {_pct(p)}")
        lines.append("")
        lines.append(f"**신뢰 등급: {level}** — {level_text}")

    clip_first, cv_first = result["p_clip_top"][0][0], result["p_cv_top"][0][0]
    if clip_first != cv_first:
        cv_view = "선은" if gray else "색감·선은"
        lines.append(f"\n분위기는 **{clip_first}**, {cv_view} **{cv_first}** 쪽에 가까워요.")

    lines.append("")
    lines.append("**닮은 화풍**: " + ", ".join(f"{s} {_pct(p)}" for s, p in result["styles_top3"]))
    names = [k for k, _ in result["keywords"]]
    if names:
        listed = ", ".join(names[:-1] + [_josa(names[-1], "이/가")])
        lines.append(f"**CLIP이 본 특징**: {listed} {KEYWORD_TAIL}")

    comp = result["comparison"]
    if comp["why_top1"]:
        why = _josa(_ko_list(comp["why_top1"]), "이/가")
        lines.append(f"**{top1}인 이유**: {why} {top1} 평균에 더 가까워요.")
    if top2 and comp["toward_top2"]:
        lines.append(f"**{top2} 느낌이 나는 부분**: {_ko_list(comp['toward_top2'])}")

    if result["similar"]:
        lines.append(
            "**비슷한 명화**: "
            + ", ".join(f"{w['artist']} #{w['id']} ({w['score']:.2f})" for w in result["similar"])
        )

    lines.append(
        f"\n<sub>1·2위 차이 {conf['margin']:.2f} · 엔트로피 {conf['entropy']:.2f} · "
        f"관점 차이(JSD) {conf['jsd']:.2f} · 데이터셋 유사도 {conf['max_sim']:.2f}</sub>"
    )
    lines.append(f"\n> {DISCLAIMER}")
    return "\n".join(lines), _radar(result["features"], result["top1_profile"], top1)


# --- 엇갈림 사례 자동 저장 (#25) ---------------------------------------------------------


def is_disagreement(result: dict) -> bool:
    """크게 엇갈린 결과인지. 등급 "낮음"이거나 두 관점 차이(JSD)가 DISAGREE_JSD 이상이면 참."""
    conf = result.get("confidence", {})
    return conf.get("level") == "낮음" or float(conf.get("jsd", 0.0)) >= DISAGREE_JSD


def _slug(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "-", str(text)).strip("-")[:30] or "x"


def _jsonable(value):
    """result 안의 numpy 수·튜플을 JSON으로 쓸 수 있게 바꾼다."""
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def save_disagreement(img: np.ndarray, result: dict, out_dir: Path | None = None) -> Path | None:
    """엇갈린 결과면 입력 그림(긴 변 512px JPEG)과 두 관점의 결과(JSON)를 저장하고 JSON 경로를 돌려준다.

    엇갈리지 않았거나, ASM_SAVE_DISAGREE=0이거나, 저장에 실패하면 None. 저장 실패는 경고만 남기고
    화면 결과에는 영향을 주지 않는다. 파일 이름: 날짜시각-등급-CLIP1위-OpenCV1위.
    """
    if os.environ.get("ASM_SAVE_DISAGREE", "1") == "0" or not is_disagreement(result):
        return None
    target = DISAGREE_DIR if out_dir is None else Path(out_dir)
    conf = result.get("confidence", {})
    clip_first = result["p_clip_top"][0][0] if result.get("p_clip_top") else "none"
    cv_first = result["p_cv_top"][0][0] if result.get("p_cv_top") else "none"
    level = {"높음": "high", "보통": "mid", "낮음": "low"}.get(conf.get("level"), "na")
    stem = f"{datetime.now():%Y%m%d-%H%M%S-%f}-{level}-{_slug(clip_first)}-{_slug(cv_first)}"
    record = {
        "saved_at": datetime.now().isoformat(timespec="seconds"),
        "reason": "낮음" if conf.get("level") == "낮음" else f"JSD ≥ {DISAGREE_JSD}",
        **{
            k: _jsonable(result.get(k))
            for k in (
                "input_type",
                "gray",
                "top3",
                "p_clip_top",
                "p_cv_top",
                "styles_top3",
                "confidence",
                "keywords",
            )
        },
        "similar": [
            {k: _jsonable(w.get(k)) for k in ("id", "artist", "score")}
            for w in result.get("similar", [])
        ],
    }
    try:
        target.mkdir(parents=True, exist_ok=True)
        pic = Image.fromarray(np.asarray(img, dtype=np.uint8)).convert("RGB")
        pic.thumbnail((DISAGREE_IMAGE_SIDE, DISAGREE_IMAGE_SIDE))
        pic.save(target / f"{stem}.jpg", quality=90)
        path = target / f"{stem}.json"
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
    except (OSError, ValueError) as e:
        logger.warning("엇갈림 사례를 저장하지 못했습니다: %s", e)
        return None
