# -*- coding: utf-8 -*-
"""振幅分离（同步分离）电路数值模型  ——  与 index.html 中的 JS 引擎完全同构。

电路（教材图 16-6）：
    Vs(t) --Rs-- A --C-- B(基极) -- Q(NPN) 集电极 --RL-- +E
                          |                     |
                          R                     发射极接地
                          |
                         GND

状态量只有一个：耦合电容 C 上的电压 Vc = V_A - V_B。
给定 Vc 与源电压 Vs，基极电压 V_B 由非线性代数方程决定：

    (Vs - Vc - V_B)/Rs = V_B/R + Ib(V_B)          [节点 B 的 KCL]

于是
    dVc/dt = ( V_B/R + Ib(V_B) ) / C

这个写法不需要对 Vs 求导，输入跳变也不会产生数值尖峰。
"""
import math

VT = 0.025852          # kT/q @ 300K
IS = 1e-14             # 晶体管饱和电流
BF = 150.0             # 直流电流放大倍数
VCE_SAT = 0.15         # 饱和压降
TLINE = 64e-6          # 行周期 64us


class P:
    """元件参数（与网页滑块一一对应）"""

    def __init__(self, E=12.0, RL=1e3, R=47e3, C=22e-9, Rs=75.0,
                 amp=2.0, bright=0.5, contrast=1.0, pattern="stair"):
        self.E = E          # 电源电压 V
        self.RL = RL        # 集电极负载电阻
        self.R = R          # 基极泄放电阻
        self.C = C          # 耦合电容
        self.Rs = Rs        # 信号源内阻（视频源 75Ω）
        self.amp = amp      # 输入总幅度（Vpp）：同步头 -> 白电平
        self.bright = bright  # 图像平均亮度 0..1
        self.contrast = contrast  # 图像对比度 0..1
        self.pattern = pattern    # stair / ramp / flat / white / black


# ---------------- 输入：一行复合视频信号 ----------------
SYNC = 4.7e-6       # 同步脉冲宽度
BPORCH = 1.65e-6    # 后肩
FPORCH = 1.6e-6     # 前肩
ACTIVE = TLINE - SYNC - BPORCH - FPORCH

# 归一化电平：同步头 = 1.0，黑电平 = 0.7，白电平 = 0.0
SYNC_TOP = 1.0
BLACK = 0.7


def _content(phase, p):
    """有效行内的图像内容，返回 0(黑)..1(白)"""
    u = (phase - SYNC - BPORCH) / ACTIVE
    if u < 0:
        u = 0.0
    if u > 1:
        u = 1.0
    c = p.contrast
    b = p.bright
    if p.pattern == "flat":
        x = 0.5
    elif p.pattern == "ramp":
        x = u
    elif p.pattern == "white":
        x = 1.0
    elif p.pattern == "black":
        x = 0.0
    else:  # stair：五级阶梯，像测试卡的灰度条
        x = min(4, int(u * 5)) / 4.0
    # 亮度/对比度作用在实际图像内容上
    return min(1.0, max(0.0, b + c * (x - 0.5) + 0.0))


def video(t, p):
    """复合视频信号（含同步头），单位 V。同步头为正，幅度 = p.amp"""
    ph = t % TLINE
    if ph < SYNC:
        lvl = SYNC_TOP
    elif ph < SYNC + BPORCH:
        lvl = BLACK
    elif ph < SYNC + BPORCH + ACTIVE:
        lvl = BLACK - (BLACK - 0.0) * _content(ph, p)
    else:
        lvl = BLACK
    return lvl * p.amp


# ---------------- 器件方程 ----------------
def ib_of(vb):
    return (IS / BF) * math.expm1(min(vb, 40.0) / VT)


def solve_vb(vc, vs, p, vb0=0.0):
    """求解 (vs - vc - vb)/Rs = vb/R + ib(vb)"""
    vb = vb0
    for _ in range(40):
        f = (vs - vc - vb) / p.Rs - vb / p.R - ib_of(vb)
        df = -1.0 / p.Rs - 1.0 / p.R - (IS / BF) * math.exp(min(vb, 40.0) / VT) / VT
        step = f / df
        if step > 0.5:
            step = 0.5
        elif step < -1.0:
            step = -1.0
        vb -= step
        if vb > 30:
            vb = 30
        if vb < -200:
            vb = -200
        if abs(step) < 1e-12:
            break
    return vb


def dvc(vc, vs, p, vb0):
    vb = solve_vb(vc, vs, p, vb0)
    return (vb / p.R + ib_of(vb)) / p.C, vb


def vout_of(vb, p):
    ic = IS * math.expm1(min(vb, 40.0) / VT)
    v = p.E - p.RL * ic
    if v < VCE_SAT:
        v = VCE_SAT
    return v


def mean_level(p, n=1024):
    """输入信号在一行内的平均值，用作稳态初值（自给偏压=Vc≈输入均值）"""
    return sum(video(k * TLINE / n, p) for k in range(n)) / n


def run(p, nlines=4, dt=20e-9, t0=0.0, settle=0.0, init_mean=True, vc0=None, vb0=None):
    """仿真。settle>0 时先静默跑 settle 秒（用于看稳态），只记录最后的 nlines 行。

    返回 dict: t, vin(A点), vb, vout, vc
    """
    vc = mean_level(p) if init_mean else 0.0
    if vc0 is not None: vc = vc0
    vb = vb0 if vb0 is not None else 0.0
    t = t0
    out = {"t": [], "vin": [], "vb": [], "vout": [], "vc": []}

    def step(vc, vb, t, h):
        # RK4 on Vc，代数量 Vb 每次由 Newton 求得
        k1, vb1 = dvc(vc, video(t, p), p, vb)
        k2, _ = dvc(vc + 0.5 * h * k1, video(t + 0.5 * h, p), p, vb1)
        k3, _ = dvc(vc + 0.5 * h * k2, video(t + 0.5 * h, p), p, vb1)
        k4, vb4 = dvc(vc + h * k3, video(t + h, p), p, vb1)
        return vc + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6.0, vb4

    t_end_record = t0 + settle
    t_stop = t_end_record + nlines * TLINE
    guard = 0
    while t < t_stop - 1e-15:
        guard += 1
        if guard > 40_000_000:
            break
        if t >= t_end_record - 1e-18:
            vs = video(t, p)
            out["t"].append(t)
            out["vin"].append(vs - p.Rs * (vb / p.R + ib_of(vb)))
            out["vb"].append(vb)
            out["vc"].append(vc)
            out["vout"].append(vout_of(vb, p))
        vc, vb = step(vc, vb, t, dt)
        t += dt
    return out


def metrics(p, nlines=80, dt=40e-9):
    """先跑 nlines 行让自给偏压建立，再统计最后两行的稳态指标"""
    vc = mean_level(p)
    vb = 0.0
    t = 0.0
    hist_t, hist_vout, hist_vb, hist_vin, hist_vc = [], [], [], [], []

    def step(vc, vb, t, h):
        k1, vb1 = dvc(vc, video(t, p), p, vb)
        k2, _ = dvc(vc + 0.5 * h * k1, video(t + 0.5 * h, p), p, vb1)
        k3, _ = dvc(vc + 0.5 * h * k2, video(t + 0.5 * h, p), p, vb1)
        k4, vb4 = dvc(vc + h * k3, video(t + h, p), p, vb1)
        return vc + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6.0, vb4

    t_total = nlines * TLINE
    while t < t_total:
        if t >= (nlines - 2) * TLINE:
            hist_t.append(t)
            hist_vb.append(vb)
            hist_vc.append(vc)
            hist_vout.append(vout_of(vb, p))
            hist_vin.append(video(t, p) - p.Rs * (vb / p.R + ib_of(vb)))
        vc, vb = step(vc, vb, t, dt)
        t += dt

    import statistics
    vmax = max(hist_vb)
    vmin = min(hist_vb)
    vout_max = max(hist_vout)
    vout_min = min(hist_vout)
    thresh = (vout_max + vout_min) / 2
    # 单个同步脉冲宽度（只统计一个行周期的窗口）
    one = [(i, v) for i, v in enumerate(hist_vout) if i * dt < TLINE]
    low = [i for i, v in one if v < thresh]
    pulse_w = len(low) * dt
    vc_one = [hist_vc[i] for i, _ in one]
    droop = (max(vc_one) - min(vc_one)) * 1000 if vc_one else 0.0
    return {
        "vb_max": vmax, "vb_min": vmin,
        "vc_avg": statistics.fmean(hist_vc),
        "vout_hi": vout_max, "vout_lo": vout_min,
        "pulse_amp": vout_max - vout_min,
        "pulse_width_us": pulse_w * 1e6,
        "droop_mV": droop,
        "ib_peak_uA": ib_of(vmax) * 1e6,
        "vc_end": vc, "vb_end": vb,
    }


if __name__ == "__main__":
    p = P()
    m = metrics(p)
    for k, v in m.items():
        print(f"{k:16s} {v:10.4f}")
