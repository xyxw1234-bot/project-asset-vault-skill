from pathlib import Path
from math import sqrt, ceil
from PIL import Image, ImageDraw, ImageFont
import qrcode

ROOT = Path(__file__).resolve().parents[1]
MASTER = Path('/opt/data/image_cache/img_0dddc651e5bc.jpg')
OUT = ROOT / 'promo' / 'project-asset-vault-poster.png'
HERO = Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_063105_35e5f006.png')
CASE = Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_055842_26dcac3e.png')
ICONS = [
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050049_da7b34de.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050152_d5472a2b.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050255_7f6932f0.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050438_fbba20a0.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_050514_5a07b9c1.png'),
    Path('/opt/data/cache/images/openai_codex_gpt-image-2-high_20260723_055554_56c7ff63.png'),
]
REGULAR = ROOT / 'assets/fonts/NotoSansSC-Regular.otf'
BOLD = ROOT / 'assets/fonts/NotoSansSC-Bold.otf'
NAVY = (10, 59, 143)
INK = (8, 48, 118)
BODY = (29, 75, 138)
PALE = (232, 246, 255)
CASE_BG = (244, 251, 255)
WHITE = (255, 255, 255)


def F(size, weight='regular'):
    return ImageFont.truetype(str(BOLD if weight == 'bold' else REGULAR), size)


def text_center(draw, text, y, fnt, color, cx):
    box = draw.textbbox((0, 0), text, font=fnt)
    draw.text((round(cx - (box[2] - box[0]) / 2), y), text, font=fnt, fill=color)


def text_centered_in_box(draw, text, box, fnt, color):
    """Center the actual visible glyph bounds, not Pillow's nominal baseline."""
    x1, y1, x2, y2 = box
    left, top, right, bottom = draw.textbbox((0, 0), text, font=fnt)
    x = x1 + ((x2-x1) - (right-left)) / 2 - left
    y = y1 + ((y2-y1) - (bottom-top)) / 2 - top
    draw.text((round(x), round(y)), text, font=fnt, fill=color)


def fit_font(text, max_width, nominal, weight='regular'):
    for size in range(nominal, 11, -1):
        candidate = F(size, weight)
        if candidate.getbbox(text)[2] <= max_width:
            return candidate
    return F(12, weight)


def crop_to_cover(path, size, anchor='center'):
    """Resize a generated scene to fill a destination without distortion."""
    src = Image.open(path).convert('RGB')
    w, h = size
    scale = max(w / src.width, h / src.height)
    src = src.resize((round(src.width * scale), round(src.height * scale)), Image.Resampling.LANCZOS)
    if anchor == 'left':
        x = 0
    elif anchor == 'right':
        x = src.width - w
    else:
        x = (src.width - w) // 2
    y = (src.height - h) // 2
    return src.crop((x, y, x+w, y+h))


def soft_scene(im, path, rect, base_color, fade_left=0, fade_right=0, anchor='center', shift_x=0):
    """Replace an image slot from a clean backing, then feather only empty visual edges."""
    x1, y1, x2, y2 = rect
    w, h = x2-x1, y2-y1
    # Eliminate the old template scene first. This is vital: transparent pixels must
    # never expose old faces/objects under the new visual.
    backing = Image.new('RGB', (w, h), base_color)
    scene_source = crop_to_cover(path, (w, h), anchor)
    # A small deliberate translation repositions a scene while the exposed edge
    # remains the same backing colour, avoiding a new hard vertical crop.
    if shift_x:
        shifted = Image.new('RGB', (w, h), base_color)
        shifted.paste(scene_source, (shift_x, 0))
        scene_source = shifted
    scene = scene_source.convert('RGBA')
    alpha = Image.new('L', (w, h), 255)
    a = alpha.load()
    for x in range(w):
        level = 255
        if fade_left and x < fade_left:
            level = min(level, int(255 * (x / fade_left)))
        if fade_right and x >= w-fade_right:
            level = min(level, int(255 * ((w-1-x) / fade_right)))
        for y in range(h):
            a[x, y] = max(0, min(255, level))
    backing.paste(scene, (0, 0), alpha)
    im.paste(backing, (x1, y1))


def round_left_corners(draw, x, y, height, radius, background):
    """Cut only the exposed left corners of an inserted illustration to the card radius."""
    for offset in range(radius):
        inset = ceil(radius - sqrt(max(0, radius*radius - (radius-offset)**2)))
        draw.line((x, y+offset, x+inset, y+offset), fill=background)
        draw.line((x, y+height-1-offset, x+inset, y+height-1-offset), fill=background)


def foreground_icon(path, display_size):
    """Remove generated white canvas, crop to visual bounds, retain soft shadow."""
    src = Image.open(path).convert('RGBA')
    pix = src.load()
    for y in range(src.height):
        for x in range(src.width):
            r, g, b, _ = pix[x, y]
            chroma = max(r, g, b) - min(r, g, b)
            value = min(r, g, b)
            # Full white canvas disappears. Pale gray shadow remains subtly visible.
            if value >= 250 and chroma < 7:
                pix[x, y] = (r, g, b, 0)
            elif value >= 233 and chroma < 9:
                pix[x, y] = (r, g, b, int((250-value) * 12.0))
    alpha = src.getchannel('A')
    bbox = alpha.getbbox()
    if bbox:
        src = src.crop(bbox)
    src.thumbnail(display_size, Image.Resampling.LANCZOS)
    return src


# Exact raster master: all unlisted geometry, shadows, rounded blocks and background
# pixels are retained from the relationship-map capability-poster reference.
im = Image.open(MASTER).convert('RGB')
d = ImageDraw.Draw(im)

# ── Hero scene ──────────────────────────────────────────────────────────────
# Full approved hero union is cleaned first. The scene is only visible on the
# right; its 160px left alpha ramp matches the reference's soft photographic field.
# Replace the entire top zone with one continuous ice-blue field before compositing
# the new scene. This removes inherited title/people pixels and eliminates the
# visible rectangular "text safe area" that a local patch would create.
for xx in range(943):
    t = xx / 942
    color = (
        round(239 * (1-t) + 228 * t),
        round(248 * (1-t) + 244 * t),
        255,
    )
    d.line((xx, 0, xx, 424), fill=color)
soft_scene(im, HERO, (241, 0, 943, 424), PALE, fade_left=400, fade_right=42, anchor='left', shift_x=-24)
d = ImageDraw.Draw(im)

# ── Header ─────────────────────────────────────────────────────────────────
# The reference uses Chinese corner quotation marks, not curly quotation marks.
d.rounded_rectangle((47, 59, 330, 116), radius=30, fill=NAVY)
text_centered_in_box(d, '「节点引擎」能力包', (47, 59, 330, 116), F(22, 'bold'), WHITE)
# The top zone has already been rebuilt from a continuous clean backing, so no
# rectangular title-cleanup patch is needed here.
d.text((47, 151), '项目资料库', font=F(64, 'bold'), fill=INK)
d.text((47, 258), '把你的各类资料、文件等', font=F(27, 'bold'), fill=INK)
d.text((47, 304), '沉淀为可智能调用的项目资产', font=F(27, 'bold'), fill=INK)

# ── Value band ──────────────────────────────────────────────────────────────
d.rounded_rectangle((47, 426, 895, 557), radius=26, fill=NAVY)
# Centre the two-line value statement as one visual group within the blue band.
text_centered_in_box(d, '不让重要资料散落，陪你把项目资料管好', (78, 447, 864, 489), F(33, 'bold'), WHITE)
text_centered_in_box(d, '保存 · 分类 · 检索 · 复用', (78, 498, 864, 530), F(24), WHITE)

# ── Capability heading and six strict 3+3 cards ───────────────────────────
# Rebuild the heading's text field only, preserving reference ornaments.
d.rectangle((360, 602, 584, 656), fill=WHITE)
# Move the visible glyph center onto the ornaments' y=631 midline.
text_centered_in_box(d, '能力一览', (360, 609, 584, 653), F(40, 'bold'), INK)
# Ornaments must sit on either side and remain separated from the heading.
d.line((290, 631, 350, 631), fill=(222, 236, 253), width=5)
d.ellipse((342, 623, 354, 635), fill=(104, 166, 244))
d.line((590, 631, 650, 631), fill=(222, 236, 253), width=5)
d.ellipse((592, 623, 604, 635), fill=(104, 166, 244))
# Switching 3+2 to 3+3 changes the full lower grid geometry. Clear the lower
# panel interior without painting across its two bottom rounded corners.
d.rounded_rectangle((49, 659, 893, 1156), radius=24, fill=WHITE)

cards = [
    # x1,y1,x2,y2,title,subtitle, icon visual size
    (79, 672, 327, 910, '1）资料分组', '项目资料一处清晰', (88, 88)),
    (351, 672, 593, 910, '2）文件与链接归档', '文件、网址、飞书链接都能保存', (94, 88)),
    (617, 672, 863, 910, '3）快速搜索调用', '按项目、名称、正文快速找到', (90, 90)),
    (79, 931, 327, 1140, '4）版本与回收站', '新版不覆盖，误删还能恢复', (88, 82)),
    (351, 931, 593, 1140, '5）关联项目资料', '把项目线索与资料连接起来', (94, 82)),
    (617, 931, 863, 1140, '6）按需自定义', '分组、标签和流程由您决定', (88, 82)),
]
for index, (x1, y1, x2, y2, title, subtitle, icon_size) in enumerate(cards):
    # Card border occupies 2px; paint only its genuinely flat safe interior.
    d.rounded_rectangle((x1+3, y1+3, x2-3, y2-3), radius=18, fill=(254, 254, 255))
    icon = foreground_icon(ICONS[index], icon_size)
    ix = (x1+x2-icon.width)//2
    # Centre the icon+two-line-copy stack vertically within each small card.
    iy = y1 + (35 if index < 3 else 31)
    im.paste(icon, (ix, iy), icon)
    d = ImageDraw.Draw(im)
    # Tighter icon-to-copy rhythm, shifted as one balanced group to card centre.
    title_y = 812 if index < 3 else 1053
    sub_y = 844 if index < 3 else 1085
    title_font = fit_font(title, (x2-x1)-24, 22, 'bold')
    sub_font = fit_font(subtitle, (x2-x1)-24, 16, 'regular')
    text_center(d, title, title_y, title_font, INK, (x1+x2)//2)
    text_center(d, subtitle, sub_y, sub_font, BODY, (x1+x2)//2)
    # Continuous crisp template stroke goes on last—never covered by alpha art.
    d.rounded_rectangle((x1, y1, x2, y2), radius=21, outline=(204, 225, 252), width=2)

# ── Example / proof panel ───────────────────────────────────────────────────
# The reference panel runs photographic content into its text field gradually,
# rather than ending at a hard vertical crop. We rebuild the whole left visual
# union against the same pale case backing and feather over 180 pixels.
soft_scene(im, CASE, (48, 1180, 535, 1451), CASE_BG, fade_left=0, fade_right=190, anchor='left')
d = ImageDraw.Draw(im)
# Match the outer card's 24px radius on the exposed illustration side.
round_left_corners(d, 48, 1180, 271, 23, CASE_BG)
# The scene has faded fully to the native panel colour before the copy starts.
d.rectangle((535, 1181, 893, 1451), fill=CASE_BG)
# The four-line proof-copy group is centred vertically in the 273px card.
d.text((548, 1227), '资料不只是保存，', font=F(37, 'bold'), fill=INK)
d.text((548, 1277), '更要随时能调用。', font=F(37, 'bold'), fill=INK)
d.text((548, 1340), '把文件、链接与结论，', font=F(20), fill=BODY)
d.text((548, 1373), '沉淀为可复用的项目资产。', font=F(20), fill=BODY)
d.rounded_rectangle((47, 1179, 895, 1452), radius=24, outline=(203, 229, 252), width=2)

# ── CTA / QR ───────────────────────────────────────────────────────────────
d.rounded_rectangle((47, 1478, 895, 1643), radius=26, fill=NAVY)
# Shift the two-line CTA group up by 4px while keeping it vertically balanced in the card.
d.text((92, 1514), '请扫码安装项目资料库', font=F(38, 'bold'), fill=WHITE)
d.text((92, 1573), '长按识别二维码，复制安装文案后发送给节点引擎', font=F(19), fill=WHITE)
d.rounded_rectangle((694, 1491, 830, 1626), radius=12, fill=WHITE)
qr_url = 'http://47.105.114.119/feynman-h5/project-asset-vault/'
qr = qrcode.make(qr_url).convert('RGB').resize((118, 118), Image.Resampling.NEAREST)
im.paste(qr, (703, 1500))

im.save(OUT, quality=98)
print(OUT)
