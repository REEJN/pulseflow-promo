import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT_DIR = "/home/antigravity/pulseflow-promo/assets"
os.makedirs(OUT_DIR, exist_ok=True)

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def load_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()

def draw_rounded_rect(draw, xy, radius, fill, outline=None, width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)

def make_gradient_bg(w, h, top_col, bot_col):
    img = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(h - 1, 1)
        r = int(top_col[0] * (1 - t) + bot_col[0] * t)
        g = int(top_col[1] * (1 - t) + bot_col[1] * t)
        b = int(top_col[2] * (1 - t) + bot_col[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b, 255))
    return img

def create_main_dashboard():
    w, h = 1920, 1200
    img = make_gradient_bg(w, h, (11, 15, 30), (18, 22, 46))
    draw = ImageDraw.Draw(img)

    # Subtle ambient glow blobs
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([200, -100, 900, 600], fill=(56, 189, 248, 45))
    gdraw.ellipse([1100, 500, 1900, 1250], fill=(168, 85, 247, 50))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)

    # Top macOS-style bar
    draw_rounded_rect(draw, [40, 35, w - 40, h - 35], 36, fill=(17, 24, 39, 210), outline=(255, 255, 255, 35), width=2)
    # Traffic lights
    for i, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        draw.ellipse([85 + i * 32, 72, 105 + i * 32, 92], fill=col)

    f_title = load_font(FONT_BOLD, 40)
    f_sub = load_font(FONT_REG, 24)
    f_h2 = load_font(FONT_BOLD, 30)
    f_kpi = load_font(FONT_BOLD, 56)
    f_small = load_font(FONT_REG, 22)

    draw.text((220, 62), "PulseFlow", font=f_title, fill=(248, 250, 252, 255))
    draw.text((450, 74), "Startup OS  •  Live Workspace", font=f_sub, fill=(148, 163, 184, 255))

    # Sidebar
    draw_rounded_rect(draw, [75, 140, 390, h - 70], 24, fill=(30, 41, 59, 150), outline=(255, 255, 255, 22), width=1)
    nav_items = ["Overview", "Revenue & MRR", "Team Velocity", "Burn & Runway", "AI Insights", "Settings"]
    for idx, item in enumerate(nav_items):
        y = 180 + idx * 78
        if idx == 0:
            draw_rounded_rect(draw, [95, y - 12, 370, y + 44], 14, fill=(56, 189, 248, 55), outline=(56, 189, 248, 140), width=2)
            draw.text((120, y), item, font=f_h2, fill=(224, 242, 254, 255))
        else:
            draw.text((120, y), item, font=f_sub, fill=(148, 163, 184, 230))

    # 3 KPI Cards
    kpis = [
        ("Monthly Revenue", "PHP 2.4M", "+38.4% MoM", (56, 189, 248)),
        ("Active Users", "14,820", "+1,240 this wk", (168, 85, 247)),
        ("Net Runway", "24 Months", "Healthy Cashflow", (52, 211, 153)),
    ]
    for idx, (label, val, delta, accent) in enumerate(kpis):
        x0 = 430 + idx * 475
        x1 = x0 + 445
        draw_rounded_rect(draw, [x0, 140, x1, 360], 24, fill=(30, 41, 59, 180), outline=(255, 255, 255, 30), width=2)
        draw.text((x0 + 30, 168), label, font=f_sub, fill=(148, 163, 184, 255))
        draw.text((x0 + 30, 215), val, font=f_kpi, fill=(255, 255, 255, 255))
        draw.text((x0 + 30, 300), delta, font=f_small, fill=accent + (255,))

    # Main Chart Area
    draw_rounded_rect(draw, [430, 395, 1845, 975], 28, fill=(24, 33, 52, 195), outline=(255, 255, 255, 28), width=2)
    draw.text((465, 425), "Real-Time Growth Trajectory", font=f_h2, fill=(248, 250, 252, 255))
    draw.text((465, 468), "Automated sync across Stripe, Xendit, & Notion", font=f_small, fill=(148, 163, 184, 255))

    # Grid lines
    for gy in range(560, 920, 85):
        draw.line([(470, gy), (1800, gy)], fill=(255, 255, 255, 20), width=1)

    # Smooth curve points
    pts = [
        (480, 880), (620, 845), (760, 855), (900, 780),
        (1040, 740), (1180, 680), (1320, 650), (1460, 585),
        (1600, 540), (1760, 495)
    ]
    # Area fill under curve
    poly = pts + [(1760, 920), (480, 920)]
    area = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    adraw = ImageDraw.Draw(area)
    adraw.polygon(poly, fill=(56, 189, 248, 45))
    img = Image.alpha_composite(img, area)
    draw = ImageDraw.Draw(img)

    # Line + dots
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i + 1]], fill=(56, 189, 248, 255), width=7)
    for px, py in pts:
        draw.ellipse([px - 9, py - 9, px + 9, py + 9], fill=(255, 255, 255, 255), outline=(56, 189, 248, 255), width=4)

    # Prominent CTA Button: "One-Click Sync" (around x=1420..1820, y=1010..1110)
    draw_rounded_rect(draw, [1400, 1005, 1845, 1110], 24, fill=(56, 189, 248, 255), outline=(186, 230, 253, 255), width=3)
    draw.text((1465, 1038), "One-Click Sync  >", font=f_h2, fill=(10, 15, 30, 255))

    # Bottom status text
    draw.text((440, 1042), "All systems synced  •  Last updated 0.2s ago", font=f_sub, fill=(52, 211, 153, 255))

    img.convert("RGB").save(os.path.join(OUT_DIR, "ui_main_dashboard.png"), quality=95)

def create_floating_card(filename, title, metric, subtitle, accent):
    w, h = 800, 480
    img = make_gradient_bg(w, h, (18, 25, 45), (12, 16, 32))
    draw = ImageDraw.Draw(img)
    draw_rounded_rect(draw, [8, 8, w - 8, h - 8], 32, fill=(22, 31, 56, 235), outline=accent + (220,), width=4)

    f_t = load_font(FONT_REG, 32)
    f_m = load_font(FONT_BOLD, 88)
    f_s = load_font(FONT_BOLD, 28)

    draw.text((48, 48), title, font=f_t, fill=(148, 163, 184, 255))
    draw.text((48, 130), metric, font=f_m, fill=(255, 255, 255, 255))
    draw.text((48, 255), subtitle, font=f_s, fill=accent + (255,))

    # Mini sparkline bars
    bars = [0.35, 0.48, 0.42, 0.65, 0.72, 0.85, 0.96]
    for i, b in enumerate(bars):
        bx = 52 + i * 98
        bh = int(b * 100)
        draw_rounded_rect(draw, [bx, 420 - bh, bx + 64, 420], 10, fill=accent + (210,))

    img.convert("RGB").save(os.path.join(OUT_DIR, filename), quality=95)

if __name__ == "__main__":
    create_main_dashboard()
    create_floating_card("ui_card_revenue.png", "Live Revenue Stream", "+42.8%", "Auto-reconciled in real time", (56, 189, 248))
    create_floating_card("ui_card_team.png", "Team Velocity", "98.4%", "12 sprints ahead of target", (168, 85, 247))
    print("Assets generated in", OUT_DIR)
