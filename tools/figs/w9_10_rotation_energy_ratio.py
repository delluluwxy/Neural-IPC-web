"""Week 9-10 figure: linear vs corotational energy ratio against local rotation, per body.

Input : rotation_ratio.json written by neuralipc_clean main 321e37e (one record per body,
        keys case, body, r_lin, r_corot, rot_deg_max).
Output: one PNG.
usage : python w9_10_rotation_energy_ratio.py <rotation_ratio.json> <out.png>
"""
import json
import sys

import matplotlib
import matplotlib.font_manager

matplotlib.use("Agg")
import matplotlib.pyplot as plt

records = json.load(open(sys.argv[1]))
angle = [r["rot_deg_max"] for r in records]

matplotlib.font_manager.fontManager.addfont("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf")
plt.rcParams.update({"font.size": 15, "font.family": ["DejaVu Sans", "Droid Sans Fallback"]})
fig, ax = plt.subplots(figsize=(8, 5))
ax.scatter(angle, [r["r_lin"] for r in records], s=70, color="#c0392b", label="线弹性")
ax.scatter(angle, [r["r_corot"] for r in records], s=70, color="#2471a3", marker="s",
           label="共旋线弹性")
ax.axhline(1.0, color="gray", lw=1, ls="--")
ax.set_yscale("log")
ax.set_xlabel("物体上局部转角的最大值（度）")
ax.set_ylabel("能量比（与标准答案相比）")
ax.legend(frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(sys.argv[2], dpi=150)
print("wrote", sys.argv[2])
