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

# 화면용 화가 한글 이름: 원래 이름 → (전체 이름, 짧은 이름). #3(PR #58)에서 확정한 화가 23명과
# 1일차 스텁의 24명을 모두 담는다. 표에 없는 화가는 원래 이름을 그대로 쓴다.
ARTIST_KO = {
    "Boris Kustodiev": ("보리스 쿠스토디예프", "쿠스토디예프"),
    "Childe Hassam": ("차일드 하삼", "하삼"),
    "Eugene Boudin": ("외젠 부댕", "부댕"),
    "Gustave Dore": ("귀스타브 도레", "도레"),
    "Ilya Repin": ("일리야 레핀", "레핀"),
    "John Singer Sargent": ("존 싱어 사전트", "사전트"),
    "Marc Chagall": ("마르크 샤갈", "샤갈"),
    "Martiros Saryan": ("마르티로스 사리안", "사리안"),
    "Nicholas Roerich": ("니콜라스 레리흐", "레리흐"),
    "Pyotr Konchalovsky": ("표트르 콘찰롭스키", "콘찰롭스키"),
    "Raphael Kirchner": ("라파엘 키르히너", "키르히너"),
    "Vincent van Gogh": ("빈센트 반 고흐", "반 고흐"),
    "Claude Monet": ("클로드 모네", "모네"),
    "Pierre-Auguste Renoir": ("피에르오귀스트 르누아르", "르누아르"),
    "Paul Cezanne": ("폴 세잔", "세잔"),
    "Paul Gauguin": ("폴 고갱", "고갱"),
    "Edgar Degas": ("에드가 드가", "드가"),
    "Camille Pissarro": ("카미유 피사로", "피사로"),
    "Pablo Picasso": ("파블로 피카소", "피카소"),
    "Henri Matisse": ("앙리 마티스", "마티스"),
    "Wassily Kandinsky": ("바실리 칸딘스키", "칸딘스키"),
    "Piet Mondrian": ("피트 몬드리안", "몬드리안"),
    "Salvador Dali": ("살바도르 달리", "달리"),
    "Rene Magritte": ("르네 마그리트", "마그리트"),
    "Gustav Klimt": ("구스타프 클림트", "클림트"),
    "Edvard Munch": ("에드바르 뭉크", "뭉크"),
    "Rembrandt": ("렘브란트", "렘브란트"),
    "Caravaggio": ("카라바조", "카라바조"),
    "Albrecht Durer": ("알브레히트 뒤러", "뒤러"),
    "Sandro Botticelli": ("산드로 보티첼리", "보티첼리"),
    "Raphael": ("라파엘로", "라파엘로"),
    "Katsushika Hokusai": ("가쓰시카 호쿠사이", "호쿠사이"),
    "Andy Warhol": ("앤디 워홀", "워홀"),
    "Ivan Aivazovsky": ("이반 아이바좁스키", "아이바좁스키"),
    "Ivan Shishkin": ("이반 시시킨", "시시킨"),
}
# 화면용 화풍 한글 이름. 실제 색인(meta.csv)은 "Post_Impressionism"처럼 밑줄을 쓰므로 찾을 때는
# _style_name()이 공백·하이픈·밑줄·대소문자 차이를 무시한다. 표에 없으면 밑줄을 공백으로 바꿔 쓴다.
STYLE_KO = {
    "Symbolism": "상징주의",
    "Pointillism": "점묘주의",
    "Naive Art Primitivism": "나이브 아트",
    "Analytical Cubism": "분석적 입체주의",
    "Synthetic Cubism": "종합적 입체주의",
    "Post-Impressionism": "후기 인상주의",
    "Impressionism": "인상주의",
    "Cubism": "입체주의",
    "Fauvism": "야수주의",
    "Abstract Expressionism": "추상 표현주의",
    "Minimalism": "미니멀리즘",
    "Surrealism": "초현실주의",
    "Art Nouveau": "아르누보",
    "Expressionism": "표현주의",
    "Baroque": "바로크",
    "Northern Renaissance": "북유럽 르네상스",
    "Early Renaissance": "초기 르네상스",
    "High Renaissance": "전성기 르네상스",
    "Ukiyo-e": "우키요에",
    "Pop Art": "팝 아트",
    "Romanticism": "낭만주의",
    "Realism": "사실주의",
}
# 스케치 레이더에 쓰는 선 특징 5개. features.LINE_FEATURES와 같아야 한다(explain은 다른 모듈을
# import하지 않으므로 여기에 따로 둔다. app.analyze도 스케치에서 이 5개만 대조한다).
LINE_FEATURES_FOR_RADAR = (
    "edge_density",
    "direction",
    "straight_ratio",
    "roughness",
    "stroke_length",
)
LEVEL_BARS = {"높음": 3, "보통": 2, "낮음": 1}
SOURCE_NOTE = "명화 데이터는 WikiArt(비상업 연구용)예요."
# 기록·명화 페이지에 보이는 입력 종류(흑백이면 스케치). 값은 기록 화면의 종류 칩과 같다.
KIND_KO = {"photo": "사진", "painting": "그림", "sketch": "스케치"}
KIND_NOTE = {"사진": "사진으로 인식", "그림": "그림으로 인식", "스케치": "스케치로 인식"}
NO_MATCH_NAME = "닮은 화가 없음"
PALETTE_LEN = 5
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

    # 색·선 대조: 순위는 fuse()가(사실상 CLIP이) 정하므로 "1위인 이유"가 아니라 1·2위 평균과
    # 수치를 견준 결과로 쓴다. 검증셋에서 최종 1위가 OpenCV 1위인 경우는 27%뿐이었다.
    comp = result["comparison"]
    cv_label = "선 대조" if gray else "색·선 대조"
    if comp["why_top1"]:
        why = _josa(_ko_list(comp["why_top1"]), "이/가")
        than = f"{top2}보다 " if top2 and top2 != top1 else ""
        lines.append(f"**{cv_label}**: {why} {than}{top1} 평균에 더 가까워요.")
    if top2 and comp["toward_top2"]:
        lines.append(f"**{top2} 쪽에 더 가까운 점**: {_ko_list(comp['toward_top2'])}")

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


# --- 화면(G안)용 데이터 — 계약 밖 보조 함수 (#37) ---------------------------------------


def _artist_names(artist: str) -> tuple[str, str]:
    """화가의 (한글 전체 이름, 한글 짧은 이름). 한글 이름표에 없으면 원래 이름을 그대로 쓴다."""
    return ARTIST_KO.get(artist, (artist, artist))


def _style_key(style: str) -> str:
    return re.sub(r"[\s_\-]+", " ", style).strip().casefold()


_STYLE_KO_BY_KEY = {_style_key(k): v for k, v in STYLE_KO.items()}


def _style_name(style) -> str:
    """화풍의 한글 이름. "Post_Impressionism"·"Post-Impressionism" 모두 "후기 인상주의".
    표에 없으면 밑줄을 공백으로 바꾼 원래 이름을 쓴다."""
    raw = str(style or "")
    return _STYLE_KO_BY_KEY.get(_style_key(raw), raw.replace("_", " ").strip())


def _pct_int(p) -> int:
    """확률(0~1)을 정수 %로. 수가 아니면 0."""
    return round(float(p) * 100) if _finite_number(p) else 0


def _named_pcts(ranked) -> list[dict]:
    """[(화가, 확률), ...] → [{"name": 짧은 한글 이름, "name_orig": 원래 이름, "pct": 정수 %}]."""
    return [
        {"name": _artist_names(str(a))[1], "name_orig": str(a), "pct": _pct_int(p)}
        for a, p in ranked
    ]


def _top1_style(result: dict, top1: str) -> str:
    """1위 화가의 대표 화풍. 1위 화가의 비슷한 명화에 붙은 화풍을 먼저 쓰고, 없으면 CLIP 화풍 1위."""
    for work in result.get("similar") or []:
        if work.get("artist") == top1 and work.get("style"):
            return str(work["style"])
    styles = result.get("styles_top3") or []
    return str(styles[0][0]) if styles else ""


def _radar_view(result: dict, top1: str, top2: str | None) -> dict:
    """레이더 좌표. 내 값과 1위 화가 평균을 0~1로 자른다(_radar_value 규칙). 스케치면 선 특징 5개만."""
    feats = result.get("features") or {}
    profile = result.get("top1_profile") or {}
    comp = result.get("comparison") or {}
    keys = LINE_FEATURES_FOR_RADAR if result.get("gray") else tuple(FEATURE_KO)
    names = [f for f in keys if _finite_number(feats.get(f)) and _usable_stat(profile.get(f))]
    near = [f for f in comp.get("why_top1", []) if f in names]
    far = [f for f in comp.get("toward_top2", []) if f in names]
    axes = [
        {
            "key": f,
            "label": FEATURE_KO.get(f, f),
            "mine": _radar_value(float(feats[f])),
            "avg": _radar_value(float(profile[f][0])),
            "near": f in near,
            "far": f in far,
        }
        for f in names
    ]
    return {
        "axes": axes,
        "artist": _artist_names(top1)[1],
        "artist2": _artist_names(top2)[1] if top2 else "",
        "near": [FEATURE_KO.get(f, f) for f in near],
        "far": [FEATURE_KO.get(f, f) for f in far],
    }


def _hex(color) -> str | None:
    """[r, g, b](0~255) → "#rrggbb". 모양이 틀리면 None."""
    if not isinstance(color, (list, tuple)) or len(color) != 3:
        return None
    if not all(_finite_number(c) for c in color):
        return None
    r, g, b = (min(255, max(0, round(float(c)))) for c in color)
    return f"#{r:02x}{g:02x}{b:02x}"


def _palette_hex(feats) -> list[str] | None:
    """특징의 palette를 hex 5개로. 없거나 모양이 틀린 색이 있으면 None(화면이 그 칸을 숨긴다)."""
    palette = feats.get("palette") if isinstance(feats, dict) else None
    if not isinstance(palette, (list, tuple)) or not palette:
        return None
    out = [_hex(c) for c in list(palette)[:PALETTE_LEN]]
    if not all(out):
        return None
    # 내 사진과 명화의 대표색을 나란히 비교하기 쉽게 어두운 색 → 밝은 색 순으로 놓는다.
    return sorted(out, key=_luminance)


def _luminance(hex_color: str) -> float:
    """hex 색의 상대 밝기(sRGB → 선형, Rec. 709 가중치). 0(검정)~1(흰색)."""
    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _kind(result: dict) -> str:
    """기록·명화 페이지의 종류. 흑백이면 스케치, 아니면 input_type(모르면 사진)."""
    if result.get("gray"):
        return KIND_KO["sketch"]
    return KIND_KO.get(result.get("input_type"), KIND_KO["photo"])


def _work_view(work: dict, axes: list[dict], top1_short: str, low: bool) -> dict:
    """명화 한 점의 화면용 값. 특징이 있으면 대표색 hex 5개와 레이더 값(색·선 페이지 축과 같은
    축, 0~1)을 넣고, 내 값과 차이가 가장 작은 축 2개를 near, 가장 큰 축 2개를 far로 고른다."""
    artist = str(work.get("artist") or "")
    full, short = _artist_names(artist)
    style = str(work.get("style") or "")
    wid = str(work.get("id") or "")
    top1_work = bool(work.get("top1_work")) and not low
    feats = work.get("features") if isinstance(work.get("features"), dict) else None
    image = work.get("image")
    image = image if isinstance(image, str) and image.startswith("data:image/") else None

    radar = None
    near: list[str] = []
    far: list[str] = []
    if feats is not None and axes and all(_finite_number(feats.get(a["key"])) for a in axes):
        radar = {a["key"]: _radar_value(float(feats[a["key"]])) for a in axes}
        gaps = sorted(axes, key=lambda a: (abs(a["mine"] - radar[a["key"]]), a["key"]))
        near = [a["key"] for a in gaps[:2]]
        far = [a["key"] for a in reversed(gaps) if a["key"] not in near][:2]

    return {
        "id": wid,
        "artist": full,
        "short": short,
        "artist_orig": artist,
        "label": f"{short} #{wid}" if wid else short,
        "style": _style_name(style),
        "style_orig": style,
        "pct": max(0, min(100, _pct_int(work.get("score")))),
        "top1_work": top1_work,
        "eyebrow": f"1위 화가 {top1_short}의 작품 중에서" if top1_work else "화가와 상관없이 고른",
        "title": "가장 닮은 명화예요" if top1_work else "가장 비슷한 명화예요",
        "image": image,
        "palette": _palette_hex(feats),
        "radar": radar,
        "near_keys": near,
        "far_keys": far,
        "near": [FEATURE_KO.get(k, k) for k in near],
        "far": [FEATURE_KO.get(k, k) for k in far],
    }


def _compare_view(result: dict, works, axes: list[dict], top1_short: str, low: bool):
    """명화 페이지 값(FR7.4, FR8). works가 비어 있으면 None(화면이 명화 페이지를 숨긴다, FR8.9)."""
    works = [w for w in (works or []) if isinstance(w, dict)]
    if not works:
        return None
    items = [_work_view(w, axes, top1_short, low) for w in works]
    kind = _kind(result)
    return {
        "eyebrow": items[0]["eyebrow"],
        "title": items[0]["title"],
        "kind_note": KIND_NOTE.get(kind, ""),
        "mine_palette": _palette_hex(result.get("features")),
        "works": items,
    }


def build_view(result: dict, works: list[dict] | None = None) -> dict:
    """G안 화면에 필요한 값을 JSON으로 바꿀 수 있는 dict로 만든다. result와 works만 읽는다
    (추가 계산 없음).

    result 형식은 contracts/interfaces.md(app.analyze 반환)를 따른다. 화면은 result를 직접 읽지
    않고 이 dict만 쓴다. 키: head, level, top3, views, low, radar, styles, keywords, metrics,
    gray, disclaimer, source, compare, kind, history_name.

    works는 app.py가 고른 명화 비교용 목록이다:
    [{"id", "artist", "style", "score", "top1_work", "image": data URL | None,
    "features": extract_features() 결과 | None}]. 비어 있으면 compare는 None.
    """
    top3 = list(result["top3"])
    conf = result["confidence"]
    level = conf["level"]
    top1 = str(top3[0][0])
    top2 = str(top3[1][0]) if len(top3) > 1 else None
    full, short = _artist_names(top1)
    style = _top1_style(result, top1)
    low = level == "낮음"

    clip_first = str(result["p_clip_top"][0][0]) if result["p_clip_top"] else ""
    cv_first = str(result["p_cv_top"][0][0]) if result["p_cv_top"] else ""

    # 등급 문구는 결과 카드(#22)와 같은 9칸 문구표를 쓴다. "낮음"이면 제목이 그 문구라 배지에서는 뺀다.
    _, level_text = _level_text(result.get("input_type"), level)
    if low:
        title = level_text.rstrip(".")
        sub = "두 관점의 결과를 따로 보여 드려요"
    else:
        title = full
        sub = " · ".join(s for s in (top1, _style_name(style)) if s)

    radar = _radar_view(result, top1, top2)

    return {
        "head": {
            "intro": TYPE_INTRO.get(result.get("input_type"), "이 이미지는"),
            "title": title,
            "sub": sub,
            "name": full,
            "short": short,
            "name_orig": top1,
            "style": _style_name(style),
            "style_orig": style,
            "pct": _pct_int(top3[0][1]),
        },
        "level": {
            "label": level,
            "bars": LEVEL_BARS.get(level, 1),
            "note": "" if low else level_text,
        },
        "top3": [dict(rank=i, **item) for i, item in enumerate(_named_pcts(top3), 1)],
        "views": {
            "clip": _artist_names(clip_first)[1],
            "cv": _artist_names(cv_first)[1],
            "same": clip_first == cv_first,
        },
        "low": (
            {"clip": _named_pcts(result["p_clip_top"]), "cv": _named_pcts(result["p_cv_top"])}
            if low
            else None
        ),
        "radar": radar,
        "styles": [
            {"name": _style_name(s), "name_orig": str(s), "pct": _pct_int(p)}
            for s, p in result["styles_top3"]
        ],
        "keywords": [str(k) for k, _ in result["keywords"]],
        "metrics": [
            {
                "label": "1·2위 차이",
                "value": round(float(conf["margin"]), 2),
                "note": "클수록 1위가 뚜렷해요",
            },
            {
                "label": "엔트로피",
                "value": round(float(conf["entropy"]), 2),
                "note": "작을수록 결과가 모여요",
            },
            {
                "label": "관점 차이 (JSD)",
                "value": round(float(conf["jsd"]), 2),
                "note": "작을수록 두 관점이 비슷해요",
            },
            {
                "label": "데이터셋 유사도",
                "value": round(float(conf["max_sim"]), 2),
                "note": "가장 닮은 명화 기준",
            },
        ],
        "gray": bool(result.get("gray")),
        "disclaimer": DISCLAIMER,
        "source": SOURCE_NOTE,
        "compare": _compare_view(result, works, radar["axes"], short, low),
        "kind": _kind(result),
        "history_name": NO_MATCH_NAME if low else full,
    }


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
