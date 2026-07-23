from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import qrcode

ROOT = Path(__file__).resolve().parents[1]
MASTER = Path('/opt/data/image_cache/img_0dddc651e5bc.jpg')
OUT = ROOT / 'promo' / 'project-asset-vault-poster.png'
HERO = Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_045732_51371552.png')
CASE = Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_045833_f223f1dc.png')
ICONS = [
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050049_da7b34de.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050152_d5472a2b.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050255_7f6932f0.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050438_fbba20a0.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050514_5a07b9c1.png'),
]
REGULAR = ROOT / 'assets/fonts/NotoSansSC-Regular.otf'
BOLD = ROOT / 'assets/fonts/NotoSansSC-Bold.otf'
NAVY = (11, 59, 143)
INK = (9, 48, 118)
BODY = (28, 75, 139)
PALE = (232, 246, 255)
WHITE = (255, 255, 255)


def font(size, bold=False):
    return ImageFont.truetype(str(BOLD if bold else REGULAR), size)


def centered(draw, y, text, fnt, color, center_x=471):
    box = draw.textbbox((0, 0), text, font=fnt)
    draw.text((center_x - (box[2] - box[0]) / 2, y), text, font=fnt, fill=color)


def white_to_alpha(source):
    """Keep 3D icon and soft shadow, discard the generated white canvas."""
    image = source.convert('RGBA')
    px = image.load()
    for yy in range(image.height):
        for xx in range(image.width):
            r, g, b, _ = px[xx, yy]
            # Pure/near-white backgrounds disappear; shadows remain partially visible.
            whiteness = min(r, g, b)
            if whiteness > 248:
                px[xx, yy] = (r, g, b, 0)
            elif whiteness > 228 and max(r, g, b) - min(r, g, b) < 12:
                alpha = int((248 - whiteness) * 12.75)
                px[xx, yy] = (r, g, b, max(0, min(255, alpha)))
    return image


def cover(im, source_path, rect, crop_anchor='center'):
    x1, y1, x2, y2 = rect
    src = Image.open(source_path).convert('RGB')
    target_w, target_h = x2-x1, y2-y1
    scale = max(target_w/src.width, target_h/src.height)
    resized = src.resize((round(src.width*scale), round(src.height*scale)), Image.Resampling.LANCZOS)
    if crop_anchor == 'right':
        left = resized.width-target_w
    elif crop_anchor == 'left':
        left = 0
    else:
        left = (resized.width-target_w)//2
    top = (resized.height-target_h)//2
    im.paste(resized.crop((left, top, left+target_w, top+target_h)), (x1, y1))


# The relationship-map poster is the exact raster geometry master. Only declared
# content rectangles below are replaced; all other pixels are retained.
im = Image.open(MASTER).convert('RGB')
d = ImageDraw.Draw(im)

# 1. Hero image: distinct scene, cleaned before compositing, right-side only.
d.rectangle((400, 0, 942, 424), fill=PALE)
cover(im, HERO, (400, 0, 943, 424), crop_anchor='left')
d = ImageDraw.Draw(im)
# gentle left feather to make image join with the untouched template field
fade = Image.new('RGBA', (110, 424), (232, 246, 255, 0))
fd = ImageDraw.Draw(fade)
for x in range(110):
    fd.line((x, 0, x, 424), fill=(232, 246, 255, max(0, 230-int(x*2.05))))
im.paste(fade, (400, 0), fade)
d = ImageDraw.Draw(im)

# 2. Common label and title copy: exact reference anchors, genuine bold weights.
d.rounded_rectangle((47, 59, 330, 116), radius=30, fill=NAVY)
centered(d, 75, '“节点引擎”能力包', font(22, True), WHITE, 188)
d.rectangle((40, 142, 400, 343), fill=PALE)
d.text((47, 151), '项目资料库', font=font(64, True), fill=INK)
d.text((47, 258), '把资料、文件和链接，', font=font(27, True), fill=INK)
d.text((47, 304), '沉淀为可复用的项目资产', font=font(27, True), fill=INK)

# 3. Blue value band: geometry/baseline copied from master.
d.rounded_rectangle((47, 426, 895, 557), radius=26, fill=NAVY)
centered(d, 456, '不让重要资料散落，陪你把项目资料管好', font(33, True), WHITE)
centered(d, 509, '保存 · 分类 · 检索 · 复用', font(24, False), WHITE)

# 4. Feature panel: keep master frame and card geometry; replace only card interiors.
d.rounded_rectangle((280, 604, 662, 655), radius=0, fill=WHITE)
# master heading ornaments re-drawn exactly at their reference coordinates
d.line((290, 631, 350, 631), fill=(222, 236, 253), width=5)
d.ellipse((342, 623, 354, 635), fill=(104, 166, 244))
d.line((590, 631, 650, 631), fill=(222, 236, 253), width=5)
d.ellipse((592, 623, 604, 635), fill=(104, 166, 244))
centered(d, 612, '能力一览', font(40, True), INK)

cards = [
    (79, 672, 327, 910, '1）资料分组', '项目资料一处清晰'),
    (351, 672, 593, 910, '2）文件与链接归档', '文件、网址、飞书链接都能保存'),
    (617, 672, 863, 910, '3）快速搜索调用', '按项目、名称、正文快速找到'),
    (159, 931, 455, 1140, '4）版本与回收站', '新版不覆盖，误删还能恢复'),
    (483, 931, 767, 1140, '5）关联项目资料', '把项目线索与资料连接起来'),
]
for i, (x1, y1, x2, y2, title, subtitle) in enumerate(cards):
    # clear content only safely inside original card outline
    d.rectangle((x1+3, y1+3, x2-3, y2-3), fill=(254, 254, 255))
    # remove residual old label field without changing border
    d.rectangle((x1+8, y1+124, x2-8, y2-8), fill=(254, 254, 255))
    icon = white_to_alpha(Image.open(ICONS[i]))
    icon.thumbnail((104, 104), Image.Resampling.LANCZOS)
    ix = (x1+x2-icon.width)//2
    iy = y1 + (14 if i < 3 else 9)
    im.paste(icon, (ix, iy), icon)
    d = ImageDraw.Draw(im)
    # reference first row title baseline y=829; second y=1072
    title_y = y1 + (155 if i < 3 else 136)
    sub_y = y1 + (193 if i < 3 else 171)
    centered(d, title_y, title, font(22, True), INK, (x1+x2)//2)
    centered(d, sub_y, subtitle, font(15, False), BODY, (x1+x2)//2)
    # restore the complete rounded card stroke after clearing/replacing its interior
    d.rounded_rectangle((x1, y1, x2, y2), radius=21, outline=(204, 225, 252), width=2)

# 5. Case panel: a separate illustration (not hero reuse), card and its border retained.
d.rounded_rectangle((48, 1180, 549, 1451), radius=0, fill=(244, 251, 255))
cover(im, CASE, (48, 1180, 549, 1451), crop_anchor='left')
# fade at right edge under the unchanged text field
fade2 = Image.new('RGBA', (80, 271), (244, 251, 255, 0))
fd2 = ImageDraw.Draw(fade2)
for x in range(80):
    fd2.line((x, 0, x, 271), fill=(244, 251, 255, int(x/79*245)))
im.paste(fade2, (469, 1180), fade2)
d = ImageDraw.Draw(im)
d.rectangle((550, 1182, 892, 1450), fill=(244, 251, 255))
d.text((570, 1244), '资料不只是保存，', font=font(37, True), fill=INK)
d.text((570, 1294), '更要随时能调用。', font=font(37, True), fill=INK)
d.text((570, 1357), '把文件、链接与结论，', font=font(20, False), fill=BODY)
d.text((570, 1390), '沉淀为可复用的项目资产。', font=font(20, False), fill=BODY)

# restore the case card outline on top
# radius remains outside its filled region untouched, re-draw crisp inner borders
d.rounded_rectangle((47, 1179, 895, 1452), radius=24, outline=(203, 229, 252), width=2)

# 6. CTA: preserve master container footprint & QR holder, substitute text and functioning QR.
d.rounded_rectangle((47, 1478, 895, 1643), radius=26, fill=NAVY)
d.text((92, 1518), '请扫码安装项目资料库', font=font(38, True), fill=WHITE)
d.text((92, 1577), '长按识别二维码，复制安装文案后发送给节点引擎', font=font(19, False), fill=WHITE)
d.rounded_rectangle((694, 1491, 830, 1626), radius=12, fill=WHITE)
url = 'https://xyxw1234-bot.github.io/project-asset-vault-skill/'
qr = qrcode.make(url).convert('RGB').resize((118, 118), Image.Resampling.NEAREST)
im.paste(qr, (703, 1500))

im.save(OUT, quality=98)
print(OUT)
