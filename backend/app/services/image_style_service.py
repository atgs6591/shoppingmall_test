from __future__ import annotations

from io import BytesIO
from PIL import Image


def _closest_color_name(r: int, g: int, b: int) -> str:
    palette = {
        "빨간색": (210, 60, 60),
        "핑크": (224, 120, 160),
        "주황": (230, 140, 70),
        "노란색": (230, 210, 80),
        "초록": (80, 150, 90),
        "파란색": (70, 110, 190),
        "보라": (140, 90, 180),
        "블랙": (40, 40, 40),
        "화이트": (230, 230, 230),
        "그레이": (150, 150, 150),
        "베이지": (205, 185, 150),
        "브라운": (120, 90, 60),
    }

    def dist(a: tuple[int, int, int], c: tuple[int, int, int]) -> float:
        return ((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2 + (a[2] - c[2]) ** 2) ** 0.5

    rgb = (r, g, b)
    best = min(palette.items(), key=lambda kv: dist(rgb, kv[1]))
    return best[0]


def _infer_item_from_filename(filename: str) -> str:
    name = (filename or "").lower()
    table = {
        "cardigan": "가디건",
        "hood": "후드",
        "zip": "집업",
        "coat": "코트",
        "jacket": "자켓",
        "skirt": "스커트",
        "dress": "원피스",
        "shirt": "셔츠",
        "tee": "티셔츠",
        "knit": "니트",
        "sweater": "니트",
        "가디건": "가디건",
        "니트": "니트",
        "원피스": "원피스",
        "스커트": "스커트",
        "자켓": "자켓",
        "코트": "코트",
    }
    for key, value in table.items():
        if key in name:
            return value
    return "니트"


def infer_style_from_image(image_bytes: bytes, filename: str | None = None) -> dict:
    image = Image.open(BytesIO(image_bytes)).convert("RGB")
    image.thumbnail((200, 200))
    pixels = list(image.getdata())
    n = max(1, len(pixels))
    r = sum(px[0] for px in pixels) // n
    g = sum(px[1] for px in pixels) // n
    b = sum(px[2] for px in pixels) // n

    color = _closest_color_name(r, g, b)
    item = _infer_item_from_filename(filename or "")

    query = f"여자 {color} {item}"
    return {
        "query": query,
        "tags": {
            "gender": "여자",
            "color": color,
            "item": item,
            "season": "봄",
        },
        "note": "MVP 추론(색상 평균 + 파일명 키워드 기반)이라 정확도는 제한적입니다.",
    }
