# -*- coding: utf-8 -*-
"""自绘「看图写话」教学简笔画（PIL 绘制，可复现，非真实人物照片）。

输出：data/pic1.jpg（640×420）
画面：晴天、公园草地、一个小女孩在放风筝、一棵树、太阳和云。
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import weekpath  # noqa: E402

from PIL import Image, ImageDraw  # noqa: E402

W, H = 640, 420
SKY = (186, 220, 247)
GRASS = (126, 196, 112)
SUN = (255, 206, 64)
TRUNK = (141, 94, 60)
LEAF = (88, 163, 86)
SKIN = (255, 224, 189)

img = Image.new("RGB", (W, H), SKY)
d = ImageDraw.Draw(img)

# 草地 + 远处小山坡
d.rectangle([0, 300, W, H], fill=GRASS)
d.ellipse([-140, 250, 260, 400], fill=(110, 182, 100))
d.ellipse([420, 268, 760, 410], fill=(110, 182, 100))

# 太阳 + 光芒
cx, cy, r = 540, 80, 34
d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=SUN)
for a in range(0, 360, 30):
    x1 = cx + math.cos(math.radians(a)) * (r + 8)
    y1 = cy + math.sin(math.radians(a)) * (r + 8)
    x2 = cx + math.cos(math.radians(a)) * (r + 22)
    y2 = cy + math.sin(math.radians(a)) * (r + 22)
    d.line([x1, y1, x2, y2], fill=SUN, width=4)

# 云
for dx, dy, rr in [(0, 0, 22), (26, -8, 26), (56, 0, 20), (28, 10, 24)]:
    d.ellipse([300 + dx - rr, 72 + dy - rr, 300 + dx + rr, 72 + dy + rr], fill=(255, 255, 255))

# 树
d.rectangle([90, 230, 112, 322], fill=TRUNK)
for ex, ey, er in [(101, 215, 44), (70, 236, 30), (132, 236, 30)]:
    d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=LEAF)

# 小花（草地上）
for fx, fy in [(180, 345), (500, 360), (560, 335), (60, 380)]:
    d.ellipse([fx - 5, fy - 5, fx + 5, fy + 5], fill=(255, 160, 190))
    d.line([fx, fy + 5, fx, fy + 16], fill=(60, 140, 70), width=2)

# 小女孩（面朝右，举着风筝线）
bx, by = 300, 302
d.line([bx - 10, by - 6, bx - 14, by + 10], fill=SKIN, width=6)   # 左腿
d.line([bx + 10, by - 6, bx + 14, by + 10], fill=SKIN, width=6)   # 右腿
d.polygon([(bx - 22, by - 60), (bx + 22, by - 60), (bx + 34, by - 6), (bx - 34, by - 6)],
          fill=(235, 110, 120))                                   # 红裙子
d.line([bx - 18, by - 52, bx - 48, by - 82], fill=SKIN, width=6)  # 左臂举高
d.line([bx + 18, by - 52, bx + 40, by - 40], fill=SKIN, width=6)  # 右臂
d.ellipse([bx - 18, by - 96, bx + 18, by - 60], fill=SKIN)        # 头
d.chord([bx - 20, by - 104, bx + 20, by - 64], 180, 360, fill=(60, 50, 45))  # 头发
d.ellipse([bx - 8, by - 84, bx - 4, by - 80], fill=(40, 40, 40))  # 左眼
d.ellipse([bx + 4, by - 84, bx + 8, by - 80], fill=(40, 40, 40))  # 右眼
d.arc([bx - 5, by - 76, bx + 7, by - 66], 0, 180, fill=(180, 60, 60), width=2)  # 微笑

# 风筝线 + 风筝
d.line([bx - 48, by - 82, 430, 150], fill=(90, 90, 90), width=2)
kx, ky = 432, 118
d.polygon([(kx, ky - 36), (kx + 28, ky), (kx, ky + 36), (kx - 28, ky)],
          fill=(250, 180, 70), outline=(170, 110, 30))
d.line([(kx - 28, ky), (kx + 28, ky)], fill=(170, 110, 30), width=2)
d.line([(kx, ky - 36), (kx, ky + 36)], fill=(170, 110, 30), width=2)
d.line([(kx, ky + 36), (kx - 10, ky + 58), (kx + 6, ky + 78)],
       fill=(200, 80, 80), width=2)  # 风筝尾巴

out = weekpath.data_path("pic1.jpg")
img.save(out, "JPEG", quality=95)
print("已生成", out, os.path.getsize(out), "bytes")
