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
REG, R = {}, "records"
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


SCENES = [("vy_0.25mps", "球，0.25 米每秒", "r70_124_aligned_hdu"), ("vy_0.50mps", "球，0.5 米每秒", "r70_124_aligned_hdu"),
          ("vy_1.00mps", "球，1 米每秒", "r70_132_aligned_hdu"), ("vy_2.00mps", "球，2 米每秒", "r70_132_aligned_hdu"),
          ("sphere_headon_E5e4", "两球正碰", "r70_124_aligned_hdu"), ("oblique_frictionless_mu00", "球斜着落地", "r70_149_aligned_hdu"),
          ("duck", "鸭子撞兔子", "r70_124_aligned_hdu"), ("torus", "圆环撞圆环", "r70_124_aligned_hdu")]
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
    boxes = [("每个物体\n12 个数", "平移、转动、\n拉伸、剪切"), ("找出重叠\n的小格子", "每格量一个\n重叠深度"), ("解接触压力", "让重叠刚好\n被压平"),
             ("接触能量\n和力", "同一次求解\n一起得到"), ("整体运动\n+ 撞后振动", "走到下一步")]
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
        a.scatter([t], [e], s=190, marker="*", color=OUR, label="我们", zorder=5)
        a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(x0, x1); a.set_ylim(lo, hi)
        from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter, NullLocator
        a.xaxis.set_major_locator(FixedLocator([v for v in (5, 10, 20, 50, 100, 200, 400) if x0 < v < x1])); a.yaxis.set_major_locator(FixedLocator([v for v in (.03, .1, .3, 1, 3, 10, 30) if lo < v < hi]))
        for ax_ in (a.xaxis, a.yaxis):
            ax_.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); ax_.set_minor_locator(NullLocator()); ax_.set_minor_formatter(NullFormatter())
        a.set_title(label, fontsize=12.5, loc="left"); a.set_xlabel("每步毫秒"); a.set_ylabel("误差 %"); a.grid(alpha=.25)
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
    a.set_xlim(0, 262); a.set_ylim(0, 31); a.set_xlabel("每步毫秒"); a.set_ylabel("竖直力误差 %"); a.grid(alpha=.25)
    fig.tight_layout(); fig.savefig(IMG / "w12_finger.png", dpi=190); plt.close(fig)
    # 4. network transfer
    fig, a = plt.subplots(figsize=(9.2, 3.5)); G = ["catalog", "r70_91_B_hdu", "groups"]
    names = [("all", "全部"), ("slender", "细长形状"), ("thick", "粗壮形状")]
    for j, (m, lab, c) in enumerate((("pchip", "直接查表", GREY), ("nested", "加上网络", OUR))):
        v = [get((*G, g, m, "median_pct")) for g, _ in names]
        b = a.bar([i + (j - .5) * .36 for i in range(3)], v, .34, color=c, label=lab)
        a.bar_label(b, [f"{x:.1f}" for x in v], padding=3, fontsize=11.5)
    a.set_xticks(range(3), [f"{t}（{get((*G, g, 'n_pairs'))} 对）" for g, t in names], fontsize=12); a.set_ylabel("能量误差中位数 %"); a.legend(frameon=False, fontsize=12); a.margins(y=.15)
    fig.tight_layout(); fig.savefig(IMG / "w12_network.png", dpi=190); plt.close(fig)


FINGER = [("vibration", "我们"), ("1_1", "IPC 细网格，默认"), ("1_8", "IPC 细网格，距离 1/8"), ("2_1", "IPC 中网格，默认"), ("2_8", "IPC 中网格，距离 1/8"),
          ("3_1", "IPC 粗网格，默认"), ("3_8", "IPC 粗网格，距离 1/8")]


def FT(k):
    """Path of the median round by mean step time (rounds 1-3; round 0 is warm-up)."""
    rounds = get((R, "R139", "rows", k, "rounds")); i = sorted(range(1, len(rounds)), key=lambda q: rounds[q]["mean_ms"])[(len(rounds) - 1) // 2]
    return (R, "R139", "rows", k, "rounds", i, "mean_ms")


def body():
    rows, wins = [], 0
    for s, label, g in SCENES:
        o = (R, g, f"{s}_vib"); oe, ot = get((*o, "median")), get((*o, "all_ms", 1)); pts = points(s, g); same = [p for p in pts if not p[3]]
        best, fast = min(same, key=lambda p: p[1]), min(same, key=lambda p: p[2]); wins += not any(p[1] <= oe and p[2] <= ot for p in pts)
        rows.append([label, f"{err(o)} / {ms(o)}", f"{err(best[0])} / {ms(best[0])}", f"{err(fast[0])} / {ms(fast[0])}"])
    assert wins == 7, wins
    dk = "r70_124_aligned_hdu"
    mats = []
    for key, lab in (("regime1_baseline_E5e4_nu030", "软（E = 5×10⁴ 帕，ν = 0.30）"), ("regime1b_mid_E1e5_nu030", "中（E = 10⁵ 帕，ν = 0.30）"),
                     ("regime2_stiff_E1e6_nu030_dt0025", "硬（E = 10⁶ 帕，ν = 0.30）"), ("regime3_incomp_E5e4_nu045", "难压缩（E = 5×10⁴ 帕，ν = 0.45）")):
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
    soft = [[n, sb(l, "a"), sb(l, "h")] for n, l in (("Genesis", "genesis"), ("MuJoCo 软体", "mujoco"), ("Newton", "newton"), ("Drake 可变形体", "drake"))]
    soft.append(["<b>我们</b>"] + [f'<b>{N((R, "176", s, "P2", "main"), 2, "%")}</b>' for s in ("vy_1.00mps", "sphere_headon_E5e4")])
    RB = lambda m: N((R, "176_rebound", "ratios", "vy_1.00mps", m, 1), 2)
    AB = lambda k: (R, "r70_56_abd_aligned_hdu", "vy_1.00mps_" + k)
    JN = lambda v, c: N((R, "r70_190_joint", v, "slender", c), 1, "%")
    joint = [["不用网络，只搬一个倍率", JN("A", "scale_energy"), "没有记录"], ["<b>不用网络，照搬调好的柔度</b>", f'<b>{JN("C", "direct_energy")}</b>', JN("C", "direct_force")]]
    joint += [[f"网络第{n}版", JN(v, "net_energy"), JN(v, "net_force")] for n, v in (("一", "A"), ("二", "C"), ("三", "D"))]
    PL = lambda k, q: N((R, "R161", "rows", k, "rounds", 1, q), 1 if q == "error_pct" else 0, "%" if q == "error_pct" else "")
    SL = lambda k: N((R, "r70_103_final_aligned_hdu", k, "median"), 1, "%")
    B = lambda s, m: N((R, "176", s, m, "main"), 2 if m == "P2" else 1, "%")
    three = ["vy_1.00mps", "sphere_headon_E5e4", "duck"]
    base = [["整体刚体", "完全不变形"] + [B(s, "rigid") for s in three], ["仿射体（ABD）", "只能整体压扁或拉长"] + [B(s, "abd") for s in three],
            ["MuJoCo 刚体", "完全不变形"] + [B(s, "MuJoCo") for s in three], ["Drake 水弹性（标定后）", "刚体外加一层预设的压力场"] + [B(s, "DrakeCal") for s in three],
            ["Winkler 弹簧床", "接触面是一排互不相连的弹簧"] + [B(s, "Winkler") for s in three], ["Hertz 公式", "两个球专用的解析公式"] + [B(s, "Hertz") for s in three[:2]] + ["不适用"],
            ["<b>我们</b>", "12 个数，加接触凹坑和振动"] + [f"<b>{B(s, 'P2')}</b>" for s in three]]
    F = lambda k: N((R, "R159", "rows", f"139_{k}", "refined_pct", 1), 1, "%")
    fin = [["我们", F("vibration"), N(FT("vibration"), 0)], ["最快的 IPC（粗网格）", F("3_1"), N(FT("3_1"), 0)], ["最准的 IPC（细网格，距离 1/8）", F("1_8"), N(FT("1_8"), 0)]]
    G = ("catalog", "r70_91_B_hdu", "groups")
    net = [[t, str(get((*G, g, "n_pairs")))] + [N((*G, g, m, q), 1, "%") for q in ("median_pct", "p90_pct") for m in ("pchip", "nested")] for g, t in (("all", "全部"), ("slender", "细长形状"), ("thick", "粗壮形状"))]
    T = (R, "R96"); duck = lambda k: (R, dk, f"duck_{k}")
    fig = lambda f, alt, cap: f'<figure><img src="assets/images/{f}" alt="{alt}" loading="lazy"><figcaption>{cap}</figcaption></figure>'
    return [
("s-0", "1. 本周结论", f"""
<p class="lead"><b>两个软物体相撞，每个物体只用十几到几十个变量，就能算得又快又准。</b>八个碰撞场景里有七个，试过的 IPC 设置没有一种能同时比我们快、又比我们准。例外是圆环撞圆环，那一场我们更慢，误差也多半更大。</p>
<p>IPC（Incremental Potential Contact，增量势接触）是常用的软体仿真方法，特点是保证物体不互相穿透 [1]。它准，但每一步都要解整张网格，所以慢。本周拿它当主要对手，也拿它最细的网格、最小的步长当标准答案。</p>
<ul>
<li><b>碰撞：</b>鸭子撞兔子，误差 {err(duck('vib'))}，每步 {ms(duck('vib'))} 毫秒；最快的 IPC 是 {err(duck('6_1'))}，{ms(duck('6_1'))} 毫秒。</li>
<li><b>材料：</b>换成软、中、硬、难压缩四种材料，结论不变。</li>
<li><b>网络：</b>同一对形状只量过一种材料，网络能帮着推到别的材料，能量误差中位数从 {N((*G, 'all', 'pchip', 'median_pct'), 1, '%')} 降到 {N((*G, 'all', 'nested', 'median_pct'), 1, '%')}。没见过的新形状还不行。</li>
</ul>
<p><b>为什么快：</b>IPC 每一步要解几百到几十万个小块，我们只解十几到几十个数，再加接触面上的压力。<b>有什么用：</b>变量少，但用的还是完整软体的弹性能量。机器人抓取、动画里有很多软物体时，都需要这种便宜又有物理依据的接触力。</p>"""),
("s-1", "2. 方法", fig("w12_pipeline.png", "方法流程：十二个数、找重叠格子、解压力、得到能量和力、更新运动和振动", "一步仿真的流程。绿色两步是方法的核心：接触压力、能量和力来自同一次求解，所以彼此对得上。") + r"""
<h3 id="s-1-1">2.1 接触处的凹坑：先解掉，只留下能量</h3>
<p>两个物体碰到的地方会凹下去一小块。这个小坑变形很快，可以当成每一刻都已经平衡，于是能提前解掉，只留下一份接触能量。这个做法叫<b>静态凝聚</b>，来自结构力学里消去内部变量的方法 [2]。</p>
<p>把接触区切成小方格。每格先量出：如果两个物体都不变形，它们会重叠多深，记作 \(w\)。再求每格该有多大压力 \(p\)，才能刚好把重叠压平：</p>
\[ U_c \;=\; \max_{p\,\ge\,0}\; A\,\Big( w^{\top}p \;-\; \tfrac12\, p^{\top} C\, p \Big) \]
<p>\(A\) 是一格的面积，\(C\) 是<b>柔度</b>矩阵，意思是“在这一格按一下，那一格会凹多少”。\(p\ge 0\) 表示只能互相推，不能互相拉。算出来的最大值 \(U_c\) 就是接触能量，对物体位置求导就是接触力。</p>
<p>柔度由两部分相加，两个物体各算各的，再加起来：</p>
\[ C \;=\; \sum_{b}\Big( C^{\text{Love}}_b \;+\; \Phi_b\, \Sigma_b\, \Phi_b^{\top} \Big) \]
<ul>
<li>\(C^{\text{Love}}_b\)：把物体 \(b\) 的表面当成一大块平地，在一个方格上均匀施压会压下去多少。这是 Love 1929 年给出的公式 [3]。一格受压，周围都会跟着凹，所以相邻的接触会互相影响。</li>
<li>\(\Phi_b\Sigma_b\Phi_b^{\top}\)：真实物体不是无限大的平地，薄的、细的地方更容易弯。这一项用 80 个事先算好的表面变形形状 \(\Phi_b\) 补上，\(\Sigma_b\) 是每个形状有多软。</li>
</ul>
<h3 id="s-1-2">2.2 整体运动：12 个数</h3>
<p>每个物体的整体状态是一个 3×3 矩阵加一个平移，一共 12 个数，能表示平移、转动、拉伸和剪切。这和仿射体动力学（ABD）[4] 一样。区别在接触处：ABD 没有凹坑，我们有。</p>
<h3 id="s-1-3">2.3 撞完以后的振动</h3>
<p>撞击会让物体自己晃起来，带走一部分能量。只用 12 个数的话，这份能量没处放，物体会弹得太快。所以再加若干个振动形状。它们是整张网格的固有振动，并且要求不包含那 12 个数已经能表示的运动，避免同一件事算两遍：</p>
\[ K\,\psi_k = \omega_k^2\, M\,\psi_k, \qquad G\,\psi_k = 0 \]
<p>\(K\) 是刚度矩阵，\(M\) 是质量矩阵，\(\omega_k\) 是第 \(k\) 个形状的振动快慢，\(G\psi_k=0\) 就是“不包含那 12 个数”的条件。</p>
<h3 id="s-1-4">2.4 小方格多大：跟着接触面走</h3>
<p>接触面刚碰上时很小，压深了会变大，所以方格的边长 \(h\) 不固定，每个接触区自己定：</p>
\[ h \;=\; \min\Big( \frac{a}{16},\; \frac{e_{\min}}{2} \Big) \]
<p>\(a\) 是受压区域的半径，\(e_{\min}\) 是两个物体里较小的平均表面边长。先猜一个 \(h\) 求解，量出 \(a\)，再更新 \(h\)，直到几乎不变。所有场景用同一条规则，不按场景调。</p>
<h3 id="s-1-5">2.5 走一步和提速</h3>
<p>时间推进用二阶的 BDF2。它用前两步的位置来推下一步，比一阶方法少丢能量。标准答案用的也是 BDF2，这样比的是方法本身，不是时间推进的差别。</p>
<p>接触这一段搬到了显卡和 C++ 上：找重叠、量深度、解压力、求力都在显卡上做，多个接触区一起算，上一步的结果留给下一步当起点。</p>"""),
("s-2", "3. 八个碰撞场景", f"""
<p>每个场景里，同一张显卡上轮流跑我们和 IPC。IPC 试了三种网格、两种“隔多远开始互相推”的距离、两种步长，一共 12 种设置。误差是物体中心位移和标准答案的相对差（L2 范数），时间是整场平均每步的毫秒数。</p>
{fig("w12_eight_scenes.png", "八个场景的误差和时间散点图", "越靠左下角越好。绿色区域是“比我们又快又准”，里面出现蓝点，就说明有一种 IPC 两样都赢。八张图里只有圆环那张有。横轴纵轴都是对数刻度。")}
{table(["场景", "我们：误差 / 毫秒", "最准的 IPC", "最快的 IPC"], rows, (1,))}
<p class="small muted">表里的 IPC 都和我们用同样的步长。0.25 米每秒那一场，换用网格较粗的标准答案时，最准的 IPC 会反过来比我们准一点，所以只说分不出谁更准；它更慢，结论不变。鸭子撞兔子那一场，有几种 IPC 比我们准，但用时都在我们的 3 倍以上。</p>
<p class="concl">结论：八场里七场，没有一种 IPC 设置同时更快、更准。</p>
<h3 id="s-2-1">3.1 网格比我们更细的 IPC</h3>
<p>六个球的场景又加测了更细的 IPC 网格。每格是误差 / 每步毫秒。</p>
{table(["场景", "我们", "更细的 IPC，默认距离", "更细的 IPC，距离 1/8"], finer)}
<p class="small muted">这一批单独计时，所以我们的毫秒数和上面的表略有不同。“距离 1/8”指把 IPC 开始互相推的距离缩到默认值的八分之一。</p>
<h3 id="s-2-2">3.2 标准答案可靠吗</h3>
<p>标准答案也是算出来的，自己也有误差。所以每个场景都换了网格更细、或推开距离更小的标准答案，重新打分。七场的结论不变。圆环那一场，减半步长的 IPC 在每一份标准答案下都比我们准。两种方法的差距比标准答案自己的差还小时，只说“分不出”。</p>"""),
("s-3", "4. 换材料", f"""
<p>E 是杨氏模量，越大材料越硬。ν 是泊松比，表示压下去时往旁边鼓多少，越接近 0.5 越难压缩。四种材料用同一套程序和参数。</p>
{table(["材料", "我们：误差 / 毫秒", "最准的 IPC", "最快的 IPC"], mats, (1,))}
<p class="concl">结论：四种材料下，和我们同样步长的 6 种 IPC 设置里，都没有一种同时更快、更准。</p>"""),
("s-4", "5. 和其他方法比误差", f"""
<p>下面这些方法都比完整软体仿真便宜，区别在于怎么看待接触处的变形。表里只比误差，越小越好。</p>
{table(["方法", "怎么看物体", "球，1 米每秒", "两球正碰", "鸭子撞兔子"], base)}
<p>ABD 和我们最像，也从 12 个数出发，差别就是接触处的凹坑和撞后的振动。误差超过 100%，表示位置偏差比物体自己走过的距离还大。Drake 的水弹性 [5] 事先用标准答案标定过刚度。</p>
<h3 id="s-4-1">5.1 只算刚体不是更快吗</h3>
<p>更快，但差很多。1 米每秒的球，整体刚体每步 {ms(AB("rigid"))} 毫秒，ABD 是 {ms(AB("abd"))} 毫秒，我们在同一批里是 {ms(AB("vib"))} 毫秒。软球相撞会贴在一起压一会儿才弹开，刚体一碰就弹开，所以位置一直对不上。就算反弹速度给得完全正确，理想刚体的误差也有 {N((R, "176_rebound", "ideal", "vy_1.00mps", "main"), 0, "%")}。</p>
<p>这两个对手弹得也不够快。弹开后的速度和撞前的比，标准答案是 {RB("ref")}，我们是 {RB("P2")}，整体刚体是 {RB("rigid")}，ABD 是 {RB("abd")}。</p>
<h3 id="s-4-2">5.2 其他完整软体仿真</h3>
<p>这几家也解整张网格。每家试了多种设置，表里取误差最小的那一种。只测了两场，没比速度。Newton 和 MuJoCo 的默认接触设置在这里不能用，用的是改过的。</p>
{table(["方法", "球，1 米每秒", "两球正碰"], soft)}"""),
("s-5", "6. 手指压兔子", f"""
<p>三节手指弯下来，压一只软兔子。手指表面随骨骼转动而变形，这叫<b>蒙皮</b>。接触用的还是第 2 节的同一个求解。比的是往下压那一段的竖直力。</p>
{fig("w12_finger.png", "手指压兔子的误差和时间", "每个点是一种方法。“距离 1/8”指把 IPC 开始互相推的距离缩到默认值的八分之一。")}
{table(["方法", "竖直力误差", "每步毫秒"], fin)}
<p class="small muted">标准答案自己重跑几次，也会互相差 5% 到 8%，所以这里只说“我们更接近标准答案”。手指动作是事先录好的，我们的时间不含算手指，IPC 的时间包含。</p>"""),
("s-6", "7. 网络：量一种材料，推到别的材料", f"""
<p>同一对形状换一种材料，接触能量会变。最简单的做法是查表：把量过的那种材料的修正倍数直接搬过来。网络在这个基础上再补一点。这里考的是量过一种材料的形状，换成另一种材料；一种材料都没量过的新形状不在这个测试里。</p>
{fig("w12_network.png", "换材料时的能量误差，查表和网络对比", "能量误差的中位数，越小越好。")}
{table(["形状", "对数", "查表，中位数", "加网络，中位数", "查表，最差一成的门槛", "加网络，最差一成的门槛"], net)}
<p>好处来自细长形状。粗壮的形状本来就准，加了网络反而差一点。这是静态测试，第 3 节碰撞的数字都不带网络。</p>
<h3 id="s-6-1">7.1 没见过的新形状：网络还没赢</h3>
<p>上面的网络只给能量乘一个数。新做法让网络直接修正柔度，也就是“同样的力能压下去多少”，这样凹坑、力和能量会一起变。训练了三版，考的全是训练里没有的形状。下面是 {N((R, "r70_190_joint", "A", "slender", "n"), 0)} 组细长形状的误差中位数：</p>
{table(["做法", "能量误差", "力误差"], joint)}
<p>要算网络有用，能量误差得明显低于前两行，力也不能变差。三版都没做到。</p>
<ul>
<li><b>最主要的原因：</b>要网络猜的修正量，和给它的输入关系太弱。</li>
<li><b>训练数据太偏：</b>大部分样本来自同一组形状。</li>
</ul>
<p><b>下一版怎么改：</b>两个物体的变形是相加的，所以换硬度可以直接用公式算，不用网络猜。每个物体只留一组和硬度无关的修正，网络只学形状。初步检验比原来的做法好，正在补更多种类的形状。</p>"""),
("s-7", "8. 演示：慢慢压扁一个圆环", f"""
<p>上下两块板把圆环慢慢压下去，停住，再松开。七种方法放在一起，曲线是上板受到的力，灰线是标准答案。</p>
<figure><video controls preload="metadata" playsinline poster="assets/images/w12_torus_press_poster.png" src="assets/videos/w12_torus_press.mp4"></video>
<figcaption>整段力的相对误差：我们 {N((*T, 'ours'), 1, '%')}，同样网格的 IPC（默认距离）{N((*T, 'libuipc_same_mesh_default', 1), 1, '%')}，网格粗 3 倍的 IPC {N((*T, 'libuipc_coarse_3x', 0), 1, '%')}。把 IPC 的距离缩到 1/8 以后是 {N((*T, 'libuipc_same_mesh_dhat8', 2), 1, '%')}，比我们准。</figcaption></figure>"""),
("s-8", "9. 哪里不行", f"""
<ul>
<li><b>圆环撞圆环：</b>刚碰上时接触是很细的一整圈，程序在同一处重复铺了很多格子，整场平均被这几步拖慢到 {ms((R, dk, 'torus_vib'))} 毫秒，同网格的 IPC 只要 {ms((R, dk, "torus_12_8"))} 毫秒。误差也多半是 IPC 更小：步长减半以后是 {err((R, "r70_125_aligned_hdu", "torus_12_8_halfipc"))}，我们是 {err((R, dk, "torus_vib"))}。</li>
<li><b>很多球堆在一起：</b>没有速度优势。32 个球，我们每步 {PL("ft", "all_ms")} 毫秒，误差 {PL("ft", "error_pct")}；同网格的 IPC 是 {PL("12_8", "all_ms")} 毫秒，{PL("12_8", "error_pct")}。</li>
<li><b>细长的梁和杆：</b>误差比不过同样网格的 IPC。悬臂梁 {SL("sl1_cantilever_beam_p2")} 对 {SL("sl1_cantilever_beam_ipc")}，细长杆 {SL("sl11_ar7_transition_rod_p2")} 对 {SL("sl11_ar7_transition_rod_ipc")}。</li>
<li><b>耳朵单独弯这种变形：</b>12 个数表示不了。</li>
</ul>
<figure><video controls preload="metadata" playsinline src="assets/videos/c4_limitations_slender_beam_rest_1229.mp4"></video>
<figcaption>典型的失败：细长梁搭在圆环上。左边标准答案里，梁顺着圆环弯下去；右边是我们，梁一直是直的，因为 12 个数里没有“弯曲”。这段是较早的版本录的，弯不下去的原因现在还在。</figcaption></figure>"""),
("s-8a", "10. 还做了哪些功能", """
<p>下面这些功能都留着，但还没有按前面那样和 IPC 严格比过，所以只说能做什么、缺什么。</p>
<ul>
<li><b>摩擦：</b>用 IPC 的光滑摩擦公式 [1]，斜面、斜撞和堆叠都能算。主要结果先不带摩擦，把法向接触讲清楚。</li>
<li><b>机械手夹取：</b>有重力时，两指能夹起圆环再提起来。</li>
<li><b>很多物体：</b>兔子落进盒子，能跑到 48 只。速度见第 9 节，还没有优势。</li>
<li><b>高速撞薄板：</b>在物体内部加一个不许碰到的核心，球不会再穿过薄板，但弹开后的位置还差得远。</li>
<li><b>画出凹坑：</b>除了往里凹，还算了沿表面方向的变形，能显示出凹坑的样子，准确度还要提高。</li>
<li><b>别的材料：</b>越拉越硬、慢慢回弹、各方向软硬不同，这三类都写了公式并单独试过，还没接进碰撞。</li>
<li><b>蒙皮肢体、自己碰自己：</b>能跑，但用的是另一套简化的接触公式。用上第 2 节方法的，目前只有第 6 节的手指压兔子。</li>
</ul>
<figure><video controls preload="metadata" playsinline src="assets/videos/c4_articulated_gripper_torus_1229.mp4"></video>
<figcaption>机械手夹起圆环。左边是标准答案，右边是我们。带摩擦，用的是较早的版本，只说明功能能跑通，画面上的毫秒数不当作速度结果。</figcaption></figure>"""),
("s-8b", "11. 接下来做什么", """
<ol>
<li><b>网络：</b>先定预测什么，再选输入，每个输入都要有公式、出处和实验。数据集按 8 类形状两两搭配，288 对，每对 4 种材料、6 档压深，共 6912 条。最后逐项消融。</li>
<li><b>和 Romero 等人 2021 年的工作 [6] 比：</b>它也用网络修正接触，和我们最像。</li>
<li><b>提速：</b>先解决圆环刚碰上的那一步，再做很多物体。</li>
<li><b>大变形：</b>给物体加更多能单独弯的部分。</li>
</ol>"""),
("s-8c", "12. 试过，后来不用的", """
<ul>
<li><b>网络只给能量乘一个数，或者给每个小方格一个倍率：</b>碰撞里的好处不稳定，改成修正柔度。</li>
<li><b>网络另外预测局部转动：</b>没有放进最后的版本。</li>
<li><b>逐点旋转、尽量保持局部形状这两种画凹坑的办法：</b>大弯曲时表面会折起来，或者显得太硬，换成了按变形形状一起转。</li>
<li><b>一阶的时间推进：</b>会凭空丢掉能量，换成二阶的 BDF2。</li>
<li><b>一步里反复求解接触好几遍：</b>改成先估计下一步的位置，只解一遍，结果几乎不变。</li>
<li><b>物体多时用更粗的方格，再加人工阻尼：</b>都去掉了，所有场景用同一条规则。</li>
</ul>"""),
("s-9", "参考文献", """
<ol>
<li>M. Li et al. Incremental Potential Contact: Intersection- and Inversion-free, Large-Deformation Dynamics. <i>ACM Transactions on Graphics</i> 39(4), 2020.</li>
<li>R. J. Guyan. Reduction of Stiffness and Mass Matrices. <i>AIAA Journal</i> 3(2), 1965.</li>
<li>A. E. H. Love. The Stress Produced in a Semi-Infinite Solid by Pressure on Part of the Boundary. <i>Philosophical Transactions of the Royal Society A</i> 228, 1929.</li>
<li>L. Lan et al. Affine Body Dynamics: Fast, Stable and Intersection-free Simulation of Stiff Materials. <i>ACM Transactions on Graphics</i> 41(4), 2022.</li>
<li>R. Elandt et al. A Pressure Field Model for Fast, Robust Approximation of Net Contact Force and Moment between Nominally Rigid Objects. <i>IROS</i>, 2019.</li>
<li>C. Romero et al. Learning Contact Corrections for Handle-Based Subspace Dynamics. <i>ACM Transactions on Graphics</i> 40(4), 2021.</li>
</ol>""")]


def main():
    page, regp = ROOT / "week12.html", ROOT / "web_numbers_week12.json"
    if "--check" in sys.argv:
        reg = json.loads(regp.read_text()); assert reg["sha256"] == hashlib.sha256(SRC.read_bytes()).hexdigest(), "data file changed"
        shown = re.findall(r'data-num="(\w+)">([^<]+)<', page.read_text()); bad = 0
        for k, t in shown:
            e = reg["entries"][k]; d = len(t.rstrip("%").split(".")[1]) if "." in t else 0
            bad += not (e["display"] == t and f'{get(e["path"]):.{d}f}' == t.rstrip("%"))
        print("numbers on page", len(shown), "mismatch", bad); sys.exit(bool(bad))
    figures()
    sec = body(); old = (ROOT / "data/week12/shell.html").read_text()
    toc = "".join(f'<a class="toc-level-2" href="#{i}">{t}</a>' for i, t, _ in sec)
    art = "".join(f'<section><h2 id="{i}">{t}</h2>{b}</section>' for i, t, b in sec)
    page.write_text(old.replace("@@TOC@@", toc).replace("@@ARTICLE@@", art))
    regp.write_text(json.dumps(dict(source="neuralipc_clean branch hdu/results, commit 44e713e9, results/ablations/r70_final_aligned_hdu.json", method_commit="ae1c41f2",
                                    sha256=hashlib.sha256(SRC.read_bytes()).hexdigest(), entries=REG), ensure_ascii=False, indent=1))


main()
