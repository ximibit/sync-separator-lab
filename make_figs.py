# -*- coding: utf-8 -*-
"""生成 README 用的静态图（Pillow 手绘，无 matplotlib 依赖）"""
import os, sys, json, math
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import P, run, metrics, TLINE, SYNC

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONTB = r"C:\Windows\Fonts\msyhbd.ttc"
SS = 2  # 超采样倍数

INK = (34, 48, 63)
MUTED = (110, 128, 146)
GRID = (226, 234, 242)
VIN = (227, 154, 43)
VB = (47, 174, 106)
VOUT = (42, 168, 224)
RED = (205, 80, 80)


def font(sz, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, int(sz * SS))


class SDraw:
    """把所有绘制坐标按 SS 放大，实现超采样抗锯齿"""

    def __init__(self, im):
        self.d = ImageDraw.Draw(im)
        self.s = SS

    def line(self, xy, fill=None, width=1, joint=None):
        self.d.line([(x * self.s, y * self.s) for x, y in xy],
                    fill=fill, width=max(1, int(width * self.s)), joint=joint)

    def rectangle(self, xy, fill=None, outline=None, width=1):
        self.d.rectangle([xy[0] * self.s, xy[1] * self.s, xy[2] * self.s, xy[3] * self.s],
                         fill=fill, outline=outline, width=max(1, int(width * self.s)))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        self.d.ellipse([xy[0] * self.s, xy[1] * self.s, xy[2] * self.s, xy[3] * self.s],
                       fill=fill, outline=outline, width=max(1, int(width * self.s)))

    def polygon(self, xy, fill=None, outline=None):
        self.d.polygon([(x * self.s, y * self.s) for x, y in xy], fill=fill, outline=outline)

    def text(self, xy, txt, font=None, fill=None):
        self.d.text((xy[0] * self.s, xy[1] * self.s), txt, font=font, fill=fill)


def new_canvas(w, h):
    im = Image.new("RGB", (w * SS, h * SS), (255, 255, 255))
    return im, SDraw(im)


def save(im, name, w, h):
    im = im.resize((w, h), Image.LANCZOS)
    p = os.path.join(HERE, name)
    im.save(p, "PNG")
    print("saved", p, im.size)


def dashed(d, p0, p1, fill, width=1, dash=6, gap=5):
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    if L == 0:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    t = 0
    while t < L:
        e = min(t + dash, L)
        d.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * e, y0 + uy * e)], fill=fill, width=width)
        t = e + gap


# ------------------------------------------------------------------ 图 1
def fig_waveforms():
    p = P(E=12, RL=1e3, R=47e3, C=22e-9, Rs=75, amp=2.0, bright=0.5)
    m = metrics(p, 27, 40e-9)
    wave = run(p, nlines=2, dt=20e-9, t0=32 * TLINE - 3e-6,
               vc0=m["vc_end"], vb0=m["vb_end"])

    W, H = 1800, 1180
    im, d = new_canvas(W, H)
    L, R, T, B = 180, 110, 152, 236
    PW, PH = W - L - R, H - T - B
    bandH = (PH - 20) / 3.0
    t0 = wave["t"][0]
    t1 = wave["t"][-1]

    def X(t):
        return L + PW * (t - t0) / (t1 - t0)

    d.text((L - 150, 30), "图 16-6　振幅分离电路：输入 / 基极 / 输出 的实测波形",
           font=font(33, True), fill=INK)
    d.text((L - 150, 84),
           f"稳态　行周期 64 µs　E = {p.E:.0f} V　R_L = {p.RL/1e3:.0f} kΩ　R = {p.R/1e3:.0f} kΩ　"
           f"C = {p.C*1e9:.0f} nF　输入 {p.amp:.1f} Vpp",
           font=font(20), fill=MUTED)

    panels = [
        ("输入 V_A", VIN, -0.2, p.amp * 1.1, wave["vin"]),
        ("基极 V_B", VB, min(-1.5, -p.amp * 0.8), 1.05, wave["vb"]),
        ("输出 V_C", VOUT, -0.1 * p.E, p.E * 1.12, wave["vout"]),
    ]

    for bi, (title, color, vmin, vmax, ys) in enumerate(panels):
        top = T + bi * bandH
        bot = top + bandH - 30
        ph0 = t0 % TLINE
        k = -1
        while True:
            s = k * TLINE - ph0
            if s > (t1 - t0):
                break
            x1, x2 = X(t0 + s), X(t0 + s + SYNC)
            xa_, xb_ = max(L, x1), min(L + PW, x2)
            if xb_ > xa_:
                d.rectangle([xa_, top, xb_, bot], fill=(242, 250, 245))
            k += 1

        for i in range(9):
            xx = L + PW * i / 8
            d.line([(xx, top), (xx, bot)], fill=GRID, width=1)
        d.line([(L, bot), (L + PW, bot)], fill=(200, 212, 224), width=1)

        def Y(v, vmin=vmin, vmax=vmax, top=top, bot=bot):
            return bot - (v - vmin) / (vmax - vmin) * (bot - top)

        if vmin < 0 < vmax and bi < 2:
            dashed(d, (L, Y(0)), (L + PW, Y(0)), (208, 219, 230), 1, 9, 7)

        pts = [(X(t), Y(v)) for t, v in zip(wave["t"], ys)]
        d.line(pts, fill=color, width=2.6, joint="curve")

        d.text((L - 168, top + 4), title, font=font(22, True), fill=color)
        d.text((L - 168, top + 38), f"{vmin:+.1f} … {vmax:+.1f} V", font=font(15), fill=MUTED)

    def Yb(v):
        top = T + bandH
        bot = top + bandH - 30
        vmin, vmax = panels[1][2], panels[1][3]
        return bot - (v - vmin) / (vmax - vmin) * (bot - top)

    # 自给偏压箭头
    xa = X(t0 + 34e-6)
    yb0, yb1 = Yb(0.0), Yb(-m["vc_avg"])
    d.line([(xa, yb0), (xa, yb1)], fill=RED, width=2)
    d.polygon([(xa, yb1 + 7), (xa - 7, yb1 + 18), (xa + 7, yb1 + 18)], fill=RED)
    d.text((xa + 14, (yb0 + yb1) / 2 - 12), f"自给偏压 −{m['vc_avg']:.2f} V",
           font=font(21, True), fill=RED)

    # 阈值线
    yt = Yb(0.62)
    dashed(d, (L, yt), (L + PW, yt), (222, 130, 130), 1.6, 11, 8)
    d.text((L + 16, yt - 32), "V_BE(on) ≈ 0.62 V", font=font(18), fill=(190, 90, 90))

    # 时间轴
    axis_y = T + PH - 6
    span = (t1 - t0) * 1e6
    for i in range(9):
        xx = L + PW * i / 8
        d.line([(xx, axis_y), (xx, axis_y + 8)], fill=(170, 186, 202), width=1)
        d.text((xx - 14, axis_y + 14), f"{span*i/8:.0f}", font=font(17), fill=MUTED)
    d.text((L + PW / 2 - 28, axis_y + 46), "t / µs", font=font(18), fill=MUTED)

    d.text((L - 150, H - 92),
           "① 同步头（浅绿竖带）把 C 充到 " + f"{m['vc_avg']:.2f}" + " V，基极被整体下压；"
           "② 只有同步头能把 V_B 抬过 0.62 V，图像内容期间管子一直截止；",
           font=font(19), fill=INK)
    d.text((L - 150, H - 56),
           "③ 集电极只在同步期被拉低，输出脉冲幅度 " + f"{m['pulse_amp']:.2f}" + " V ≈ E，"
           "脉冲宽度 ≈ 同步头宽度，" + f"每行偏压只跌落 {m['droop_mV']:.0f} mV。",
           font=font(19), fill=INK)

    d.rectangle([L, T, L + PW, T + PH - 6], outline=(198, 210, 222), width=1)
    for bi in range(1, 3):
        yy = T + bi * bandH - 30
        d.line([(L, yy), (L + PW, yy)], fill=(198, 210, 222), width=1)

    save(im, "fig_waveforms.png", W, H)
    return m


# ------------------------------------------------------------------ 图 2
def fig_transfer():
    p0 = P(E=12, RL=1e3, R=47e3, C=22e-9, Rs=75, amp=2.0)
    amps = [0.4 + (4.0 - 0.4) * i / 25 for i in range(26)]
    data = []
    for a in amps:
        p = P(E=12, RL=1e3, R=47e3, C=22e-9, Rs=75, amp=a)
        m = metrics(p, 27, 60e-9)
        data.append((a, m["pulse_amp"], m["vc_avg"]))

    W, H = 1500, 900
    im, d = new_canvas(W, H)
    L, R, T, B = 150, 150, 130, 150
    PW, PH = W - L - R, H - T - B
    ymax = 14.0
    vc_max = 4.2

    X = lambda a: L + PW * (a - 0.4) / (4.0 - 0.4)
    Y = lambda v: T + PH - PH * v / ymax
    Y2 = lambda v: T + PH - PH * v / vc_max

    d.text((L - 110, 30), "输入幅度 → 输出幅度的关系（这就是“振幅分离”）", font=font(31, True), fill=INK)
    d.text((L - 110, 80), f"E = {p0.E:.0f} V　R_L = 1 kΩ　R = 47 kΩ　C = 22 nF；每个点先跑 27 行到稳态",
           font=font(19), fill=MUTED)

    for i in range(8):
        xx = L + PW * i / 7
        d.line([(xx, T), (xx, T + PH)], fill=GRID, width=1)
    for v in range(0, 15, 2):
        d.line([(L, Y(v)), (L + PW, Y(v))], fill=GRID, width=1)

    sat = [q for q in data if q[1] > 0.97 * 11.85]
    d.rectangle([X(sat[0][0]), T, X(4.0), T + PH], fill=(240, 250, 244))
    d.text((X(sat[0][0]) + 24, T + PH - 44), "平顶区：输入怎么变，输出幅度不变",
           font=font(20, True), fill=(35, 140, 90))

    dashed(d, (L, Y(11.85)), (L + PW, Y(11.85)), VOUT, 1.6, 11, 8)
    d.text((L + PW - 470, Y(11.85) + 14), "≈ E − V_CE(sat) = 11.85 V", font=font(18), fill=VOUT)

    d.line([(X(a), Y(v)) for a, v, _ in data], fill=VOUT, width=3, joint="curve")
    for a, v, _ in data[::2]:
        d.ellipse([X(a) - 4, Y(v) - 4, X(a) + 4, Y(v) + 4], fill=VOUT)

    d.line([(X(a), Y2(v)) for a, _, v in data], fill=VB, width=2.2, joint="curve")

    m0 = metrics(P(E=12, RL=1e3, R=47e3, C=22e-9, Rs=75, amp=2.0), 27, 60e-9)
    a0 = 2.0
    d.ellipse([X(a0) - 9, Y(m0["pulse_amp"]) - 9, X(a0) + 9, Y(m0["pulse_amp"]) + 9],
              fill=(255, 255, 255), outline=VIN, width=3)
    d.text((X(a0) + 18, Y(m0["pulse_amp"]) - 46),
           f"当前：输入 {a0:.1f} V → 输出 {m0['pulse_amp']:.2f} V", font=font(19, True), fill=(176, 106, 0))
    dashed(d, (X(a0), Y(m0["pulse_amp"])), (X(a0), T + PH), VIN, 1, 8, 7)

    d.line([(L, T), (L, T + PH), (L + PW, T + PH)], fill=(180, 195, 210), width=1.6)
    d.line([(L + PW, T), (L + PW, T + PH)], fill=(180, 195, 210), width=1.6)

    for i in range(8):
        a = 0.5 + i * 0.5
        d.text((X(a) - 15, T + PH + 14), f"{a:.1f}", font=font(18), fill=MUTED)
    for v in range(0, 15, 2):
        d.text((L - 62, Y(v) - 13), f"{v} V", font=font(17), fill=MUTED)
    for v in range(0, 5):
        d.text((L + PW + 20, Y2(v) - 13), f"{v} V", font=font(17), fill=VB)

    d.text((L + PW / 2 - 90, T + PH + 50), "输入同步头幅度  Vpp / V", font=font(20), fill=MUTED)

    lx, ly = L + 46, T + 26
    d.line([(lx, ly), (lx + 46, ly)], fill=VOUT, width=3)
    d.text((lx + 60, ly - 14), "输出同步脉冲幅度", font=font(19), fill=VOUT)
    d.line([(lx, ly + 40), (lx + 46, ly + 40)], fill=VB, width=2.2)
    d.text((lx + 60, ly + 26), "自给偏压 V_C（≈ 输入平均值，随输入上移）",
           font=font(19), fill=VB)

    save(im, "fig_transfer.png", W, H)
    return data


if __name__ == "__main__":
    m = fig_waveforms()
    print(json.dumps({k: round(v, 3) for k, v in m.items()}, ensure_ascii=False, indent=1))
    fig_transfer()
