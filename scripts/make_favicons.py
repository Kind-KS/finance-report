#!/usr/bin/env python3
"""금융AllOne 파비콘 PNG/ICO 생성기.

favicon.svg와 같은 도형(빨간 둥근 사각형 + 흰 막대 3개)을 픽셀로 그린다.
사용법: python3 scripts/make_favicons.py   (저장소 루트 기준)
"""
from PIL import Image, ImageDraw

RED = (208, 52, 44)  # #d0342c
WHITE = (255, 255, 255)
SS = 8  # 슈퍼샘플링 배율

# 32 단위 좌표계의 막대: (x0, y0, x1, y1), 불투명도
BARS = [((8.0, 15.3, 12.6, 24.0), 0.78),
        ((13.7, 10.3, 18.3, 24.0), 0.90),
        ((19.4, 5.3, 24.0, 24.0), 1.00)]


def draw_icon(size: int, bleed: bool) -> Image.Image:
    big = size * SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if bleed:
        d.rectangle([0, 0, big - 1, big - 1], fill=RED)
        k = big / 32 * 0.86          # 내용을 조금 줄이고
        dy = 1.35 * k                 # 세로 가운데로 내린다
    else:
        d.rounded_rectangle([0, 0, big - 1, big - 1], radius=8 * big / 32, fill=RED)
        k = big / 32
        dy = 0

    for (x0, y0, x1, y1), alpha in BARS:
        box = [x0 * k, y1 * k + dy - (y1 - y0) * k, x1 * k, y1 * k + dy]
        r = min(2.3 * k, (box[2] - box[0]) / 2, (box[3] - box[1]) / 2)
        d.rounded_rectangle(box, radius=r, fill=WHITE + (int(round(255 * alpha)),))
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    draw_icon(16, False).save("favicon-16x16.png")
    draw_icon(32, False).save("favicon-32x32.png")
    draw_icon(48, False).save("favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    draw_icon(180, True).convert("RGB").save("apple-touch-icon.png")
    draw_icon(192, False).save("icon-192.png")
    draw_icon(512, False).save("icon-512.png")
    print("favicon-16x16.png · favicon-32x32.png · favicon.ico · apple-touch-icon.png · icon-192.png · icon-512.png")


if __name__ == "__main__":
    main()
