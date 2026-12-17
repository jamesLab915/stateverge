"""生成 1280x720 封面：作品图 cover + 暗角渐变 + 大标题 + 频道角标。"""
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from config import CHANNEL_NAME, FONT_PATH, TITLE_FONT_PATH

TW, TH = 1280, 720


def _font(path, size):
    try:
        return ImageFont.truetype(path, size, index=0) if path.lower().endswith(".ttc") else ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def make_thumbnail(image_path: str, out_path: str, artwork_cn: str, artist: str) -> str:
    src = Image.open(image_path).convert("RGB")
    sw, sh = src.size
    cover = max(TW / sw, TH / sh)
    img = src.resize((max(1, round(sw * cover)), max(1, round(sh * cover))), Image.LANCZOS)
    bx, by = (img.size[0] - TW) // 2, (img.size[1] - TH) // 2
    img = img.crop((bx, by, bx + TW, by + TH))

    # 底部暗化条带，保证标题可读
    overlay = Image.new("RGB", (TW, TH), (0, 0, 0))
    mask = Image.new("L", (TW, TH), 0)
    md = ImageDraw.Draw(mask)
    for y in range(TH):
        md.line([(0, y), (TW, y)], fill=int(200 * max(0, (y - TH * 0.45) / (TH * 0.55))))
    img = Image.composite(overlay, img, mask)
    img = ImageEnhance.Color(img).enhance(1.08)

    d = ImageDraw.Draw(img)
    ft = _font(TITLE_FONT_PATH, 132)
    title = f"《{artwork_cn}》"
    b = d.textbbox((0, 0), title, font=ft)
    tw = b[2] - b[0]
    tx, ty = (TW - tw) // 2, int(TH * 0.60)
    # 描边
    for dx in (-3, 0, 3):
        for dy in (-3, 0, 3):
            d.text((tx + dx, ty + dy), title, font=ft, fill=(0, 0, 0))
    d.text((tx, ty), title, font=ft, fill=(248, 246, 240))

    fsub = _font(FONT_PATH, 40)
    sub = f"{artist}　·　{CHANNEL_NAME}"
    sb = d.textbbox((0, 0), sub, font=fsub)
    d.text(((TW - (sb[2] - sb[0])) // 2, ty + 150), sub, font=fsub, fill=(220, 205, 160))

    img.save(out_path, "JPEG", quality=90)
    return out_path
