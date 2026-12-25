import json
import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ASSETS_DIR = "/home/antigravity/pulseflow-promo/assets"
os.makedirs(ASSETS_DIR, exist_ok=True)

# Inter 4.0 OpenType fonts (installed via fonts-inter)
F_REG = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
F_MED = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
F_SEMI = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
F_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_XBOLD = "/usr/share/fonts/opentype/inter/InterDisplay-ExtraBold.otf"
F_DBOLD = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
F_DSEMI = "/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf"
F_DREG = "/usr/share/fonts/opentype/inter/InterDisplay-Regular.otf"
FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.truetype(FALLBACK, size)


def has_peso_glyph():
    try:
        f = font(F_BOLD, 64)
        mask = f.getmask("\u20b1")
        return mask.size[0] > 4 and mask.size[1] > 4
    except Exception:
        return False


PESO = "\u20b1" if has_peso_glyph() else "PHP "


def make_vertical_gradient(w, h, top_rgb, bot_rgb):
    # Fast numpy-backed gradient
    import numpy as np
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    a = np.array(top_rgb, dtype=np.float32)[None, None, :]
    b = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr = np.clip(a * (1 - t) + b * t, 0, 255).astype(np.uint8)
    arr = np.repeat(arr, w, axis=1)
    alpha = np.full((h, w, 1), 255, dtype=np.uint8)
    return Image.fromarray(np.concatenate([arr, alpha], axis=2), "RGBA")


def add_radial_glow(img, cx, cy, rx, ry, color_rgba, blur=140):
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=color_rgba)
    overlay = overlay.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(img, overlay)


def draw_rr(draw, box, r, fill=None, outline=None, width=2):
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def draw_smooth_polyline(draw, pts, fill, width):
    # Catmull-Rom interpolation for ultra-silky curve
    dense = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(i - 1, 0)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(i + 2, n - 1)]
        for s in range(18):
            t = s / 18.0
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            dense.append((x, y))
    dense.append(pts[-1])
    draw.line(dense, fill=fill, width=width, joint="curve")
    return dense


def draw_logo_icon(draw, cx, cy, size):
    """Crisp geometric PulseFlow double-ring wave emblem."""
    r = size // 2
    draw_rr(draw, [cx - r, cy - r, cx + r, cy + r], int(size * 0.28), fill=(18, 28, 56, 255), outline=(56, 189, 248, 200), width=3)
    draw.arc([cx - int(r * 0.65), cy - int(r * 0.65), cx + int(r * 0.45), cy + int(r * 0.45)], start=140, end=370, fill=(56, 189, 248, 255), width=max(5, size // 11))
    draw.arc([cx - int(r * 0.45), cy - int(r * 0.45), cx + int(r * 0.65), cy + int(r * 0.65)], start=320, end=550, fill=(168, 85, 247, 255), width=max(5, size // 11))
    draw.ellipse([cx - size // 10, cy - size // 10, cx + size // 10, cy + size // 10], fill=(248, 250, 252, 255))


def draw_sidebar_icon(draw, kind, cx, cy, col):
    s = 12
    if kind == "grid":
        for dx in (-s, 3):
            for dy in (-s, 3):
                draw_rr(draw, [cx + dx, cy + dy, cx + dx + 9, cy + dy + 9], 2, fill=col)
    elif kind == "chart":
        draw.line([(cx - s, cy + s - 2), (cx - 4, cy + 2), (cx + 3, cy + 6), (cx + s, cy - s + 3)], fill=col, width=3)
        draw.ellipse([cx + s - 4, cy - s - 1, cx + s + 4, cy - s + 7], fill=col)
    elif kind == "users":
        draw.ellipse([cx - 6, cy - s, cx + 6, cy], outline=col, width=3)
        draw.arc([cx - s, cy + 1, cx + s, cy + 20], start=190, end=350, fill=col, width=3)
    elif kind == "wallet":
        draw_rr(draw, [cx - s, cy - 8, cx + s, cy + 10], 4, outline=col, width=3)
        draw.ellipse([cx + 3, cy - 2, cx + 8, cy + 3], fill=col)
    elif kind == "spark":
        pts = [(cx, cy - s), (cx + 4, cy - 4), (cx + s, cy), (cx + 4, cy + 4), (cx, cy + s), (cx - 4, cy + 4), (cx - s, cy), (cx - 4, cy - 4)]
        draw.polygon(pts, fill=col)
    else:
        draw.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], outline=col, width=3)
        draw.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=col)


def create_chaos_sheets():
    configs = [
        ("ui_chaos_1.png", "Q4_FINAL_v3_REAL_FIXED.xlsx", "18 formula errors • Modified 2:14 AM", ["#REF!", "PHP 0??", "#VALUE!", "LATE", "#DIV/0!", "-412,000"]),
        ("ui_chaos_2.png", "BurnRate_BACKUP_DEC_2.xlsx", "Version conflict with Maria_final.xlsx", ["SYNC ERR", "#NAME?", "OVERDUE", "???", "-98,420", "#N/A"]),
        ("ui_chaos_3.png", "Investor_Metrics_OLD.xlsx", "Missing Stripe & GCash payout rows", ["STALE 9d", "UNPAID", "#REF!", "MISMATCH", "0.00%", "CHECK!"]),
        ("ui_chaos_4.png", "PAYROLL_URGENT_v7.xlsx", "14 unread comments • Due today", ["ALERT", "MISSING", "#VALUE!", "HOLD", "-245,900", "RETRY"]),
    ]
    W, H = 1280, 820
    f_tab = font(F_SEMI, 26)
    f_warn = font(F_MED, 21)
    f_cell = font(F_REG, 22)
    f_err = font(F_BOLD, 24)
    f_hdr = font(F_BOLD, 20)

    for fname, title, subtitle, errs in configs:
        img = make_vertical_gradient(W, H, (28, 18, 28), (16, 13, 22))
        img = add_radial_glow(img, 960, 140, 420, 260, (239, 68, 68, 65), blur=95)
        img = img.convert("RGB")
        draw = ImageDraw.Draw(img, "RGBA")
        # Outer window frame
        draw_rr(draw, [12, 12, W - 12, H - 12], 26, fill=(24, 20, 30, 242), outline=(248, 113, 113, 175), width=4)
        # Header bar
        draw_rr(draw, [12, 12, W - 12, 92], 26, fill=(44, 26, 36, 250))
        draw.rectangle([12, 65, W - 12, 94], fill=(44, 26, 36, 250))
        for i, col in enumerate([(255, 95, 86), (255, 189, 46), (100, 116, 139)]):
            draw.ellipse([42 + i * 28, 42, 60 + i * 28, 60], fill=col)
        draw.text((146, 35), title, font=f_tab, fill=(254, 226, 226, 255))
        # Red badge
        draw_rr(draw, [W - 210, 30, W - 36, 74], 22, fill=(220, 38, 38, 220))
        draw.text((W - 182, 38), "SYNC FAILED", font=f_hdr, fill=(255, 255, 255, 255))
        draw.text((42, 112), subtitle, font=f_warn, fill=(252, 165, 165, 230))

        # Messy grid
        cols = ["A", "B", "C", "D", "E", "F"]
        x0, y0 = 40, 165
        cw, rh = 200, 68
        # Column headers
        for c, label in enumerate(cols):
            cx = x0 + c * cw
            draw.rectangle([cx, y0, cx + cw, y0 + 46], fill=(40, 34, 48, 240), outline=(255, 255, 255, 35), width=2)
            draw.text((cx + 88, y0 + 10), label, font=f_hdr, fill=(203, 213, 225, 220))
        dummy_vals = [
            "142,300", "??", "88,120", "1,402", "TBD", "19.4%",
            "0.00", "64,900", "1,940", "DUP", "312,000", "-4,100",
            "98,420", "LATE", "18,200", "N/A", "54,300", "12.0",
        ]
        err_positions = {(0, 1), (1, 3), (2, 0), (3, 4), (4, 2), (5, 5)}
        err_map = {pos: errs[i] for i, pos in enumerate(sorted(err_positions))}
        for r in range(8):
            ry = y0 + 46 + r * rh
            for c in range(6):
                cx = x0 + c * cw
                if (c, r) in err_map:
                    draw.rectangle([cx, ry, cx + cw, ry + rh], fill=(127, 29, 29, 200), outline=(248, 113, 113, 220), width=3)
                    draw.text((cx + 22, ry + 19), err_map[(c, r)], font=f_err, fill=(254, 202, 202, 255))
                elif (c + r * 3) % 7 == 0:
                    draw.rectangle([cx, ry, cx + cw, ry + rh], fill=(120, 53, 15, 130), outline=(255, 255, 255, 30), width=1)
                    draw.text((cx + 22, ry + 20), dummy_vals[(c + r) % len(dummy_vals)], font=f_cell, fill=(253, 230, 138, 225))
                else:
                    draw.rectangle([cx, ry, cx + cw, ry + rh], fill=(30, 25, 38, 210), outline=(255, 255, 255, 22), width=1)
                    draw.text((cx + 22, ry + 20), dummy_vals[(c * 3 + r) % len(dummy_vals)], font=f_cell, fill=(148, 163, 184, 190))

        # Diagonal red warning stripe accent on bottom right
        draw_rr(draw, [W - 430, H - 96, W - 40, H - 36], 18, fill=(153, 27, 27, 235), outline=(248, 113, 113, 220), width=2)
        draw.text((W - 398, H - 80), "Manual copy-paste required", font=f_warn, fill=(254, 226, 226, 255))
        img.convert("RGB").save(os.path.join(ASSETS_DIR, fname), quality=95)


def create_dashboard(synced=False):
    # Supersample at 2x? 2400x1500 is already razor-sharp for 1080p!
    W, H = 2400, 1500
    img = make_vertical_gradient(W, H, (8, 12, 24), (11, 16, 34))
    img = add_radial_glow(img, 360, 120, 680, 480, (56, 189, 248, 52 if synced else 32), blur=160)
    img = add_radial_glow(img, 2050, 1180, 760, 560, (139, 92, 246, 56 if synced else 34), blur=170)
    if synced:
        img = add_radial_glow(img, 1450, 680, 600, 400, (16, 185, 129, 32), blur=170)
    img = img.convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")

    # Fonts
    f_brand = font(F_DBOLD, 42)
    f_tag = font(F_REG, 23)
    f_search = font(F_REG, 22)
    f_nav = font(F_MED, 25)
    f_nav_act = font(F_SEMI, 25)
    f_label = font(F_MED, 24)
    f_kpi = font(F_XBOLD, 66)
    f_delta = font(F_SEMI, 23)
    f_h2 = font(F_DSEMI, 34)
    f_small = font(F_REG, 22)
    f_btn = font(F_SEMI, 28)
    f_pill = font(F_SEMI, 21)
    f_feed_t = font(F_SEMI, 23)
    f_feed_s = font(F_REG, 19)
    f_feed_v = font(F_BOLD, 24)

    # Outer glass app shell
    draw_rr(draw, [34, 30, W - 34, H - 30], 42, fill=(13, 19, 35, 228), outline=(255, 255, 255, 42), width=3)

    # Top title bar
    for i, col in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        draw.ellipse([78 + i * 32, 74, 98 + i * 32, 94], fill=col)
    draw_logo_icon(draw, 226, 84, 48)
    draw.text((266, 59), "PulseFlow", font=f_brand, fill=(248, 250, 252, 255))
    draw.text((488, 72), "Startup OS", font=f_tag, fill=(148, 163, 184, 220))

    # Top center search bar
    draw_rr(draw, [760, 54, 1520, 114], 30, fill=(23, 33, 56, 220), outline=(255, 255, 255, 28), width=2)
    draw.ellipse([790, 73, 810, 93], outline=(148, 163, 184, 220), width=3)
    draw.line([(808, 91), (818, 101)], fill=(148, 163, 184, 220), width=3)
    draw.text((838, 71), "Search metrics, invoices, or teammates...", font=f_search, fill=(148, 163, 184, 200))
    draw_rr(draw, [1442, 66, 1498, 102], 10, fill=(51, 65, 85, 190))
    draw.text((1454, 71), "⌘K", font=f_pill, fill=(203, 213, 225, 230))

    # Sync Status Pill (top right)
    if synced:
        draw_rr(draw, [1810, 54, 2245, 114], 30, fill=(16, 185, 129, 36), outline=(52, 211, 153, 180), width=2)
        draw.ellipse([1838, 76, 1854, 92], fill=(52, 211, 153, 255))
        draw.text((1870, 70), "All 6 systems synced • 0.12s", font=f_pill, fill=(167, 243, 208, 255))
    else:
        draw_rr(draw, [1845, 54, 2245, 114], 30, fill=(245, 158, 11, 34), outline=(251, 191, 36, 175), width=2)
        draw.ellipse([1873, 76, 1889, 92], fill=(251, 191, 36, 255))
        draw.text((1905, 70), "3 tools pending sync", font=f_pill, fill=(254, 243, 199, 255))

    # Avatar badge
    draw.ellipse([2268, 52, 2332, 116], fill=(56, 189, 248, 255))
    draw.text((2284, 68), "RJ", font=f_btn, fill=(8, 12, 24, 255))

    # Subtle divider
    draw.line([(36, 140), (W - 36, 140)], fill=(255, 255, 255, 20), width=2)

    # Sidebar
    draw_rr(draw, [72, 172, 468, H - 72], 30, fill=(20, 29, 49, 175), outline=(255, 255, 255, 24), width=2)
    nav_items = [
        ("grid", "Overview"),
        ("chart", "Revenue & MRR"),
        ("users", "Team Velocity"),
        ("wallet", "Cashflow & Payouts"),
        ("spark", "AI Runway"),
        ("gear", "Integrations"),
    ]
    for idx, (icon, label) in enumerate(nav_items):
        y = 224 + idx * 96
        if idx == 0:
            draw_rr(draw, [98, y - 16, 442, y + 54], 18, fill=(56, 189, 248, 48), outline=(56, 189, 248, 150), width=2)
            draw_sidebar_icon(draw, icon, 134, y + 19, (125, 211, 252, 255))
            draw.text((170, y + 2), label, font=f_nav_act, fill=(240, 249, 255, 255))
        else:
            draw_sidebar_icon(draw, icon, 134, y + 19, (148, 163, 184, 210))
            draw.text((170, y + 2), label, font=f_nav, fill=(148, 163, 184, 230))

    # Sidebar bottom connected tools card
    draw_rr(draw, [98, H - 300, 442, H - 100], 22, fill=(15, 23, 42, 220), outline=(255, 255, 255, 22), width=2)
    draw.text((126, H - 270), "Connected Channels", font=f_feed_s, fill=(148, 163, 184, 230))
    for i, (cname, ccol) in enumerate([
        ("GCash", (56, 189, 248)),
        ("Maya", (52, 211, 153)),
        ("Stripe", (168, 85, 247)),
        ("Xendit", (251, 191, 36)),
    ]):
        cx = 126 + (i % 2) * 150
        cy = H - 220 + (i // 2) * 52
        draw_rr(draw, [cx, cy, cx + 136, cy + 40], 12, fill=(30, 41, 59, 220), outline=ccol + (140,), width=2)
        dot_c = (52, 211, 153) if synced else (148, 163, 184)
        draw.ellipse([cx + 14, cy + 14, cx + 26, cy + 26], fill=dot_c + (255,))
        draw.text((cx + 36, cy + 8), cname, font=f_feed_s, fill=(241, 245, 249, 245))

    # KPI Row (3 crisp cards)
    kpis = [
        ("Monthly Revenue", f"{PESO}2.48M" if synced else f"{PESO}1.74M", "+42.8% MoM • Live" if synced else "Pending reconciliation", (56, 189, 248)),
        ("Active Customers", "14,820" if synced else "11,340", "+1,240 this week" if synced else "Last synced 3d ago", (168, 85, 247)),
        ("Net Runway", "28 Months" if synced else "19 Months", "Healthy • AI Forecast" if synced else "Estimate only", (52, 211, 153)),
    ]
    kpi_centers = []
    for idx, (lbl, val, delta, accent) in enumerate(kpis):
        x0 = 510 + idx * 612
        x1 = x0 + 580
        y0, y1 = 172, 424
        kpi_centers.append(((x0 + x1) / 2.0 / W, (y0 + y1) / 2.0 / H))
        outline_a = 130 if synced else 32
        draw_rr(draw, [x0, y0, x1, y1], 30, fill=(22, 31, 54, 210), outline=(accent + (outline_a,)) if synced else (255, 255, 255, 32), width=2)
        # Accent top pill dot
        draw.ellipse([x0 + 38, y0 + 40, x0 + 52, y0 + 54], fill=accent + (255,))
        draw.text((x0 + 68, y0 + 32), lbl, font=f_label, fill=(148, 163, 184, 255))
        draw.text((x0 + 38, y0 + 88), val, font=f_kpi, fill=(255, 255, 255, 255))
        draw_rr(draw, [x0 + 38, y0 + 178, x0 + 360, y0 + 224], 16, fill=(accent + (36,)) if synced else (51, 65, 85, 130))
        draw.text((x0 + 56, y0 + 187), delta, font=f_delta, fill=(accent + (255,)) if synced else (203, 213, 225, 220))

    # Main Growth Chart Card (left 2/3)
    cx0, cy0, cx1, cy1 = 510, 464, 1730, 1218
    draw_rr(draw, [cx0, cy0, cx1, cy1], 32, fill=(18, 27, 48, 218), outline=(255, 255, 255, 28), width=2)
    draw.text((cx0 + 44, cy0 + 38), "Real-Time Revenue Trajectory", font=f_h2, fill=(248, 250, 252, 255))
    sub_msg = "Auto-reconciled across GCash, Maya, Stripe & Xendit" if synced else "Click One-Click Sync to pull live transactions"
    draw.text((cx0 + 44, cy0 + 86), sub_msg, font=f_small, fill=(148, 163, 184, 240))

    # Legend pills
    draw_rr(draw, [cx1 - 290, cy0 + 44, cx1 - 44, cy0 + 92], 24, fill=(30, 41, 59, 210))
    draw.ellipse([cx1 - 268, cy0 + 61, cx1 - 254, cy0 + 75], fill=(56, 189, 248, 255))
    draw.text((cx1 - 242, cy0 + 54), "MRR" if synced else "Cached", font=f_pill, fill=(226, 232, 240, 255))
    draw.ellipse([cx1 - 160, cy0 + 61, cx1 - 146, cy0 + 75], fill=(168, 85, 247, 255))
    draw.text((cx1 - 134, cy0 + 54), "Proj.", font=f_pill, fill=(226, 232, 240, 255))

    # Grid lines & month labels
    for i, gy in enumerate(range(660, 1140, 110)):
        draw.line([(cx0 + 52, gy), (cx1 - 52, gy)], fill=(255, 255, 255, 22), width=2)
    months = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for i, m in enumerate(months):
        mx = cx0 + 78 + i * 204
        draw.text((mx, cy1 - 62), m, font=f_small, fill=(148, 163, 184, 200))

    # Smooth spline points
    if synced:
        pts_main = [(565, 1085), (770, 1015), (975, 955), (1180, 825), (1385, 725), (1590, 615), (1675, 575)]
        pts_proj = [(565, 1110), (770, 1060), (975, 1010), (1180, 910), (1385, 835), (1590, 760), (1675, 720)]
        line_col = (56, 189, 248, 255)
        fill_col = (56, 189, 248, 52)
    else:
        pts_main = [(565, 1085), (770, 1055), (975, 1045), (1180, 995), (1385, 985), (1590, 960), (1675, 955)]
        pts_proj = [(565, 1110), (770, 1095), (975, 1088), (1180, 1065), (1385, 1058), (1590, 1045), (1675, 1040)]
        line_col = (100, 116, 139, 210)
        fill_col = (100, 116, 139, 26)

    # Secondary curve
    draw_smooth_polyline(draw, pts_proj, (168, 85, 247, 150 if synced else 85), width=5)

    # Area under primary curve
    tmp_curve_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(tmp_curve_img)
    dense = draw_smooth_polyline(tdraw, pts_main, line_col, width=9)
    area_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    adraw = ImageDraw.Draw(area_img)
    adraw.polygon(dense + [(dense[-1][0], 1120), (dense[0][0], 1120)], fill=fill_col)
    img = img.convert("RGBA")
    img = Image.alpha_composite(img, area_img)
    img = Image.alpha_composite(img, tmp_curve_img)
    img = img.convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")

    for px, py in pts_main:
        r = 12 if (synced and px == 1675) else 8
        draw.ellipse([px - r, py - r, px + r, py + r], fill=(255, 255, 255, 255), outline=line_col, width=4)

    if synced:
        draw_rr(draw, [1135, 578, 1345, 630], 18, fill=(16, 185, 129, 235))
        draw.text((1165, 590), "+42.8% peak", font=f_pill, fill=(6, 40, 28, 255))

    # Right panel: Live Payout Feed
    fx0, fy0, fx1, fy1 = 1766, 464, 2330, 1218
    draw_rr(draw, [fx0, fy0, fx1, fy1], 32, fill=(18, 27, 48, 218), outline=(255, 255, 255, 28), width=2)
    draw.text((fx0 + 38, fy0 + 38), "Live Payout Feed", font=f_h2, fill=(248, 250, 252, 255))
    draw.text((fx0 + 38, fy0 + 86), "Instant PH & Global clearing" if synced else "Awaiting sync trigger...", font=f_small, fill=(148, 163, 184, 240))

    feed_rows = [
        ("GCash Business", "Just now • Manila", f"+{PESO}42,500", (56, 189, 248)),
        ("Maya Checkout", "2 min ago • BGC", f"+{PESO}18,900", (52, 211, 153)),
        ("Stripe USD", "5 min ago • Global", "+$1,420", (168, 85, 247)),
        ("Xendit QR PH", "8 min ago • Cebu", f"+{PESO}31,200", (251, 191, 36)),
        ("BPI Instapay", "14 min ago • Makati", f"+{PESO}64,000", (96, 165, 250)),
    ]
    for i, (src, meta, amt, col) in enumerate(feed_rows):
        ry = fy0 + 150 + i * 112
        alpha_card = 225 if synced else 110
        draw_rr(draw, [fx0 + 30, ry, fx1 - 30, ry + 94], 20, fill=(28, 39, 64, alpha_card), outline=(255, 255, 255, 22), width=2)
        draw.ellipse([fx0 + 52, ry + 26, fx0 + 94, ry + 68], fill=col + (220 if synced else 90,))
        draw.text((fx0 + 66, ry + 32), src[0], font=f_feed_v, fill=(10, 15, 30, 255))
        draw.text((fx0 + 112, ry + 19), src, font=f_feed_t, fill=(248, 250, 252, 255 if synced else 145))
        draw.text((fx0 + 112, ry + 52), meta if synced else "Queued...", font=f_feed_s, fill=(148, 163, 184, 230 if synced else 130))
        draw.text((fx1 - 196, ry + 31), amt if synced else "—", font=f_feed_v, fill=(52, 211, 153, 255) if synced else (100, 116, 139, 170))

    # Bottom bar with hero One-Click Sync CTA button
    bx0, by0, bx1, by1 = 1766, 1262, 2330, 1398
    if synced:
        draw_rr(draw, [bx0, by0, bx1, by1], 32, fill=(16, 185, 129, 255), outline=(167, 243, 208, 255), width=3)
        draw.text((bx0 + 112, by0 + 48), "✓  Workspace Synced", font=font(F_BOLD, 34), fill=(6, 40, 28, 255))
        draw.text((520, 1308), "Real-time sync active across all 6 startup channels  •  0 errors", font=f_nav, fill=(52, 211, 153, 255))
    else:
        draw_rr(draw, [bx0, by0, bx1, by1], 32, fill=(56, 189, 248, 255), outline=(186, 230, 253, 255), width=3)
        draw.text((bx0 + 118, by0 + 48), "One-Click Sync  →", font=font(F_BOLD, 34), fill=(8, 16, 36, 255))
        draw.text((520, 1308), "3 pending spreadsheets ready to unify in 1 click", font=f_nav, fill=(251, 191, 36, 245))

    fname = "ui_dashboard_synced.png" if synced else "ui_dashboard_before.png"
    img.convert("RGB").save(os.path.join(ASSETS_DIR, fname), quality=95)

    if not synced:
        layout = {
            "screen_w": W,
            "screen_h": H,
            "kpi1": kpi_centers[0],
            "kpi2": kpi_centers[1],
            "kpi3": kpi_centers[2],
            "chart_peak": [1675.0 / W, 575.0 / H],
            "sync_btn": [(bx0 + bx1) / 2.0 / W, (by0 + by1) / 2.0 / H],
            "peso_supported": PESO != "PHP ",
        }
        with open(os.path.join(ASSETS_DIR, "ui_layout.json"), "w", encoding="utf-8") as f:
            json.dump(layout, f, indent=2)


def create_widget_cards():
    W, H = 1200, 720
    # 1. Revenue Stream (right/bottom open slightly for 3D extruded rising bars!)
    img = make_vertical_gradient(W, H, (14, 24, 48), (9, 14, 30))
    img = add_radial_glow(img, 960, 140, 420, 320, (56, 189, 248, 70), blur=120)
    img = img.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    draw_rr(d, [10, 10, W - 10, H - 10], 46, fill=(16, 25, 48, 232), outline=(56, 189, 248, 225), width=6)
    d.ellipse([66, 72, 86, 92], fill=(56, 189, 248, 255))
    d.text((108, 56), "LIVE REVENUE STREAM", font=font(F_SEMI, 32), fill=(148, 163, 184, 255))
    d.text((66, 128), f"{PESO}2.48M", font=font(F_XBOLD, 124), fill=(255, 255, 255, 255))
    draw_rr(d, [66, 290, 430, 356], 33, fill=(56, 189, 248, 42), outline=(56, 189, 248, 165), width=2)
    d.text((98, 306), "+42.8% MoM  ▲", font=font(F_BOLD, 31), fill=(125, 211, 252, 255))
    d.text((66, 392), "GCash • Maya • Stripe • Xendit", font=font(F_REG, 28), fill=(148, 163, 184, 220))
    # Subtle base grid lines for 3D extruded bars in Blender
    for y in (500, 560, 620):
        d.line([(68, y), (W - 68, y)], fill=(255, 255, 255, 28), width=2)
    months_rev = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for i, m in enumerate(months_rev):
        mx = 135 + i * 172
        d.text((mx, 636), m, font=font(F_MED, 26), fill=(148, 163, 184, 210))
    img.convert("RGB").save(os.path.join(ASSETS_DIR, "ui_card_revenue.png"), quality=95)

    # 2. Team Velocity (circular track on right side for real 3D torus arc!)
    img = make_vertical_gradient(W, H, (22, 16, 46), (11, 13, 28))
    img = add_radial_glow(img, 900, 360, 380, 360, (168, 85, 247, 72), blur=125)
    img = img.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    draw_rr(d, [10, 10, W - 10, H - 10], 46, fill=(20, 20, 44, 232), outline=(168, 85, 247, 225), width=6)
    d.ellipse([66, 72, 86, 92], fill=(168, 85, 247, 255))
    d.text((108, 56), "TEAM VELOCITY", font=font(F_SEMI, 32), fill=(196, 181, 253, 240))
    d.text((66, 168), "98.4%", font=font(F_XBOLD, 140), fill=(255, 255, 255, 255))
    draw_rr(d, [66, 358, 476, 424], 33, fill=(168, 85, 247, 45), outline=(168, 85, 247, 165), width=2)
    d.text((98, 374), "14 sprints ahead", font=font(F_BOLD, 32), fill=(216, 180, 254, 255))
    d.text((66, 478), "0 blockers • 100% CI green", font=font(F_REG, 29), fill=(148, 163, 184, 220))
    d.text((66, 532), "Auto-updated from Linear & GitHub", font=font(F_REG, 25), fill=(148, 163, 184, 180))
    # Subtle ring backing on right
    d.ellipse([726, 176, 1094, 544], outline=(255, 255, 255, 28), width=26)
    img.convert("RGB").save(os.path.join(ASSETS_DIR, "ui_card_team.png"), quality=95)

    # 3. AI Runway Forecast
    img = make_vertical_gradient(W, H, (10, 28, 30), (9, 15, 24))
    img = add_radial_glow(img, 960, 220, 420, 320, (16, 185, 129, 68), blur=125)
    img = img.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")
    draw_rr(d, [10, 10, W - 10, H - 10], 46, fill=(13, 28, 34, 232), outline=(52, 211, 153, 225), width=6)
    d.ellipse([66, 72, 86, 92], fill=(52, 211, 153, 255))
    d.text((108, 56), "AI RUNWAY FORECAST", font=font(F_SEMI, 32), fill=(167, 243, 208, 240))
    d.text((66, 128), "28 mo", font=font(F_XBOLD, 132), fill=(255, 255, 255, 255))
    draw_rr(d, [66, 298, 490, 364], 33, fill=(16, 185, 129, 44), outline=(52, 211, 153, 170), width=2)
    d.text((98, 314), "+4.2 months gained", font=font(F_BOLD, 31), fill=(110, 231, 183, 255))
    # Horizontal scenario comparison bars
    scenarios = [("Base Plan", 0.56, (100, 116, 139)), ("Growth Pace", 0.78, (56, 189, 248)), ("AI Optimized", 0.96, (52, 211, 153))]
    for i, (lbl, frac, col) in enumerate(scenarios):
        sy = 428 + i * 82
        d.text((66, sy), lbl, font=font(F_MED, 29), fill=(226, 232, 240, 235))
        draw_rr(d, [320, sy + 6, 1080, sy + 42], 18, fill=(255, 255, 255, 24))
        draw_rr(d, [320, sy + 6, int(320 + 760 * frac), sy + 42], 18, fill=col + (240,))
    img.convert("RGB").save(os.path.join(ASSETS_DIR, "ui_card_runway.png"), quality=95)


def create_mobile_app():
    W, H = 1080, 2340
    img = make_vertical_gradient(W, H, (8, 12, 26), (12, 18, 38))
    img = add_radial_glow(img, 540, 420, 460, 360, (56, 189, 248, 70), blur=150)
    img = add_radial_glow(img, 860, 1550, 420, 360, (168, 85, 247, 65), blur=150)
    img = img.convert("RGB")
    d = ImageDraw.Draw(img, "RGBA")

    # Status bar
    d.text((78, 56), "9:41", font=font(F_BOLD, 38), fill=(248, 250, 252, 255))
    # Dynamic Island pill
    draw_rr(d, [384, 42, 696, 118], 38, fill=(2, 4, 8, 255))
    # Battery icon
    draw_rr(d, [936, 62, 1004, 94], 8, outline=(248, 250, 252, 220), width=4)
    draw_rr(d, [944, 70, 992, 86], 4, fill=(52, 211, 153, 255))

    # Greeting header
    draw_logo_icon(d, 114, 232, 74)
    d.text((178, 196), "PulseFlow Mobile", font=font(F_DSEMI, 40), fill=(248, 250, 252, 255))
    d.text((178, 246), "Magandang araw, Founder!", font=font(F_REG, 28), fill=(148, 163, 184, 235))

    # Hero Balance Card
    draw_rr(d, [58, 340, W - 58, 920], 54, fill=(20, 30, 56, 225), outline=(56, 189, 248, 160), width=4)
    d.text((112, 396), "TOTAL LIVE MRR", font=font(F_SEMI, 28), fill=(148, 163, 184, 245))
    d.text((112, 452), f"{PESO}2.48M", font=font(F_XBOLD, 118), fill=(255, 255, 255, 255))
    draw_rr(d, [112, 608, 530, 672], 32, fill=(16, 185, 129, 44), outline=(52, 211, 153, 180), width=2)
    d.text((146, 622), "●  +42.8% this month", font=font(F_BOLD, 29), fill=(110, 231, 183, 255))
    # Mini smooth mobile curve
    pts = [(118, 845), (275, 815), (430, 825), (585, 765), (740, 735), (890, 680), (964, 650)]
    draw_smooth_polyline(d, pts, (56, 189, 248, 255), width=10)
    d.ellipse([950, 636, 978, 664], fill=(255, 255, 255, 255), outline=(56, 189, 248, 255), width=6)

    # Mini KPI pills row
    for i, (lbl, val, col) in enumerate([("Active Users", "14.8K", (168, 85, 247)), ("Runway", "28 mo", (52, 211, 153))]):
        px0 = 58 + i * 498
        draw_rr(d, [px0, 962, px0 + 466, 1190], 42, fill=(20, 30, 56, 215), outline=col + (120,), width=3)
        d.text((px0 + 42, 1004), lbl, font=font(F_MED, 30), fill=(148, 163, 184, 240))
        d.text((px0 + 42, 1066), val, font=font(F_XBOLD, 68), fill=(255, 255, 255, 255))

    # Instant Alerts Section
    d.text((70, 1252), "Instant Alerts", font=font(F_DSEMI, 42), fill=(248, 250, 252, 255))
    rows = [
        ("GCash Payout Settled", "Just now", f"+{PESO}42,500", (56, 189, 248)),
        ("Maya Checkout Batch", "2m ago", f"+{PESO}18,900", (52, 211, 153)),
        ("Stripe USD Clearing", "5m ago", "+$1,420", (168, 85, 247)),
        ("Xendit QR PH Sync", "8m ago", f"+{PESO}31,200", (251, 191, 36)),
    ]
    for i, (title, tm, amt, col) in enumerate(rows):
        ry = 1336 + i * 192
        draw_rr(d, [58, ry, W - 58, ry + 162], 38, fill=(22, 32, 58, 220), outline=(255, 255, 255, 28), width=2)
        d.ellipse([98, ry + 42, 176, ry + 120], fill=col + (225,))
        d.text((124, ry + 56), title[0], font=font(F_BOLD, 42), fill=(8, 14, 30, 255))
        d.text((208, ry + 40), title, font=font(F_SEMI, 34), fill=(248, 250, 252, 255))
        d.text((208, ry + 92), tm, font=font(F_REG, 27), fill=(148, 163, 184, 230))
        d.text((W - 310, ry + 56), amt, font=font(F_BOLD, 36), fill=(52, 211, 153, 255))

    # Bottom glass tab bar
    draw_rr(d, [90, 2145, W - 90, 2266], 60, fill=(24, 34, 60, 235), outline=(255, 255, 255, 45), width=2)
    tabs = [("Home", (56, 189, 248, 255), F_BOLD), ("Metrics", (148, 163, 184, 220), F_MED), ("Team", (148, 163, 184, 220), F_MED), ("AI", (148, 163, 184, 220), F_MED)]
    for i, (tlabel, tcol, tf) in enumerate(tabs):
        tfnt = font(tf, 30)
        bb = d.textbbox((0, 0), tlabel, font=tfnt)
        tw = bb[2] - bb[0]
        cx = 90 + (W - 180) * (i + 0.5) / 4.0
        d.text((cx - tw / 2, 2186), tlabel, font=tfnt, fill=tcol)
    # Home indicator pill
    draw_rr(d, [390, 2300, 690, 2314], 7, fill=(255, 255, 255, 190))

    img.convert("RGB").save(os.path.join(ASSETS_DIR, "ui_mobile_app.png"), quality=95)


def create_endcard():
    W, H = 2560, 1440
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    # Space at top-center is left open for the sculpted 3D PulseFlow logo sculpture!
    f_title = font(F_XBOLD, 196)
    f_sub = font(F_DREG, 62)
    f_url = font(F_SEMI, 40)

    # Centered text helper
    def center_text(y, txt, fnt, fill):
        bb = d.textbbox((0, 0), txt, font=fnt)
        tw = bb[2] - bb[0]
        d.text(((W - tw) // 2, y), txt, font=fnt, fill=fill)

    center_text(690, "PulseFlow", f_title, (248, 250, 252, 255))
    center_text(915, "Work smarter. Scale faster.", f_sub, (186, 202, 224, 245))

    # Sleek glowing pill button
    pw, ph = 520, 108
    px0, py0 = (W - pw) // 2, 1046
    draw_rr(d, [px0, py0, px0 + pw, py0 + ph], 54, fill=(56, 189, 248, 248), outline=(186, 230, 253, 255), width=4)
    center_text(py0 + 28, "pulseflow.ph  →", f_url, (8, 16, 36, 255))

    img.save(os.path.join(ASSETS_DIR, "ui_endcard.png"))


def main():
    print("Peso glyph supported by Inter:", PESO != "PHP ")
    create_chaos_sheets()
    create_dashboard(synced=False)
    create_dashboard(synced=True)
    create_widget_cards()
    create_mobile_app()
    create_endcard()
    print("All ultra-crisp assets generated in", ASSETS_DIR)


if __name__ == "__main__":
    main()
