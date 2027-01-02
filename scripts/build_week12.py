#!/usr/bin/env python3
"""Build week12.html from the recorded results only. Every number shown is read from data/week12/*.json through N(), which
also writes its path to web_numbers_week12.json; `--check` reads page, registry and data again and compares them.
Source: neuralipc_clean, branch hdu/results, commit 44e713e9, results/ablations/r70_final_aligned_hdu.json.
Error = relative L2 of the centre-of-mass displacement against the reference; time = mean wall time per step, first step included."""
import hashlib, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/week12/results_used.json"
DATA = json.loads(SRC.read_text())
REG, R, MF = {}, "records", "method_figs"
IMG = ROOT / "assets/images"
OUR, IPC_C, GREY = "#1f6b3a", "#2563b8", "#9aa6b5"


def get(path):
    x = DATA
    for p in path:
        x = x[p]
    return x


def N(path, digits=2, unit=""):
    """A number on the page: value read from the data file, display text and path registered."""
    v = get(path)
    text = f"{v:.{digits}f}{unit}"
    key = "n" + hashlib.md5(("/".join(map(str, path)) + text).encode()).hexdigest()[:8]
    REG[key] = dict(value=v, display=text, path=list(path))
    return f'<span data-num="{key}">{text}</span>'


SCENES = [("vy_0.25mps", "球，0.25 m/s", "r70_124_aligned_hdu"), ("vy_0.50mps", "球，0.5 m/s", "r70_124_aligned_hdu"),
          ("vy_1.00mps", "球，1 m/s", "r70_132_aligned_hdu"), ("vy_2.00mps", "球，2 m/s", "r70_132_aligned_hdu"),
          ("sphere_headon_E5e4", "两球正碰", "r70_124_aligned_hdu"), ("oblique_frictionless_mu00", "球斜向落地", "r70_149_aligned_hdu"),
          ("duck", "鸭兔碰撞", "r70_124_aligned_hdu"), ("torus", "圆环对圆环", "r70_124_aligned_hdu")]
IPC_KEYS = ["12_1", "12_8", "8_1", "8_8", "6_1", "6_8"]


def points(scene, group):
    """All IPC settings of a scene: (path, error, ms, half step?)."""
    out = []
    for k in IPC_KEYS:
        for g, name, half in ((group, f"{scene}_{k}", False), ("r70_125_aligned_hdu", f"{scene}_{k}_halfipc", True)):
            out.append(((R, g, name), get((R, g, name, "median")), get((R, g, name, "all_ms", 1)), half))
    return out


def err(p):
    return N((*p, "median"), 2, "%")


def ms(p):
    return N((*p, "all_ms", 1), 1)


def table(head, rows, good=()):
    b = "".join("<tr>" + "".join(f'<td{" class=good" if j in good else ""}>{c}</td>' for j, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="tablewrap"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{b}</tbody></table></div>'


def figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    from matplotlib.patches import FancyBboxPatch
    name = next(f.name for f in fm.fontManager.ttflist if "Noto Sans CJK SC" in f.name or "Noto Sans CJK JP" in f.name)
    plt.rcParams.update({"font.family": name, "font.size": 11, "axes.unicode_minus": False, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": "#8793a3"})
    # 1. pipeline
    fig, ax = plt.subplots(figsize=(9.2, 2.5)); ax.set_xlim(0, 9.2); ax.set_ylim(0, 2.5); ax.axis("off")
    boxes = [("仿射位形\n(A, t)", "每体 12\n自由度"), ("接触区检测\n与重叠量 w", "自适应\n接触网格"), ("接触 QP\n求压力 p", "活动集\n+ FFT"),
             ("能量与\n广义力", "解析\n伴随梯度"), ("BDF2 步", "12 自由度\n+ 振动模态")]
    for i, (a, b) in enumerate(boxes):
        x = 0.1 + i * 1.82
        ax.add_patch(FancyBboxPatch((x, 1.0), 1.5, 1.05, boxstyle="round,pad=0.03,rounding_size=0.09", fc="#e7f1ea" if i in (2, 3) else "#f0f4fa", ec=OUR if i in (2, 3) else "#9db3cf", lw=1.3))
        ax.text(x + .75, 1.525, a, ha="center", va="center", fontsize=12.5, color="#202b3a"); ax.text(x + .75, .5, b, ha="center", va="center", fontsize=11, color="#637184")
        if i < 4:
            ax.annotate("", xy=(x + 1.79, 1.525), xytext=(x + 1.54, 1.525), arrowprops=dict(arrowstyle="-|>", color="#637184", lw=1.4))
    fig.savefig(IMG / "w12_pipeline.png", dpi=200, bbox_inches="tight"); plt.close(fig)
    # 2. eight scenes: error against time
    fig, axes = plt.subplots(4, 2, figsize=(9.2, 12.4))
    for a, (s, label, g) in zip(axes.flat, SCENES):
        pts = points(s, g)
        for half, fc, lab in ((False, IPC_C, "IPC，同样步长"), (True, "none", "IPC，步长减半")):
            a.scatter([p[2] for p in pts if p[3] == half], [p[1] for p in pts if p[3] == half], s=46, fc=fc, ec=IPC_C, lw=1.3, label=lab, zorder=3)
        e, t = get((R, g, f"{s}_vib", "median")), get((R, g, f"{s}_vib", "all_ms", 1))
        lo = min(min(p[1] for p in pts), e) / 1.7; hi = max(max(p[1] for p in pts), e) * 1.5
        x0, x1 = min(min(p[2] for p in pts), t) / 1.35, max(max(p[2] for p in pts), t) * 1.3
        a.fill_between([x0, t], lo, e, color=OUR, alpha=.10, lw=0, zorder=1)
        a.scatter([t], [e], s=190, marker="*", color=OUR, label="本方法", zorder=5)
        a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(x0, x1); a.set_ylim(lo, hi)
        from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter, NullLocator
        a.xaxis.set_major_locator(FixedLocator([v for v in (5, 10, 20, 50, 100, 200, 400) if x0 < v < x1])); a.yaxis.set_major_locator(FixedLocator([v for v in (.03, .1, .3, 1, 3, 10, 30) if lo < v < hi]))
        for ax_ in (a.xaxis, a.yaxis):
            ax_.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); ax_.set_minor_locator(NullLocator()); ax_.set_minor_formatter(NullFormatter())
        a.set_title(label, fontsize=12.5, loc="left"); a.set_xlabel("每步用时 (ms)"); a.set_ylabel("误差 (%)"); a.grid(alpha=.25)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=3, frameon=False, fontsize=12.5, bbox_to_anchor=(.5, 1.0)); fig.tight_layout(rect=(0, 0, 1, .975), h_pad=1.6)
    fig.savefig(IMG / "w12_eight_scenes.png", dpi=170); plt.close(fig)
    # 3. finger press
    fig, a = plt.subplots(figsize=(9.2, 3.9))
    for k, lab in FINGER:
        x, y = get(FT(k)), get((R, "R159", "rows", f"139_{k}", "refined_pct", 1)); ours = k == "vibration"
        a.scatter([x], [y], s=210 if ours else 60, marker="*" if ours else "o", color=OUR if ours else IPC_C, zorder=3)
        off = {"2_1": (9, 5), "3_8": (-9, -16), "2_8": (9, -4)}.get(k, (9, 5))
        a.annotate(lab, (x, y), xytext=off, ha="right" if k == "3_8" else "left", textcoords="offset points", fontsize=11.5, color=OUR if ours else "#354a63")
    a.set_xlim(0, 262); a.set_ylim(0, 31); a.set_xlabel("每步用时 (ms)"); a.set_ylabel("竖直力误差 (%)"); a.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(IMG / "w12_finger.png", dpi=190); plt.close(fig)
    # 4. network transfer
    fig, a = plt.subplots(figsize=(9.2, 3.5)); G = ["catalog", "r70_91_B_hdu", "groups"]
    names = [("all", "全部"), ("slender", "细长形状"), ("thick", "粗壮形状")]
    for j, (m, lab, c) in enumerate((("pchip", "直接迁移 (c = 0)", GREY), ("nested", "网络修正", OUR))):
        v = [get((*G, g, m, "median_pct")) for g, _ in names]
        b = a.bar([i + (j - .5) * .36 for i in range(3)], v, .34, color=c, label=lab)
        a.bar_label(b, [f"{x:.1f}" for x in v], padding=3, fontsize=11.5)
    a.set_xticks(range(3), [f"{t}（{get((*G, g, 'n_pairs'))} 对）" for g, t in names], fontsize=12); a.set_ylabel("能量误差中位数 %"); a.legend(frameon=False, fontsize=12); a.margins(y=.15)
    fig.tight_layout(); fig.savefig(IMG / "w12_network.png", dpi=190); plt.close(fig)


FINGER = [("vibration", "本方法"), ("1_1", "IPC 细网格，默认"), ("1_8", "IPC 细网格，距离 1/8"), ("2_1", "IPC 中网格，默认"), ("2_8", "IPC 中网格，距离 1/8"),
          ("3_1", "IPC 粗网格，默认"), ("3_8", "IPC 粗网格，距离 1/8")]


def FT(k):
    """Path of the median round by mean step time (rounds 1-3; round 0 is warm-up)."""
    rounds = get((R, "R139", "rows", k, "rounds")); i = sorted(range(1, len(rounds)), key=lambda q: rounds[q]["mean_ms"])[(len(rounds) - 1) // 2]
    return (R, "R139", "rows", k, "rounds", i, "mean_ms")


def vid(f, cap):
    return f'<figure><video controls autoplay muted loop preload="metadata" playsinline poster="assets/images/poster_{f}.jpg" src="assets/videos/{f}.mp4"></video><figcaption>{cap}</figcaption></figure>'


def body():
    rows, wins = [], 0
    for s, label, g in SCENES:
        o = (R, g, f"{s}_vib"); oe, ot = get((*o, "median")), get((*o, "all_ms", 1)); pts = points(s, g); same = [p for p in pts if not p[3]]
        best, fast = min(same, key=lambda p: p[1]), min(same, key=lambda p: p[2]); wins += not any(p[1] <= oe and p[2] <= ot for p in pts)
        rows.append([label, f"{err(o)} / {ms(o)}", f"{err(best[0])} / {ms(best[0])}", f"{err(fast[0])} / {ms(fast[0])}"])
    assert wins == 7, wins
    dk = "r70_124_aligned_hdu"
    sc = [[l, get(("scenes", s, "tets")), f'{get(("scenes", s, "E")):.0e}'.replace("e+0", "×10<sup>") + "</sup>", get(("scenes", s, "v")), f'{get(("scenes", s, "dt"))*1e3:g}', str(get(("scenes", s, "steps")))] for s, l, _ in SCENES]
    MT = lambda s, *k: N(("main_table_md", s, *k), 2, "%")
    abl = [[l, MT(s, "no_vibration"), MT(s, "with_vibration")] for s, l, _ in SCENES]
    rng = [[l, f'{MT(s, "ours_range", 0)} 至 {MT(s, "ours_range", 1)}', f'{MT(s, "ipc_range", 0)} 至 {MT(s, "ipc_range", 1)}'] for s, l, _ in SCENES]
    mats = []
    for key, lab in (("regime1_baseline_E5e4_nu030", "E = 5×10<sup>4</sup> Pa，ν = 0.30"), ("regime1b_mid_E1e5_nu030", "E = 10<sup>5</sup> Pa，ν = 0.30"),
                     ("regime2_stiff_E1e6_nu030_dt0025", "E = 10<sup>6</sup> Pa，ν = 0.30"), ("regime3_incomp_E5e4_nu045", "E = 5×10<sup>4</sup> Pa，ν = 0.45")):
        P = (R, "r70_135_aligned_hdu"); o = (*P, key + "_12_0.0_1"); others = [(*P, k) for k in get(P) if k.startswith(key + "_") and "_0.0_" not in k]
        b = min(others, key=lambda p: get((*p, "median"))); f = min(others, key=lambda p: get((*p, "all_ms", 1)))
        assert not any(get((*p, "median")) <= get((*o, "median")) and get((*p, "all_ms", 1)) <= get((*o, "all_ms", 1)) for p in others)
        mats.append([lab, f"{err(o)} / {ms(o)}", f"{err(b)} / {ms(b)}", f"{err(f)} / {ms(f)}"])
    med = lambda k, q: (R, "R167", "rows", k, "rounds", sorted((1, 2, 3), key=lambda i: get((R, "R167", "rows", k, "rounds", i, q)))[1], q)
    cell = lambda k: f'{N(med(k, "error_pct"), 2, "%")} / {N(med(k, "all_ms"), 1)}'
    finer = [[label] + [cell(f"{s}_{k}") for k in ("vib", "16_1", "16_8")] for s, label, _ in SCENES[:6]]
    for s, *_ in SCENES[:6]:
        o = [get(med(s + "_vib", q)) for q in ("error_pct", "all_ms")]
        assert not any(get(med(f"{s}_{k}", "error_pct")) <= o[0] and get(med(f"{s}_{k}", "all_ms")) <= o[1] for k in ("16_1", "16_8")), s
    sb = lambda lib, s: N((R, "softbody_best", lib, s, "error_pct"), 2, "%")
    soft = [[n, sb(l, "a"), sb(l, "h")] for n, l in (("Genesis FEM", "genesis"), ("MuJoCo 软体", "mujoco"), ("Newton VBD", "newton"), ("Drake 可变形体", "drake"))]
    soft.append(["<b>本方法</b>"] + [f'<b>{N((R, "176", s, "P2", "main"), 2, "%")}</b>' for s in ("vy_1.00mps", "sphere_headon_E5e4")])
    RB = lambda m: N((R, "176_rebound", "ratios", "vy_1.00mps", m, 1), 2)
    AB = lambda k: (R, "r70_56_abd_aligned_hdu", "vy_1.00mps_" + k)
    JN = lambda v, c: N((R, "r70_190_joint", v, "slender", c), 1, "%")
    joint = [["单一能量倍率迁移（无网络）", JN("A", "scale_energy"), "未评测"], ["<b>标定柔度直接迁移（无网络）</b>", f'<b>{JN("C", "direct_energy")}</b>', JN("C", "direct_force")]]
    joint += [[f"柔度修正网络，第 {n} 版", JN(v, "net_energy"), JN(v, "net_force")] for n, v in ((1, "A"), (2, "C"), (3, "D"))]
    PL = lambda k, q: N((R, "R161", "rows", k, "rounds", 1, q), 1 if q == "error_pct" else 0, "%" if q == "error_pct" else "")
    SL = lambda k: N((R, "r70_103_final_aligned_hdu", k, "median"), 1, "%")
    B = lambda s, m: N((R, "176", s, m, "main"), 2 if m == "P2" else 1, "%")
    three = ["vy_1.00mps", "sphere_headon_E5e4", "duck"]
    base = [["libuipc 刚体", "刚体，接触势垒"] + [B(s, "rigid") for s in three], ["ABD [5]", "12 自由度仿射体，接触势垒"] + [B(s, "abd") for s in three],
            ["MuJoCo", "刚体，软约束"] + [B(s, "MuJoCo") for s in three], ["Drake 水弹性 [6]，刚度经标定", "刚体，压力场"] + [B(s, "DrakeCal") for s in three],
            ["Winkler 地基", "12 自由度，局部独立弹簧"] + [B(s, "Winkler") for s in three], ["Hertz", "12 自由度，解析球接触"] + [B(s, "Hertz") for s in three[:2]] + ["不适用"],
            ["<b>本方法</b>", "12 自由度 + 残余柔度 + 振动模态"] + [f"<b>{B(s, 'P2')}</b>" for s in three]]
    F = lambda k: N((R, "R159", "rows", f"139_{k}", "refined_pct", 1), 1, "%")
    fin = [["本方法", F("vibration"), N(FT("vibration"), 0)], ["最快的 IPC（粗网格，默认 \\(\\hat d\\)）", F("3_1"), N(FT("3_1"), 0)], ["误差最小的 IPC（原网格，\\(\\hat d/8\\)）", F("1_8"), N(FT("1_8"), 0)]]
    G = ("catalog", "r70_91_B_hdu", "groups")
    net = [[t, str(get((*G, g, "n_pairs")))] + [N((*G, g, m, q), 1, "%") for q in ("median_pct", "p90_pct") for m in ("pchip", "nested")] for g, t in (("all", "全部"), ("slender", "细长（max γ ≥ 0.7）"), ("thick", "粗壮（max γ < 0.7）"))]
    dr = lambda k: (R, dk, f"duck_{k}")
    duckrows = [["<b>本方法</b>", f'<b>{err(dr("vib"))}</b>', f'<b>{ms(dr("vib"))}</b>']] + [[f"IPC，{m}网格，{h}", err(dr(f"{a}_{b}")), ms(dr(f"{a}_{b}"))] for a, m in (("12", "原"), ("8", "2 倍边长"), ("6", "3 倍边长")) for b, h in (("1", "默认 \\(\\hat d\\)"), ("8", "\\(\\hat d/8\\)"))]
    SP = lambda s, m, k, d, u="": N(("separation", s, m, k), d, u)
    sep = [[l, SP(s, "vib", "dv_pct", 2, "%"), SP(s, "12_1", "dv_pct", 2, "%"), SP(s, "12_8", "dv_pct", 2, "%")] for s, l, _ in SCENES]
    T = (R, "R96"); duck = lambda k: (R, dk, f"duck_{k}")
    fig = lambda f, alt, cap: f'<figure><img src="assets/images/{f}" alt="{alt}" loading="lazy"><figcaption>{cap}</figcaption></figure>'
    grid = lambda *v: '<div class="vgrid">' + "".join(v) + "</div>"
    return [
("s-0", "1. 摘要", f"""
<p class="lead"><b>本阶段完成了一个静态凝聚的软体接触模型：每个物体用 12 个仿射自由度和至多 32 个振动模态描述，接触区的局部弹性变形通过变分不等式消去，只保留接触能量。</b>在八个无摩擦碰撞基准的七个中，所测 12 种 IPC 设置（三种网格、两种障碍激活距离、两种步长）没有一种同时达到更低的误差和更短的用时。</p>
<ul>
<li><b>精度与速度：</b>59.1 万四面体的鸭兔碰撞，质心误差 {err(duck('vib'))}，每步 {ms(duck('vib'))} ms；同步长下最快的 IPC 为 {err(duck('6_1'))}，{ms(duck('6_1'))} ms。</li>
<li><b>材料：</b>杨氏模量跨 20 倍、泊松比 0.30 至 0.45，共用一套参数，上述结论不变。</li>
<li><b>神经修正：</b>已知一种材料下的能量、预测另一种材料时，能量误差中位数由 {N((*G, 'all', 'pchip', 'median_pct'), 1, '%')} 降至 {N((*G, 'all', 'nested', 'median_pct'), 1, '%')}（59 对形状）。对训练中未出现的形状，尚未优于无网络的基线。</li>
<li><b>非凸场景的碰后速度：</b>鸭兔分离速度误差为撞击速度的 {SP("duck", "vib", "dv_pct", 1, "%")}，高于所有同步长 IPC（不超过 {SP("duck", "6_8", "dv_pct", 1, "%")}），是当前最需要解决的精度问题。</li>
<li><b>例外：</b>圆环对圆环，本方法更慢，误差多数情况下也更大（第 8 节）。</li>
</ul>"""),
("s-demo", "2. 大网格与蒙皮场景", f"""
<p>本节只列最终版本算出的结果。摩擦、多体堆叠和关节夹取的功能已实现，但最终版本的定量结果和演示尚未完成，本页不报告。</p>
<h3 id="s-d-1">2.1 大网格非凸碰撞：59.1 万四面体</h3>
<p>鸭（24.3 万）与兔（34.8 万）以 1.5 m/s 相撞，接触面非凸。在线计算只涉及表面接触单元和少量广义坐标，不求解体网格。</p>
{vid("w12_duck_bunny", "鸭兔碰撞，0 至 3.405 s 全程，慢放约 2.2 倍。场景无重力、无地面、无材料阻尼，两物体分离后持续平移和振动，不会趋于静止。左：参考解。右：本方法。颜色为局部形变，即顶点位移减去其最佳仿射拟合后的大小。形变按原尺度绘制，未放大。")}
<p>逐顶点核对：两种方法使用同一组表面顶点（鸭 28,000 个，兔 40,372 个）。记顶点 \\(i\\) 的位移为 \\(u_i\\)，面积权重为 \\(w_i\\)，局部形变取 \\(u^{{\\rm loc}}=u-\\arg\\min_{{u^{{\\rm aff}}}}\\sum_i w_i\\lVert u_i-u^{{\\rm aff}}_i\\rVert^2\\)。下表统计碰撞之后 \\(t\\in[0.90,3.405]\\) s 内的全部共同时刻，空间上按面积加权，取均方根。</p>
{table(["物体", "局部形变：参考解（mm）", "局部形变：本方法（mm）", "两者之差（mm）", "相关系数均值", "相关系数最小值"], [[n] + [N(("local_deformation", k, q), dg) for q, dg in (("ref_rms_mm", 1), ("ours_rms_mm", 1), ("err_rms_mm", 1), ("corr", 3), ("corr_min", 3))] for n, k in (("鸭", "duck"), ("兔", "bunny"))])}
<p>振动核对：将两种解的局部形变投影到参考解的第一主成分，比较主频；再比较顶点加速度的均方根 \\(a_{{\\rm rms}}\\)，即 \\((u^{{n+1}}-2u^n+u^{{n-1}})/\\Delta t^2\\) 在全部顶点和时刻上的均方根，它直接度量表面抖动的强弱。</p>
{table(["物体", "主频：参考解（Hz）", "主频：本方法（Hz）", "a_rms：参考解（m/s²）", "a_rms：本方法（m/s²）", "末时刻顶点误差（mm）", "末时刻位移（mm）"], [[n] + [N(("local_deformation", k, q), dg) for q, dg in (("freq_ref", 3), ("freq_ours", 3), ("acc_ref", 2), ("acc_ours", 2), ("world_err_mm", 0), ("disp_mm", 0))] for n, k in (("鸭", "duck"), ("兔", "bunny"))])}
<p>鸭嘴和兔耳的弯曲由振动模态给出，12 个仿射自由度不能表示。本方法的 \\(a_{{\\rm rms}}\\) 低于参考解，兔的差距较大，说明高频分量偏弱。接触初期（\\(t<0.6\\) s）兔耳的形变比参考解早，兔的相关系数在 0.6 s 时为 {N(("local_deformation", "bunny", "corr_060"), 2)}，之后升高。参考网格自身的离散误差：将四面体一分八后，前三阶固有频率鸭下降不超过 1.4%，兔下降不超过 2.3%。</p>
{fig("w12_duck_traj.png", "鸭兔碰撞的质心轨迹与偏差", "左：两物体质心的竖直位移。右：质心与参考解的偏差，合并两个物体与三个方向。")}
{table(["方法（同步长）", "质心误差", "ms / 步"], duckrows)}
<p>\\(\\hat d/8\\) 的三种 IPC 设置误差更低，用时均在本方法的 3 倍以上。</p>
<p><b>该场景的主要误差在分离之后。</b>接触阶段本方法的偏差小于 1 mm，约 0.7 s 起偏差近似线性增长，末步为 {SP("duck", "vib", "end_mm", 1)} mm，大于同网格 IPC 的 {SP("duck", "12_1", "end_mm", 1)} mm。两物体分离时的相对速度误差为撞击速度的 {SP("duck", "vib", "dv_pct", 1, "%")}，同步长 IPC 各设置为 {SP("duck", "8_8", "dv_pct", 1, "%")} 至 {SP("duck", "6_8", "dv_pct", 1, "%")}。上表的时空误差以总位移归一化，会掩盖这一差异；计算时间更长时，本方法的误差会超过同网格 IPC。步长减半后误差不变，因此不是时间离散造成的。</p>
<h3 id="s-d-5">2.2 蒙皮手指按压</h3>
<p>蒙皮表面 \\(x(X)=\\sum_j w_j(X)\\,(R_jX+t_j)\\)，\\(w_j\\) 为骨骼权重。每步将变形后的表面送入第 3 节的接触求解，不需要改动接触模型。算例为三节手指按给定动作弯曲，压向软体兔子，比较下压阶段的竖直接触力。</p>
{fig("w12_finger.png", "蒙皮手指按压的误差与用时", "竖直力误差与每步用时。细、中、粗网格的目标边长依次为 1、2、3 倍；“距离 1/8”指激活距离为默认值的 1/8。")}
{table(["方法", "竖直力误差", "ms / 步"], fin)}
<p class="small muted">参考解重复计算之间的差异为 5% 至 8%，与本方法的误差相当，因此只能说明本方法更接近参考解。手指位姿预先给定，本方法的用时不含手指求解，IPC 的用时包含。</p>"""),
("s-1", "3. 方法", fig("w12_pipeline.png", "单步计算流程", "单步计算流程。压力、能量和广义力由同一个二次规划给出，因此力是能量的精确梯度。") + r"""
<h3 id="s-1-1">3.1 降阶坐标与静态凝聚</h3>
<p>物体 \(b\) 的位形取 \(x = A_b X + t_b + u\)，其中 \(q_b=(A_b,t_b)\in\mathbb{R}^{12}\)，\(u\) 为与仿射运动正交的局部弹性位移（\(G u=0\)）。接触时间远长于局部弹性波的传播时间时，\(u\) 可视为准静态，并按给定的 \(q\) 消去 [2]：</p>
\[ U_c(q)=\min_{u}\;\tfrac12\,u^{\top}K u\quad \text{s.t.}\quad Gu=0,\;\; w(q)-B^{\top}u\le 0 \]
<p>\(K\) 为有限元刚度，\(w\) 为仿射位形下两表面沿接触法向的重叠量，\(B\) 为单位压力对应的载荷。其对偶问题只含接触压力 \(p\)：</p>
\[ U_c(q)=\max_{p\ge 0}\;A\Big[\,p^{\top}w(q)-\tfrac12\,p^{\top}C(q)\,p\,\Big],\qquad 0\le p\;\perp\;Cp-w\ge 0 \]
<p>\(A=h^2\) 为接触网格的单元面积，\(C\) 为表面柔度。最优点处 \(Cp=w\)（活动集上），故 \(U_c=\tfrac12 A\,p^{\top}w\)。本模型无需障碍函数，互补条件给出单侧接触。</p>
<h3 id="s-1-2">3.2 柔度的分解</h3>
\[ C=\sum_b\Big(C^{\mathrm{hs}}_b+\Phi_b\,\Sigma_b\,\Phi_b^{\top}\Big) \]
<p><b>半空间部分</b>采用 Boussinesq–Love 核 [3]，按单元平均的 Galerkin 形式离散：</p>
\[ \big(C^{\mathrm{hs}}_b\big)_{ij}=\frac{c_i c_j}{\pi E'_b A}\int_{\square_i}\!\int_{\square_j}\frac{\mathrm{d}y\,\mathrm{d}x}{\lVert x-y\rVert},\qquad E'_b=\frac{E_b}{1-\nu_b^2} \]
<p>\(c_i\) 为单元内真实表面积与投影面积之比。该核在 \(\mathbb{R}^3\) 中正定，不同接触区之间用同一公式，因此多接触区的相互作用也包含在内。</p>
<p><b>残余部分</b>补偿有限尺寸与几何形状。对每个物体离线计算锁定仿射运动后的表面柔度 \(K_{\mathrm{lock}}=B^{\top}G_{\mathrm{lock}}B\)，减去半空间算子 \(H\)，再做低秩逼近：</p>
\[ W^{-1/2}\,(K_{\mathrm{lock}}-H)\,W^{-1/2}\;\approx\;\sum_{m=1}^{80}\sigma_m\,v_m v_m^{\top},\qquad r_m=W^{-1/2}v_m \]
<p>\(W\) 为表面质量（集中）矩阵，\(\Phi\) 由 \(r_m\) 在接触点插值得到。分解采用随机化值域搜索与 Rayleigh–Ritz [4]，有限元为 P2 单元，Ritz 残差不大于 0.01 的模态才可使用。</p>
""" + fig("w12_m_compliance.png", "残余柔度模态及其对接触力的作用", f"残余柔度。(a) 兔的前三个残余模态在表面上的法向位移，红蓝表示方向相反，主要集中在双耳。(b) 模态强度随序号快速衰减，因此可以截断到 80 个。(c) 在鸭兔碰撞的每一步位形上按 3.2 和 3.3 节求解得到的接触力：只用半空间时，峰值力偏低 {N((MF, 'peak_deficit_halfspace_pct'), 1, '%')}；加入 80 个残余模态后，与求解器逐步输出的接触力的偏差中位数为 {N((MF, 'median_dev_80_pct'), 1, '%')}。") + r"""
<h3 id="s-1-3">3.3 接触网格与求解</h3>
<p>每个接触区 \(z\) 的单元边长由受压区等面积半径 \(a_z\) 和平均表面边长 \(e_{\min}\) 决定，并迭代至不动点：</p>
\[ h_z=\min\!\Big(\frac{a_z(h_z)}{16},\;\frac{e_{\min}}{2}\Big) \]
<p>系数 16 由 558 个静态位姿的收敛测试确定，所有场景共用。二次规划用原始–对偶活动集法 [7] 求解：候选单元较少时用稠密 Cholesky；其余情况用共轭梯度，矩阵向量积由 FFT 卷积计算 [8]，以循环矩阵预条件 [9]。</p>
""" + fig("w12_m_contact.png", "从重叠到压力", f"从重叠到压力，取自鸭兔碰撞中接触力达到峰值 {N((MF, 'peak_force_kN'), 1)} kN 的时刻。(a) 两个仿射物体互相重叠。(b) 过接触中心的剖面，竖线为网格单元上沿法向测得的重叠量。(c) 接触网格上的重叠量。(d) 二次规划给出的压力，受压区以外压力为零。重叠是仿射位形的量，由表面的局部位移抵消。") + r"""
<h3 id="s-1-4">3.4 广义力</h3>
<p>由包络定理，\(p\) 对 \(q\) 的导数不进入一阶变分：</p>
\[ f=-\frac{\partial U_c}{\partial q}=-A\Big[\Big(\frac{\partial w}{\partial q}\Big)^{\!\top}p-\tfrac12\,p^{\top}\frac{\partial C}{\partial q}\,p\Big] \]
<p>\(\partial C/\partial q\) 包含接触坐标架的转动、面积比 \(c_i\) 和模态插值点的变化，均用解析伴随计算。</p>
<h3 id="s-1-5">3.5 振动模态与残余柔度</h3>
<p>准静态假设略去了碰撞后残留在物体内的振动能。为此保留锁定仿射运动后的固有模态 \(K\psi_k=\omega_k^2M\psi_k\)，\(G\psi_k=0\)，\(\psi_k^{\top}M\psi_l=\delta_{kl}\)，其坐标 \(a_k\) 满足 \(\ddot a_k+\omega_k^2a_k=F_k\)。BDF2 离散后：</p>
\[ a_k^{n+1}=\frac{\kappa}{\omega_k^2+\kappa}\,\hat a_k+\frac{1}{\omega_k^2+\kappa}\,F_k,\qquad \kappa=\frac{9}{4\Delta t^2} \]
<p>静态柔度中已包含每个模态的 \(1/\omega_k^2\)。为避免重复计入，用残余柔度修正 [10, 11]，并从重叠量中扣除模态的自由运动和仿射应变引起的表面位移：</p>
\[ C\leftarrow C-\sum_k d_k\,\psi^n_k{\psi^n_k}^{\!\top},\quad d_k=\frac{\kappa}{\omega_k^2(\omega_k^2+\kappa)};\qquad w\leftarrow w-\sum_k\frac{\kappa\,\hat a_k}{\omega_k^2+\kappa}\,\psi^n_k-J_e\,e(A) \]
<p>保留满足 \(\omega_k/\sqrt{\kappa}<10\) 的模态，上限 32 个。\(\Delta t\to\infty\) 时上式退化为静态模型。</p>
""" + fig("w12_m_vibration.png", "兔的振动模态与接触时长", f"为什么需要振动模态。(a) 兔在锁定仿射运动后的前四个固有模态，颜色表示位移大小，灰色为静止形状，位移经放大；低频模态以双耳弯曲为主。(b) 前四个模态的周期为 {N((MF, 'bunny_period_s', 3), 2)} 至 {N((MF, 'bunny_period_s', 0), 2)} s，长于整段接触的 {N((MF, 'contact_s'), 2)} s，对这些模态准静态假设不成立，须保留其惯性。模态在约 8.2 万个四面体的网格上计算。") + r"""
<h3 id="s-1-6">3.6 时间积分</h3>
<p>每步求解 12 自由度的增量势能，\(\hat q\) 为 BDF2 预测，\(\mathcal{M}\) 为仿射质量矩阵：</p>
\[ q^{n+1}=\arg\min_q\;\tfrac{\kappa}{2}\lVert q-\hat q\rVert^2_{\mathcal{M}}+V\Big[\tfrac{\mu}{2}(\lVert A\rVert_F^2-3)-\mu\ln J+\tfrac{\lambda}{2}\ln^2\!J\Big]+\tfrac12\,\epsilon^{\top}\Delta K\,\epsilon+\widetilde U_c(q)-f_{\mathrm{ext}}^{\top}q \]
<p>\(J=\det A\)，\(\Delta K\) 为振动模态与仿射应变 \(\epsilon\) 的刚度耦合。\(\widetilde U_c\) 是 \(U_c\) 在外推位姿 \(q^*=q^n+\Delta t(\tfrac32 v^n-\tfrac12 v^{n-1})\) 处的单侧二次近似，因此每步只求解一次接触问题，属于线性隐式 BDF2 [12]。线搜索保证 \(J>0\)。</p>
<h3 id="s-1-7">3.7 摩擦与关节</h3>
<p>摩擦采用 IPC 的 \(C^1\) 光滑 Coulomb 势 [1]。法向力 \(\lambda_k\) 取自接触压力，\(u_k\) 为一步内的切向滑移，\(\mu_f\) 为摩擦系数，\(\epsilon_v\) 为黏滑过渡速度：</p>
\[ D(q)=\sum_k \mu_f\,\lambda_k\,f_0(\lVert u_k\rVert),\qquad f_0'(y)=\begin{cases} -\dfrac{y^2}{(\epsilon_v\Delta t)^2}+\dfrac{2y}{\epsilon_v\Delta t}, & y<\epsilon_v\Delta t\\[4pt] 1, & y\ge\epsilon_v\Delta t\end{cases} \]
<p>关节机构以关节坐标 \(\theta\) 参数化连杆位形 \(q_i(\theta)\)，关节力由链式法则得到：</p>
\[ \tau_c=-\sum_i\Big(\frac{\partial q_i}{\partial\theta}\Big)^{\!\top}\frac{\partial U_c}{\partial q_i} \]"""),
("s-set", "4. 实验设置", r"""
<p>所有物体 \(\nu=0.30\)，\(\rho=100\ \mathrm{kg/m^3}\)，球半径 0.5 m。斜向落地场景含重力，其余无重力；均无摩擦。</p>""" +
table(["场景", "四面体数", "E (Pa)", "初速度 (m/s)", "Δt (ms)", "步数"], sc) + r"""
<p><b>误差。</b>两物体质心位移的时空相对 \(L_2\) 误差，\(x_c\) 相对各自初始位置：</p>
\[ e=\Big(\sum_{n,b}\lVert x^{n}_{c,b}-x^{n,\mathrm{ref}}_{c,b}\rVert^2\Big)^{1/2}\Big/\Big(\sum_{n,b}\lVert x^{n,\mathrm{ref}}_{c,b}\rVert^2\Big)^{1/2} \]
<p><b>参考解。</b>libuipc 的全网格 FEM-IPC [1]，BDF2，步长为 \(\Delta t/4\) 或 \(\Delta t/8\)，球类场景另加密网格，障碍激活距离取默认值的 1/8。<br>
<b>对手。</b>同一 libuipc，步长 \(\Delta t\) 和 \(\Delta t/2\)，三档网格（与本方法相同、约 2/3、约 1/2 分辨率），激活距离 \(\hat d\) 取默认值和 1/8。<br>
<b>计时。</b>同一张 A100 上各方法交替运行，弃去预热轮，取全程平均每步用时（含首步）的多轮中位数。</p>"""),
("s-2", "5. 定量基准", f"""
<h3 id="s-2-0">5.1 误差与用时</h3>
{fig("w12_eight_scenes.png", "八个场景的误差与用时", "各场景的误差与每步用时，对数坐标。绿色区域内误差和用时均低于本方法，仅圆环场景中出现 IPC 设置。")}
{table(["场景", "本方法：误差 / ms", "同步长下误差最小的 IPC", "同步长下最快的 IPC"], rows, (1,))}
<p>鸭兔场景中有多种 IPC 设置误差更低，但用时均在本方法的 3 倍以上。</p>
<p><b>分离速度。</b>时空误差以总位移归一化，对碰后速度不敏感，因此另列末段 10 步的速度误差，以撞击速度归一化：</p>
{table(["场景", "本方法", "同网格 IPC，默认 \\(\\hat d\\)", "同网格 IPC，\\(\\hat d/8\\)"], sep)}
<p>六个球类场景中，本方法的分离速度误差低于同步长的全部 IPC 设置。鸭兔和圆环两个非凸场景中，同网格 IPC 更准。</p>
<h3 id="s-2-1">5.2 更细网格的 IPC</h3>
<p>六个球类场景另测试了分辨率提高 1/3 的 IPC（每球 24,576 个四面体）。表中为误差 / ms，单独一批计时。</p>
{table(["场景", "本方法", "IPC，默认 \\(\\hat d\\)", "IPC，\\(\\hat d/8\\)"], finer)}
<h3 id="s-2-2">5.3 参考解敏感性</h3>
<p>为检验结论是否依赖参考解，更换参考解的网格和激活距离后重新评分。下表为各参考解下误差的范围，IPC 取同网格、默认激活距离。</p>
{table(["场景", "本方法", "同网格 IPC"], rng)}
<p>七个场景的结论在全部参考解下成立。0.25 m/s 场景中，本方法与误差最小的 IPC（同网格，\\(\\hat d/8\\)）的次序随参考解改变，视为不可区分。</p>
<h3 id="s-2-3">5.4 振动模态的消融</h3>
{table(["场景", "仅准静态接触", "加入振动模态"], abl, (2,))}
<p>八个场景中七个误差下降，鸭兔和正碰降低约 5 倍，说明碰撞后残留的振动能是准静态模型的主要误差来源。0.25 m/s 时误差上升，原因尚未确定。</p>
<h3 id="s-2-4">5.5 材料</h3>
<p>两球对撞，初速度 2 m/s。表中为误差 / ms，对手为同步长的 6 种 IPC 设置。</p>
{table(["材料", "本方法", "误差最小的 IPC", "最快的 IPC"], mats, (1,))}
<p class="concl">四种材料下，均没有 IPC 设置同时更快且更准。</p>
<p>另外单独验证了 Gent 硬化、Kelvin–Voigt 黏弹性以及横观各向同性和一般各向异性的接触柔度，尚未接入碰撞基准。</p>"""),
("s-4", "6. 与其他接触模型的比较", f"""
<h3 id="s-4-0">6.1 刚体与降阶模型</h3>
{table(["方法", "模型", "球，1 m/s", "两球正碰", "鸭兔"], base)}
<p>ABD 与本方法的整体自由度相同，差别在接触区的局部柔度和振动模态，误差相差一到两个数量级。</p>
<h3 id="s-4-1">6.2 为什么需要局部柔度</h3>
<p>1 m/s 的球，刚体、ABD 和本方法每步分别为 {ms(AB("rigid"))}、{ms(AB("abd"))} 和 {ms(AB("vib"))} ms。刚体瞬时反弹，没有接触持续时间，因此即使恢复系数取 1，解析误差仍为 {N((R, "176_rebound", "ideal", "vy_1.00mps", "main"), 0, "%")}。分离速度与接近速度之比：参考解 {RB("ref")}，本方法 {RB("P2")}，刚体 {RB("rigid")}，ABD {RB("abd")}。</p>
<h3 id="s-4-2">6.3 其他全网格可变形体求解器</h3>
<p>每个求解器扫描多组子步和迭代设置，报告误差最小的一组。Newton 与 MuJoCo 采用调整后的接触参数。未比较用时。</p>
{table(["方法", "球，1 m/s", "两球正碰"], soft)}"""),
("s-6", "7. 神经修正", r"""
<h3 id="s-6-0">7.1 跨材料迁移</h3>
<p>记 \(m(\delta)=U_{\mathrm{ref}}/U_c\) 为压深 \(\delta\) 处参考能量与模型能量之比。已知源材料 \(M_s\) 下的 \(m\)，目标材料 \(M_t\) 下的预测为</p>
\[ \ln m(\delta;M_t)=\ln m(\delta;M_s)+c\,\big[f_\theta(x_t)-f_\theta(x_s)\big] \]
<p>\(f_\theta\) 为多层感知机，\(x\) 为两个物体的无量纲接触特征，\(c\in[0.25,1]\) 由内层验证选取。取 \(c=0\) 即直接迁移。按形状对分五折，测试形状对的目标材料不参与训练。</p>""" + f"""
{fig("w12_network.png", "跨材料迁移的能量误差", "能量误差中位数。灰色为 c = 0，即直接迁移。")}
{table(["形状", "对数", "直接迁移，中位数", "网络，中位数", "直接迁移，P90", "网络，P90"], net)}
<p>改进来自细长形状。粗壮形状的直接迁移已较准，网络使其误差略升。以上为静态评测，第 5 节的碰撞结果均不含网络。</p>""" + r"""
<h3 id="s-6-1">7.2 柔度修正网络：未见过的形状</h3>
<p>能量倍率不能同时修正压力分布和力。为此改为修正二次规划中的柔度，使能量、压力和力一致变化：</p>
\[ C_\theta=\sum_b e^{h_b}\,C^{\mathrm{hs}}_b+\Phi\,\mathrm{diag}\big(\sigma_m e^{g_m}\big)\,\Phi^{\top} \]""" + f"""
<p>\\(h_b\\) 为每个物体的半空间修正，\\(g_m\\) 为每个模态的修正。测试形状均不在训练集中。下表为 {N((R, "r70_190_joint", "A", "slender", "n"), 0)} 组细长样本的误差中位数：</p>
{table(["方法", "能量误差", "力误差"], joint)}
<p>三版网络均未显著优于无网络的柔度迁移。诊断表明，所需修正量与现有输入特征的相关性很弱，且训练样本集中于少数形状族。</p>""" + r"""
<p><b>改进方向。</b>位形固定且压力分布形状不随刚度比改变时，两体柔度可加，于是 \(1/U=\alpha/E_a+\beta/E_b\)，\(\alpha,\beta\) 只取决于几何。材料依赖由公式给出，网络只需预测几何相关的部分。该方案正在补充标签并验证。</p>"""),
("s-8", "8. 局限", f"""
<ul>
<li><b>非凸物体的分离速度。</b>见第 2.1 和 5.1 节，误差高于同网格 IPC。</li>
<li><b>圆环对圆环。</b>初始接触为细长的环形区域，多个接触网格重复覆盖同一位置，平均用时升至 {ms((R, dk, 'torus_vib'))} ms，同网格 IPC 为 {ms((R, dk, "torus_12_8"))} ms。步长减半的 IPC 误差为 {err((R, "r70_125_aligned_hdu", "torus_12_8_halfipc"))}，低于本方法的 {err((R, dk, "torus_vib"))}。</li>
<li><b>准静态按压。</b>两板压圆环（不含振动模态的配置）时，离散接触力存在虚假的水平分量，圆环出现侧移和抖动。竖直力误差为 {N((*T, 'ours'), 1, '%')}，同网格、\\(\\hat d/8\\) 的 IPC 为 {N((*T, 'libuipc_same_mesh_dhat8', 2), 1, '%')}。</li>
<li><b>多体堆叠。</b>32 个球，本方法每步 {PL("ft", "all_ms")} ms，误差 {PL("ft", "error_pct")}；同网格 IPC 为 {PL("12_8", "all_ms")} ms，{PL("12_8", "error_pct")}。目前没有速度优势。</li>
<li><b>细长结构。</b>仿射自由度不含弯曲，振动模态只描述小幅弯曲。悬臂梁误差 {SL("sl1_cantilever_beam_p2")}，同网格 IPC 为 {SL("sl1_cantilever_beam_ipc")}；长径比 7 的杆为 {SL("sl11_ar7_transition_rod_p2")} 和 {SL("sl11_ar7_transition_rod_ipc")}。两条参考轨迹最后一次加密仍分别变化 7.1% 和 3.3%，尚未收敛，以上数值只表示相对当前参考的偏差。</li>
<li><b>大幅局部变形。</b>例如耳朵的大角度弯曲，超出当前自由度的表达范围。</li>
<li><b>自碰撞。</b>目前使用单独的简化接触公式，尚未接入第 3 节的求解。</li>
</ul>
"""),
("s-8b", "9. 后续工作", """
<ol>
<li><b>神经修正：</b>以与材料无关的几何修正为预测量；构建 8 类形状两两组合的数据集，共 288 对、每对 4 种材料和 6 档压深，合计 6,912 条；逐项消融输入特征。</li>
<li><b>对比：</b>Romero 等 [13] 的学习型接触修正。</li>
<li><b>性能：</b>消除环形接触区的重复网格，随后优化多体场景。</li>
<li><b>场景：</b>摩擦、关节机构与多体堆叠的定量对比。</li>
<li><b>自由度：</b>引入可独立弯曲的子结构，处理细长体和大幅局部变形。</li>
</ol>"""),
("s-8c", "10. 已放弃的方案", """
<ul>
<li>整体能量倍率网络与逐单元倍率网络：动态收益不稳定，改为修正柔度。</li>
<li>预测局部转动的网络分支：未进入最终版本。</li>
<li>逐点极分解与 ARAP 表面重建：前者在大弯曲下产生面片折叠，后者过刚。</li>
<li>BDF1：数值阻尼过大，改用 BDF2。</li>
<li>每步多次 Picard 接触迭代：改为外推位姿上的单次求解。</li>
<li>多体场景专用的粗接触网格与人工阻尼：已删除，所有场景共用一套规则。</li>
</ul>"""),
("s-9", "参考文献", """
<ol>
<li>M. Li et al. Incremental Potential Contact: Intersection- and Inversion-free, Large-Deformation Dynamics. <i>ACM Trans. Graph.</i> 39(4), 2020.</li>
<li>R. J. Guyan. Reduction of Stiffness and Mass Matrices. <i>AIAA Journal</i> 3(2), 1965.</li>
<li>A. E. H. Love. The Stress Produced in a Semi-Infinite Solid by Pressure on Part of the Boundary. <i>Phil. Trans. R. Soc. Lond. A</i> 228, 1929.</li>
<li>N. Halko, P.-G. Martinsson, J. A. Tropp. Finding Structure with Randomness. <i>SIAM Review</i> 53(2), 2011.</li>
<li>L. Lan et al. Affine Body Dynamics: Fast, Stable and Intersection-free Simulation of Stiff Materials. <i>ACM Trans. Graph.</i> 41(4), 2022.</li>
<li>R. Elandt et al. A Pressure Field Model for Fast, Robust Approximation of Net Contact Force and Moment between Nominally Rigid Objects. <i>IROS</i>, 2019.</li>
<li>M. Hintermüller, K. Ito, K. Kunisch. The Primal-Dual Active Set Strategy as a Semismooth Newton Method. <i>SIAM J. Optim.</i> 13(3), 2002.</li>
<li>S. Liu, Q. Wang, G. Liu. A Versatile Method of Discrete Convolution and FFT (DC-FFT) for Contact Analyses. <i>Wear</i> 243, 2000.</li>
<li>T. F. Chan. An Optimal Circulant Preconditioner for Toeplitz Systems. <i>SIAM J. Sci. Stat. Comput.</i> 9(4), 1988.</li>
<li>R. H. MacNeal. A Hybrid Method of Component Mode Synthesis. <i>Computers &amp; Structures</i> 1(4), 1971.</li>
<li>S. Rubin. Improved Component-Mode Representation for Structural Dynamic Analysis. <i>AIAA Journal</i> 13(8), 1975.</li>
<li>G. Akrivis, C. Lubich. Fully Implicit, Linearly Implicit and Implicit–Explicit Backward Difference Formulae for Quasi-Linear Parabolic Equations. <i>Numerische Mathematik</i> 131, 2015.</li>
<li>C. Romero et al. Learning Contact Corrections for Handle-Based Subspace Dynamics. <i>ACM Trans. Graph.</i> 40(4), 2021.</li>
</ol>""")]


def main():
    page, regp = ROOT / "week12.html", ROOT / "web_numbers_week12.json"
    if "--check" in sys.argv:
        reg = json.loads(regp.read_text()); assert reg["sha256"] == hashlib.sha256(SRC.read_bytes()).hexdigest(), "data file changed"
        shown = re.findall(r'data-num="(\w+)">([^<]+)<', page.read_text()); bad = 0
        for k, t in shown:
            e = reg["entries"][k]; d = len(t.rstrip("%°").split(".")[1]) if "." in t else 0
            bad += not (e["display"] == t and f'{get(e["path"]):.{d}f}' == t.rstrip("%°"))
        print("numbers on page", len(shown), "mismatch", bad); sys.exit(bool(bad))
    figures()
    sec = body(); old = (ROOT / "data/week12/shell.html").read_text()
    toc = "".join(f'<a class="toc-level-2" href="#{i}">{t}</a>' for i, t, _ in sec)
    art = "".join(f'<section><h2 id="{i}">{t}</h2>{b}</section>' for i, t, b in sec)
    page.write_text(old.replace("@@TOC@@", toc).replace("@@ARTICLE@@", art))
    regp.write_text(json.dumps(dict(source="neuralipc_clean branch hdu/results, commit 44e713e9, results/ablations/r70_final_aligned_hdu.json", method_commit="ae1c41f2",
                                    sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(), entries=REG), ensure_ascii=False, indent=1))


main()
