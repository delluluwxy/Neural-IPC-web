"""生成 Neural-IPC 组会网页（index.html + 每周一页 weekN.html），发布在 GitHub Pages。

读者是课题组同学：懂 IPC，但没亲手跑过这些东西。页面文字来自每周讲稿（Neural-IPC-sandbox docs/drafts/web_<周>.md），
视频卡片、数据表里的数字全部从 NAS 上的结果文件读，缺失或失败的如实写成人话。

    # 默认只演练：打印每项结果的状态、将写哪些文件、压哪些视频，什么都不写
    python tools/build_site.py

    # 真正写文件、压视频
    python tools/build_site.py --execute [--crf 26] [--force-videos]

    # 回归：只把三个 html 写到指定目录（不压视频、不复制图片、不写仓库），用来和改动前逐字节比较
    python tools/build_site.py --html-only --out-dir <目录>

    # 审稿预览：只把 week3_4.html（空笔记快照、只读）和它引用的图片写到 preview/<名>/，视频指向仓库已有的
    python tools/build_site.py --preview preview/meeting
    # 同上，但嵌入一份笔记（笔记仓库 notes/<页>.json 原样）当只读快照，页顶写明快照时间
    python tools/build_site.py --preview preview/<名> --preview-notes <笔记 JSON>

必须用 Neural-IPC 的 genesis 环境跑（要用它自带的 imageio-ffmpeg 二进制和 numpy、markdown）：
    /data/xiaoyingwang/projects/Neural-IPC-sandbox/.conda/genesis/bin/python tools/build_site.py

每个压好的视频超过 10 MB、或页面引用的视频加起来超过 60 MB，就报错停止，不写页面。代码分工见 README.md。
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # 不往本仓库和 Neural-IPC 仓库（加载 configs.py 时）写 __pycache__

from webgen import week1_box as box  # noqa: E402  （必须在 dont_write_bytecode 之后导入）
from webgen.catalog import E0_FIG, HYDRO, HYDRO_MORE, LABEL_VIDEOS  # noqa: E402
from webgen.collect import collect_demos, collect_official_test, genesis_commit  # noqa: E402
from webgen.common import file_size_str  # noqa: E402
from webgen.config import (DEMO_ROOT, IMAGE_DIR, MAX_IMAGE_BYTES, MAX_TOTAL_VIDEO_BYTES,  # noqa: E402
                           MAX_VIDEO_BYTES, OUT_ROOT, PROJECT, VIDEO_DIR)
from webgen.draft_md import NOTION_IMAGES, NOTION_VIDEOS  # noqa: E402
from webgen.media import encode_video, get_ffmpeg_exe, merge_video_jobs, plan_videos  # noqa: E402
from webgen.annotate import inject_before_scripts, with_page_version  # noqa: E402
from webgen.pages import build_pages  # noqa: E402
from webgen.week2_hydro import collect_hydro_sweeps  # noqa: E402

SHORT_SIDE = 420                 # 配图最短边的显示像素（用户 2026-10-22：最短边固定，图里文字约与正文同大）
FIXED_SIZE_WEEKS = ("week2", "week3_4", "week5", "week7_8", "week9_10", "week9_11")    # 按最短边定配图尺寸的周（size_media）
# 复制图片时统一留白的周：本周页面引用的图复制成 <前缀><原名> 的副本、在副本上跑 sandbox fig_margin.trim_and_pad
# （裁到内容 + 四边 3% × 内容最短边）；NAS 原图不动，也不和别的页共用的同名 asset 撞（主会话 10-22 定）
TRIM_WEEKS = {"week3_4": "w34_", "week5": "w5t_"}
TRIM_SRC = {}                    # 留白副本的 asset 文件名 → NAS 源文件（size_media 登记，复制时用）


def fig_margin():
    """sandbox 的统一留白模块 tools/figs/fig_margin.py（只 import，不复制逻辑）。"""
    sys.path.insert(0, str(PROJECT / "tools" / "figs"))
    import fig_margin as fm
    return fm


def image_size(path, trimmed=False):
    """图片的 (宽, 高)；trimmed 时给 fig_margin.trim_and_pad 之后的尺寸（只在内存里算，不写文件）。"""
    from PIL import Image
    import numpy as np
    with Image.open(path) as im:
        if not trimmed:
            return im.size
        rgb = np.asarray(im.convert("RGB"))
    fm = fig_margin()
    t, b, l, r = fm.content_box(rgb, tuple(int(v) for v in rgb[0, 0]))
    pad = round(fm.MARGIN_FRAC * min(b - t, r - l))
    return r - l + 2 * pad, b - t + 2 * pad


def video_size(path):
    """视频的 (宽, 高)：imageio-ffmpeg read_frames 产出的第一项是元数据（不解码画面）。"""
    import imageio_ffmpeg
    gen = imageio_ffmpeg.read_frames(str(path))
    meta = next(gen)
    gen.close()
    return tuple(meta["size"])


def media_file(src):
    """页面里的相对路径 assets/… → 磁盘文件：讲稿 NAS 图（NOTION_IMAGES）按文件名取源文件——本次 build 才会把它复制进
    assets/，assets/ 里现有的可能还是上一版；其余取本仓库 assets/ 下的。都找不到就停止，不猜尺寸。"""
    p = IMAGE_DIR.parent.parent / src
    hit = [q for q in NOTION_IMAGES if q.name == p.name]
    if len(hit) == 1:
        return hit[0]
    vhit = [r["video_src"] for r in NOTION_VIDEOS if f"{r['key']}.mp4" == p.name]   # 讲稿 NAS 视频（可能还没压缩）
    if len(vhit) == 1:
        return vhit[0]
    if p.exists():
        return p
    raise SystemExit(f"[build_site] 定配图尺寸时找不到 {src}（assets/ 里没有，讲稿 NAS 图里也没有），停止")


def trim_copies(html, prefix):
    """TRIM_WEEKS 的页：每个 <img src="assets/images/X"> 改指向留白副本 assets/images/<prefix>X，源文件登记进 TRIM_SRC
    （复制时 trim_and_pad）。在 size_media 之前调用，尺寸按留白后的副本算。"""
    def swap(m):
        name = m.group(2)
        if name.startswith(prefix):
            return m.group(0)  # 新稿直接引用已经统一留白的正式图片
        TRIM_SRC[prefix + name] = media_file(f"assets/images/{name}")
        return f'{m.group(1)}assets/images/{prefix}{name}"'
    return re.sub(r'(<img\b[^>]*?\bsrc=")assets/images/([^"]+)"', swap, html)


# 每张图 / 视频里的子图数（用户 10-23：一个子图给一个固定面积；读图核过，见 sandbox docs/drafts/week2_web_captions.md
# 交接笔记里的表）；没列的按 1。键是去掉 w34_ / w3i_ / w5t_ 前缀的文件名。
SUBFIGS = {
    # week2
    "nipc_scene_K1.png": 2, "nipc_scene_K2.png": 2, "nipc_scene_K3.png": 2,
    "nipc_training_samples_K1.png": 2, "nipc_training_samples_K2.png": 2, "nipc_training_samples_K3.png": 2,
    "e0_press.mp4": 2, "e0_scene_L1.2.png": 2, "e1_press_R2.mp4": 2, "e0_label_convergence.png": 2,
    "core_1.1_b.png": 2, "core_1.2_e.png": 2, "core_2.1_l.png": 3, "core_3.3_u.png": 2, "core_3.3_v.png": 3, "core_w34_3.4_c.png": 2,   # 核心式配图，同 concept_figs.N_SUB
    # week3_4
    "fig01_collision_energy.png": 2, "fig02_two_soft_equals_rigid_flat.png": 2, "fig04_mdr_springs.png": 2,
    "WikipediabilderKap_4.jpg": 2, "s31_indenters_scene.png": 4, "s31_indenters_pressed.png": 4,
    "s32_two_soft_caps_scene.png": 2, "s32_two_soft_caps_pressed.png": 2, "s33_soft_indenter_scene.png": 4,
    "s33_soft_indenter_pressed.png": 4, "femref_capblock_pressed.png": 2, "label_one_run_scene.png": 2,
    "tilt_pair4_scene.png": 2, "tilt_single02_scene.png": 2, "t6b_squeezed_pressed.png": 2,
    "fig08a_deadlock_three_cases.png": 4, "t6p_pair4_scene.png": 2, "t6p_single02_scene.png": 2,
    "s4_2_t5_tables.png": 3, "fig12_hydropp_15_objects.png": 2, "fig13_single_region.png": 2,
    "s5_2_scene_spheres.png": 2, "e0_rigid_ball_flat_press.mp4": 2,
    "t5_flat_overview.png": 2, "t5_ring_top_overview.png": 2, "t5_ring_inner_overview.png": 2,
    "t5_wave_crest_overview.png": 2, "t5_wave_trough_overview.png": 2, "t5_ring_inner_R6_overview.png": 2,
    "t5_ring_inner_R45_overview.png": 2, "t5_footprint_flat_vs_ring.png": 2, "fig10a_ellipse_vs_circle.png": 2,
    "fig11a_similarity.png": 2, "e0e1_same_depth_ratio.png": 2, "fig09_network_diagram.png": 2,
    # week3_4 组会精简版新图（同 concept_figs.N_SUB）
    "meeting_02_thin_vs_thick.png": 2, "meeting_03_tilt.png": 2, "meeting_07_new_arch.png": 2, "meeting_09_arch_v1.png": 2,   # meeting_05 / 06 三栏讲同一件事，按 1 个
    "meeting_10_ring_ellipse.png": 2, "meeting_11_thin_layer_section.png": 2, "meeting_12_soft_vs_rigid_cap.png": 2,
    "meeting_13_merge_steps.png": 2, "meeting_15_memorize.png": 2, "meeting_16_new_arch.png": 2,   # meeting_14 三栏同一件事，按 1 个
    "meeting_17_input_example.png": 2, "meeting_18_network_neurons.png": 2, "meeting_19_huanyu_pipeline.png": 2,
    "meeting_20_huanyu_network.png": 2, "meeting_21_huanyu_example.png": 2,
    # week5（同 sandbox tools/figs/week5/{concept_figs,data_figs}.py 的子图数）
    "w5_spring_series.png": 2, "w5_global_term.png": 3, "w5_hydro_min_pressure.png": 3, "w5_cell_energy_max.png": 2,
    "w5_gap_w.png": 2, "w5_winkler_layer.png": 2, "w5_dataset_configs.png": 8, "w5_error_bars.png": 2,
    "w5_dragon_thin.png": 2,
    "bunny_modal_h032.png": 2,   # 左兔头、右兔背两幅（读图核过，11-11）；生成于 modes_v4，不在 concept_figs / data_figs 里
    "w5_impact_powerlaw.png": 1,   # 单幅（同 data_figs.py:439 的 n_sub=1；显式写 1 只为登记，与默认值相同）
    # week5 边角小节：sandbox tools/figs/edge_case_figs.py @ c9370be5 出的三联图（压入前 / 静止 3 栏；比值表横宽同按 3 栏），
    # NAS edge_cases_1112/web_figs_1112/，主会话 11-12 定按三栏宽显示
    "E1_orh2_007_S3_1_before.png": 3, "E1_orh2_007_S3_2_rest.png": 3, "E1_orh2_007_S3_3_ratio.png": 3,
    "E2_orh2_010_S3_1_before.png": 3, "E2_orh2_010_S3_2_rest.png": 3, "E2_orh2_010_S3_3_ratio.png": 3,
    "ear_n_S2_1_before.png": 3, "ear_n_S2_2_rest.png": 3, "ear_n_S2_3_ratio.png": 3,
    "ear_o_S3_1_before.png": 3, "ear_o_S3_2_rest.png": 3, "ear_o_S3_3_ratio.png": 3,
    "G5_ore4_004_S3_1_before.png": 3, "G5_ore4_004_S3_2_rest.png": 3, "G5_ore4_004_S3_3_ratio.png": 3,
    "G6_1_junc_n_S3_1_before.png": 3, "G6_1_junc_n_S3_2_rest.png": 3, "G6_1_junc_n_S3_3_ratio.png": 3,
    "G6_1o_junc_o_S1_1_before.png": 3, "G6_1o_junc_o_S1_2_rest.png": 3, "G6_1o_junc_o_S1_3_ratio.png": 3,
    "head_n_S16_1_before.png": 3, "head_n_S16_2_rest.png": 3, "head_n_S16_3_ratio.png": 3,
    "head_n_S2_rot45_1_before.png": 3, "head_n_S2_rot45_2_rest.png": 3, "head_n_S2_rot45_3_ratio.png": 3,
    "head_n_S3_1_before.png": 3, "head_n_S3_2_rest.png": 3, "head_n_S3_3_ratio.png": 3,
    "head_n_S5_1_before.png": 3, "head_n_S5_2_rest.png": 3, "head_n_S5_3_ratio.png": 3,
    "M1_back_n_Bx1e3_S3_1_before.png": 3, "M1_back_n_Bx1e3_S3_2_rest.png": 3, "M1_back_n_Bx1e3_S3_3_ratio.png": 3,
    "tilt_press_1112_head_nt30_loc_1_before.png": 3, "tilt_press_1112_head_nt30_loc_2_rest.png": 3,
    "tilt_press_1112_head_nt30_loc_3_ratio.png": 3,
    "F2_pipeline.png": 4,
    "F8_skel_vs_hydro.png": 3,
    "F7_ratio_intervals.png": 3,   # 用户 week5.md 的 F2 两条 pipeline 框图（宽图）
    # 11-12 20:3x：两物体类补出的样图（edge_case_figs，sandbox 命令 F20–F26），同为三联宽
    "K27a_bb_saddle1_S3_1_before.png": 3, "K27a_bb_saddle1_S3_2_rest.png": 3, "K27a_bb_saddle1_S3_3_ratio.png": 3,
    "or_013_S3_h600_1_before.png": 3, "or_013_S3_h600_2_rest.png": 3, "or_013_S3_h600_3_ratio.png": 3,
    "or_023_S3_1_before.png": 3, "or_023_S3_2_rest.png": 3, "or_023_S3_3_ratio.png": 3,
    "ore4_007_S3_h600_1_before.png": 3, "ore4_007_S3_h600_2_rest.png": 3, "ore4_007_S3_h600_3_ratio.png": 3,
    "CS_shell_S19_1_before.png": 3, "CS_shell_S19_2_rest.png": 3, "CS_shell_S19_3_ratio.png": 3,
    "or_029_S3_1_before.png": 3, "or_029_S3_2_rest.png": 3, "or_029_S3_3_ratio.png": 3,
    "back_n_S1_1_before.png": 3, "back_n_S1_2_rest.png": 3, "back_n_S1_3_ratio.png": 3,
    # week7 变形图（sandbox tools/figs/meeting_week5_6_1119/deform_figs_1119.py：整体 + 接触处放大两幅）
    "d1_512_deform.png": 2, "d1_32_deform.png": 2, "w7_d1_8_L_deform.png": 2, "w7_d1_8_H_deform.png": 2,
    "w7_d1_6_deform.png": 2, "w7_d1_16_base_deform.png": 2, "w7_d1_16_bunny_soft_deform.png": 2,
    "w7_d1_16_bunny_hard_deform.png": 2, "w7_ear_soft_deform.png": 2, "w7_ear_hard_deform.png": 2,
    "below_zoom_HL.png": 2,   # 1/8 两支接触区仰视放大，左 H 右 L（sandbox label_branch_1119/figs）
    "W6c_sphere_exact.png": 1,   # 单幅（同 sandbox tools/figs/web_week6_1119/figs_web_week6.py；1 为默认值，只登记）
}
AREA_BAND = (0.67, 1.5)   # 按最短边定出的面积在目标面积的这个倍数范围内，就仍按最短边


# week5、week7 带字的图各自的显示宽度（px，920 px 正文栏里）：由出图 agent 按「图内最小字 15–18 px、显示高 ≤ 500 px」
# 逐张实测给出（用户 11-23「我要的是里面的字跟正文的字差不多大」「不是让你图也等比例放大的」；表见 sandbox
# docs/drafts/web_fig_font_audit_1122.md）。没登记的图按最短边规则 display_width。
DISPLAY_W = {   # 宽度取自出图 agent 表（sandbox c155bbb5「11-23 05:xx『图太大』重画后的显示尺寸表」，视口 1440 正文栏 810 px）
    "w5t_W1a_precompute.png": 420, "w5t_W1b_skeleton.png": 420, "w5t_W1c_gt.png": 420,
    "w5t_F1_energy_split.png": 555, "w5t_W4_17cases.png": 568,
    "w7_W1_setup_3panel.png": 577, "w7_W5_deep8_bars.png": 420,
    "w78_skel_ratio_depth.png": 555, "w78_envelope.png": 555, "w78_dataset_gallery.png": 555,
}
DISPLAY_W_PAT = [(re.compile(r"^w7_deep_.+_web2\.png$"), 541), (re.compile(r"^w7_deep_.+_sec\.png$"), 420),
                 (re.compile(r"^w78_fig\d+\.png$"), 555)]   # week7_8 新图：都按 8.12 in 画布、显示 555 px 出图（save() 断言字 15–18 px）
PAIR_MAX_PX = 440   # 上下排时每张最宽 440 px（出图 agent：再宽图内字超过 18 px）
PAIR_IMG = re.compile(r"^w5t_.+_(?:1_before|2_rest)\.png$")   # week5 每例的压入前 / 静止后：并排各占半栏，不放大到超过原图宽


def media_style_width(name, w, h):
    """行内 style 的宽度部分：并排图 = 占满所在半栏但不超过原图像素宽；登记了的图 = 登记宽；其余 = display_width。"""
    if PAIR_IMG.match(name):
        return f"width:100%;max-width:min(100%,{min(w, PAIR_MAX_PX)}px)"
    dw = DISPLAY_W.get(name) or next((v for pat, v in DISPLAY_W_PAT if pat.match(name)), None)
    if dw:
        return f"width:{dw}px;max-width:100%"
    return f"width:{display_width(name, w, h)}px;max-width:100%"


def display_width(name, w, h):
    """显示宽度（px）：子图数 n（SUBFIGS），目标面积 = n × SHORT_SIDE²。先按最短边 = SHORT_SIDE 算，面积与目标之比在
    AREA_BAND 内就用它；超出（长宽比特殊）就按目标面积等比缩放。登记了宽度（DISPLAY_W）和并排（PAIR_IMG）的图不走这里。"""
    n = SUBFIGS.get(re.sub(r"^w(?:34|3i|5t)_", "", name), 1)
    s = SHORT_SIDE / min(w, h)
    target = n * SHORT_SIDE ** 2
    if not AREA_BAND[0] <= (w * s) * (h * s) / target <= AREA_BAND[1]:
        s = (target / (w * h)) ** 0.5
    return round(w * s)


def size_media(html):
    """配图按最短边定尺寸：每个 <img src="assets/images/…"> / <video src="assets/videos/…"> 加行内样式，
    显示宽度 = SHORT_SIDE × 宽 / min(宽, 高)（宽 ≤ 高时宽 = SHORT_SIDE，否则高 = SHORT_SIDE），再加 max-width: 100%、
    height: auto，窄屏按比例缩小、不出横向滚动；图片还加原图像素 width / height 属性，让浏览器加载前就按比例占位。同一行并排的图（draft_md 产出的 <div class="grid"><figure>…）
    改成按各自宽度换行的 flex 行，免得被网格列宽压小；<figure> 的外边距改成上下 12px、左右 0。
    只读文件头取尺寸，不改图片和视频。"""
    def add_style(m):
        name = m.group(2).rsplit("/", 1)[-1]
        if name in TRIM_SRC:
            w, h = image_size(TRIM_SRC[name], trimmed=True)
        else:
            p = media_file(m.group(2))
            w, h = video_size(p) if p.suffix.lower() == ".mp4" else image_size(p)
        # 图片另写原图像素 width/height：浏览器据此在加载前按比例留出高度，懒加载的图加载完不会把下面的内容推走
        dims = f' width="{w}" height="{h}"' if m.group(1).startswith("<img") else ""
        return m.group(1) + dims + f' style="{media_style_width(name, w, h)};height:auto"'
    html = re.sub(r'(<(?:img|video)\b[^>]*?\bsrc="(assets/(?:images|videos)/[^"]+)")', add_style, html)
    html = html.replace('<div class="grid"><figure>', '<div style="display:flex;flex-wrap:wrap;gap:0 18px"><figure>')
    return html.replace("<figure>", '<figure style="margin:12px 0">')   # 去掉浏览器默认的左右 40px，宽图少被压缩


STATE_LABEL = {"ok": "完成", "failed": "失败", "not_run": "尚未运行", "unfinished": "未结束", "stale": "旧配置的结果，重跑中",
               "rejected": "被拒绝（预期内）"}


def parse_args():
    """命令行参数；--html-only 必须配 --out-dir，且不能和 --execute 同用。"""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--execute", action="store_true", help="真正写文件、压视频（默认只打印计划）")
    ap.add_argument("--crf", type=int, default=26, help="libx264 CRF（默认 26；数字越大文件越小）")
    ap.add_argument("--force-videos", action="store_true", help="忽略 encode_manifest.json，全部重新压缩")
    ap.add_argument("--variant", choices=sorted(box.VARIANTS), default="stiffball",
                    help="盒子实验主结果用哪一套（VARIANTS；run_sweep_queue.sh 的 TAG）")
    ap.add_argument("--html-only", action="store_true",
                    help="回归用：只把 html 写到 --out-dir，不压视频、不复制图片、不写仓库")
    ap.add_argument("--out-dir", type=Path, help="--html-only 的输出目录")
    ap.add_argument("--preview", type=Path, metavar="DIR",
                    help="审稿预览：只把 week3_4.html 和它引用的图片写到 DIR（如 preview/meeting），见 write_preview")
    ap.add_argument("--preview-notes", type=Path, metavar="JSON",
                    help="配 --preview：把这份笔记（笔记仓库 notes/<页>.json 原样）当只读快照嵌进预览页，代替空快照；"
                         "页顶加一句快照时间（取 saved，太平洋时间）。标注层只读、不读写本机存储、不同步")
    ap.add_argument("--pages", default="",
                    help="逗号分隔的页面名（如 week7,index）：只写这些页，只压 / 复制它们引用的视频图片；默认全部")
    ap.add_argument("--mode", choices=["publish", "review"], default="publish",
                    help="publish（默认）：推送版，正文和出处里不出现路径、文件名、代码名、文件:行号、commit；"
                         "review：审阅版，把 web_<周>_evidence.md 里的依据嵌到同 key 的标记处，只配 --html-only 写到 NAS，不推送")
    args = ap.parse_args()
    if args.mode == "review" and not args.html_only:
        ap.error("--mode review 只能配 --html-only --out-dir（审阅版不进仓库、不推送）")
    if args.preview_notes and not args.preview:
        ap.error("--preview-notes 只能和 --preview 同用")
    if args.html_only and (args.execute or args.out_dir is None):
        ap.error("--html-only 必须配 --out-dir，且不能和 --execute 同用")
    if args.preview and (args.execute or args.html_only):
        ap.error("--preview 不能和 --execute / --html-only 同用")
    return args


PREVIEW_PAGE = "week3_4.html"
# 预览页嵌的空快照（照 preview/latest）：笔记层见到 NIPC_SNAPSHOT 就只读、从不同步（annotate.py SNAP），不碰线上笔记
PREVIEW_SNAPSHOT = {"format": "nipc-notes", "version": 1, "page": PREVIEW_PAGE, "path": "/Neural-IPC-web/week3_4.html",
                    "colWidth": 920, "strokes": [], "tombstones": {}}


def snapshot_banner(notes):
    """预览页页顶那一句：笔记快照的保存时间（notes["saved"]，UTC ISO）换成太平洋时间 月-日 hh:mm。"""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = datetime.fromisoformat(notes["saved"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/Los_Angeles"))
    return f"<p>这里的笔记是 {t:%m-%d %H:%M}（太平洋时间）的只读快照，之后在正式页画的笔记不会出现在这里。</p>"


def write_preview(out_dir, pages, ijobs, notes=None):
    """--preview：线上笔记迁移完成前给审稿用的预览，只写 out_dir（仓库里两层深，如 preview/meeting/），不写仓库根的
    html / assets：
    - 页面只取 week3_4.html：第一个 <script> 前嵌 NIPC_SNAPSHOT（只读、不同步）——默认空快照；给了 notes（笔记仓库的
      notes/<页>.json 原样）就嵌这份，笔画由标注层按锚点落到新内容上，并在页顶 .lead 开头加一句快照时间（snapshot_banner）；
    - 导航 index / week1 / week2 改指 ../../；
    - 页面引用的图片复制进 out_dir/assets/images/（留白副本照常 trim_and_pad，同 execute）；
    - 视频不压缩，改指仓库已有的 ../../assets/videos/<名>；仓库里没有就停止。"""
    page = next(p for p in pages if p.name == PREVIEW_PAGE)
    if notes is None:
        snap = json.dumps(PREVIEW_SNAPSHOT, ensure_ascii=False, separators=(",", ":"))
        html = pages[page]
    else:   # 转义同 repair_notes_positions.write_snapshot_page
        snap = json.dumps(notes, ensure_ascii=False).replace("</", "<\\/")
        html, k = re.subn(r'<div class="lead">', lambda m: m.group(0) + snapshot_banner(notes), pages[page], count=1)
        assert k == 1, "页面里没有 <div class=\"lead\">：快照时间那句没地方放"
    html = inject_before_scripts(html, "<script>window.NIPC_SNAPSHOT = " + snap + ";</script>\n")
    html = re.sub(r'href="((?:index|week1|week2)\.html)"', r'href="../../\1"', html)

    def video(m):
        if not (VIDEO_DIR / m.group(2)).is_file():
            raise SystemExit(f"[build_site] 预览页引用的视频 {m.group(2)} 不在 {VIDEO_DIR}，停止（预览不压视频）")
        return f'{m.group(1)}../../assets/videos/{m.group(2)}"'
    html = re.sub(r'(<video\b[^>]*?\bsrc=")assets/videos/([^"]+)"', video, html)
    img_dir = out_dir / "assets" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    for j in ijobs:
        if j["size"] > MAX_IMAGE_BYTES:
            raise SystemExit(f"[build_site] 图片 {j['src']} 超过 {file_size_str(MAX_IMAGE_BYTES)}，停止。")
        dst = img_dir / j["dst"].name
        shutil.copy2(j["src"], dst)
        if j.get("trim"):
            fig_margin().trim_and_pad(dst)
    (out_dir / PREVIEW_PAGE).write_text(html, encoding="utf-8")
    print(f"[build_site] 预览：写入 {out_dir / PREVIEW_PAGE}，图片 {len(ijobs)} 张 -> {img_dir}")


def collect_all(args):
    """收集页面要用的全部记录并排好视频 / 图片任务。返回 dict：demos、tests、hydro、hydro_more、gsweeps、cfg、
    videos（盒子每档视频）、hy（hydro 扫描）、vjobs、manifest、ijobs、commit、unlisted。"""
    box.set_variant(args.variant)
    demos, tests, unlisted = collect_demos()
    cfg, gsweeps = box.collect_sweeps()
    hydro = collect_official_test(HYDRO["key"], HYDRO["nodeid"], HYDRO["title"], "")
    hydro_more = [collect_official_test(key, nodeid, title, "") for key, nodeid, title, _ in HYDRO_MORE]
    all_demos = demos + tests + [hydro] + hydro_more
    videos = box.gen_level_videos(gsweeps)   # 盒子扫描每档自己的视频（和 demo 视频一起压缩、一起上传）
    bypass = [x for x in (box.bypass_video_record(r["level"]) for r in box.rows_of(gsweeps, "init_penetration")) if x]
    hy = collect_hydro_sweeps(cfg)   # Genesis hydro 参数扫描（week2 [[HYDRO_SWEEP]]）
    vjobs, manifest = plan_videos(all_demos + list(videos.values()) + bypass + [dict(v) for v in LABEL_VIDEOS.values()]
                                  + list(hy["videos"].values()) + hy["official"], args.crf, args.force_videos)
    ijobs = [{"src": src, "dst": IMAGE_DIR / name, "size": src.stat().st_size}
             for src, name in filter(None, (box.init_frame_image(r["level"])
                                            for r in box.rows_of(gsweeps, "init_penetration")))]
    ijobs += [{"src": OUT_ROOT / "figs" / name, "dst": IMAGE_DIR / name, "size": (OUT_ROOT / "figs" / name).stat().st_size}
              for name in (E0_FIG,)]
    return {"demos": demos, "tests": tests, "hydro": hydro, "hydro_more": hydro_more, "all_demos": all_demos,
            "gsweeps": gsweeps, "cfg": cfg, "videos": videos, "hy": hy, "vjobs": vjobs, "manifest": manifest,
            "ijobs": ijobs, "commit": genesis_commit(), "unlisted": unlisted}


def print_plan(args, c, pages, vjobs, ijobs):
    """演练输出：每项结果的状态、将写的页面、要压 / 跳过的视频、要复制的图片。"""
    mode = "EXECUTE" if args.execute else "DRY-RUN（只演练，不写任何文件；加 --execute 才真正写）"
    print(f"[build_site] 模式：{mode}")
    print(f"[build_site] demo 结果：{DEMO_ROOT}")
    for r in c["all_demos"]:
        extra = "" if r["state"] == "ok" else f"  {r['reason']}"
        vid = f"  视频: {r['video_src']}" if r["video_src"] else (f"  {r['video_note']}" if r["video_note"] else "")
        print(f"  - {r['key']:<32} {STATE_LABEL[r['state']]}{extra}{vid}")
    print(f"[build_site] 盒子实验这一套：{box.GEN_TAG}（{box.VARIANTS[box.GEN_TAG]['label']}），每档视频：{box.GEN_VIDEO_ROOT}"
          f"（Neural-IPC commit {c['commit']}）")
    for (sw, lv), r in c["videos"].items():
        print(f"  - {sw}/{lv:<14} " + (f"视频: {r['video_src']}  {r['line']}" if r["video_src"] else r["video_note"]))
    hy = c["hy"]
    print(f"[build_site] hydro 扫描（week2）：{c['cfg'].HYDRO_OUT_ROOT}")
    for sw, rows in hy["sweeps"].items():
        print(f"  - {sw:<14} " + "，".join(f"{r['level']}:{STATE_LABEL[r['state']]}" for r in rows))
    for (sw, lv), r in hy["videos"].items():
        print(f"  - 视频 {sw}/{lv:<14} " + (str(r["video_src"]) if r["video_src"] else r["video_note"]))
    for r in hy["official"]:
        print(f"  - 官方 {r['sweep']}/{r['level']:<8} {STATE_LABEL[r['state']]}  "
              + (str(r["video_src"]) if r["video_src"] else (r["video_note"] or "")))
    print(f"[build_site] 扫描结果：{box.GEN_SWEEP_ROOT}")
    for s in c["gsweeps"]:
        states = {}
        for r in s["rows"]:
            states[r["state"]] = states.get(r["state"], 0) + 1
        print(f"  - {s['name']:<18} 共 {len(s['rows'])} 档：" + "，".join(f"{STATE_LABEL[k]} {v}" for k, v in states.items()))
        for r in s["rows"]:
            if r["state"] in ("failed", "unfinished"):
                print(f"      {r['level']}: {r['reason']}")
    print("[build_site] 将写页面：")
    for p, text in pages.items():
        print(f"  - {p}（{len(text.encode('utf-8')) / 1024:.1f} KB）")
    print(f"[build_site] 视频（H.264 / 720p / crf {args.crf} / +faststart；单个上限 {file_size_str(MAX_VIDEO_BYTES)}，"
          f"合计上限 {file_size_str(MAX_TOTAL_VIDEO_BYTES)}）：")
    if not vjobs:
        print("  - 无")
    for j in vjobs:
        act = "压缩" if j["action"] == "encode" else "跳过（encode_manifest.json 记录的源文件和 crf 都没变）"
        print(f"  - {act}：{j['src']}（{file_size_str(j['src_size'])}）-> {j['dst']}")
    print("[build_site] 图片（原样复制）：")
    if not ijobs:
        print("  - 无")
    for j in ijobs:
        print(f"  - {j['src']}（{file_size_str(j['size'])}）-> {j['dst']}")
    referenced = {j["dst"].name for j in vjobs}
    if VIDEO_DIR.is_dir():
        stale = sorted(p.name for p in VIDEO_DIR.glob("*.mp4") if p.name not in referenced)
        if stale:
            print(f"[build_site] 注意：assets/videos/ 里有页面不再引用的视频（本脚本不删除）：{stale}")


def execute(args, pages, vjobs, ijobs, manifest):
    """真正执行：先检查体积、压视频、复制图片，全部成功后再写页面；最后打印发布时要一起上传的附属文件。"""
    for j in ijobs:
        if j["size"] > MAX_IMAGE_BYTES:
            raise SystemExit(f"[build_site] 图片 {j['src']} 有 {file_size_str(j['size'])}，超过 "
                             f"{file_size_str(MAX_IMAGE_BYTES)}，停止。")

    def check_total():
        """页面引用的视频合计体积；超过上限就停止（页面不写）。"""
        total = sum(j["dst"].stat().st_size for j in vjobs if j["dst"].is_file())
        if total > MAX_TOTAL_VIDEO_BYTES:
            raise SystemExit(f"[build_site] 页面引用的视频合计 {file_size_str(total)}，超过上限 "
                             f"{file_size_str(MAX_TOTAL_VIDEO_BYTES)}，停止（页面没有写）。请提高 --crf 或和用户商量删减。")
        return total

    for j in vjobs:  # 跳过的也核对一次体积
        if j["action"] == "skip" and j["dst"].stat().st_size > MAX_VIDEO_BYTES:
            raise SystemExit(f"[build_site] {j['dst']} 有 {file_size_str(j['dst'].stat().st_size)}，"
                             f"超过单个上限，停止。加 --force-videos 并提高 --crf 重压。")
    todo = [j for j in vjobs if j["action"] == "encode"]
    if todo:
        exe = get_ffmpeg_exe()
        print(f"[build_site] ffmpeg：{exe}")
        for j in todo:
            encode_video(exe, j, args.crf, manifest)
            check_total()
    total = check_total()
    if ijobs:
        IMAGE_DIR.mkdir(parents=True, exist_ok=True)
        for j in ijobs:
            shutil.copy2(j["src"], j["dst"])
            if j.get("trim"):
                fig_margin().trim_and_pad(j["dst"])
            print(f"[build_site] 复制{'并统一留白' if j.get('trim') else ''} {j['src']} -> {j['dst']}")
    for p, text in pages.items():
        p.write_text(text, encoding="utf-8")
        print(f"[build_site] 写入 {p}")
    print(f"[build_site] 完成。页面引用的视频共 {len(vjobs)} 个，合计 {file_size_str(total)}。")
    files = {f"assets/videos/{j['dst'].name}": str(j["dst"]) for j in vjobs}
    files.update({f"assets/images/{j['dst'].name}": str(j["dst"]) for j in ijobs})
    print("[build_site] 页面引用的附属文件（published path -> 本地文件）：")
    print(json.dumps(files, indent=1, ensure_ascii=False) if files else "  - 无")


def main():
    """收集 → 生成页面 → 只保留页面真正引用的视频 / 图片 → 按模式写出（回归 / 演练 / 正式）。"""
    args = parse_args()
    from webgen import drafts as _drafts   # noqa: E402
    _drafts.MODE = args.mode
    c = collect_all(args)
    if c["unlisted"]:
        print(f"[build_site] 注意：NAS 上这些 demo 目录不在 DEMOS / OFFICIAL_TESTS 清单里，不上页面：{c['unlisted']}")
    pages = build_pages(c["demos"], c["tests"], c["hydro"], c["hydro_more"], c["gsweeps"], c["hy"])
    for p in pages:
        if p.stem in TRIM_WEEKS:
            pages[p] = trim_copies(pages[p], TRIM_WEEKS[p.stem])
        if p.stem in FIXED_SIZE_WEEKS:
            pages[p] = size_media(pages[p])   # 标题编号与目录在 html_parts.page 里做（outline）
        if p.stem in ("week5", "week7_8", "week9_10", "week9_11"):   # 用户 11-12 21:1x：图注字与正文同大
            pages[p] = pages[p].replace('<figcaption class="small">', "<figcaption>")
        if p.name != "index.html":   # 带标注层的页最后嵌页面版本号（内容哈希）：笔画下时记进 drawn.page
            pages[p] = with_page_version(pages[p])
    # 讲稿里引用的 NAS 图（draft_md.notion_image / week2_hydro.setup_figure 在生成页面时登记）；留白副本另列，复制后 trim
    ijobs = c["ijobs"] + [{"src": src, "dst": IMAGE_DIR / src.name, "size": src.stat().st_size} for src in NOTION_IMAGES]
    ijobs += [{"src": src, "dst": IMAGE_DIR / name, "size": src.stat().st_size, "trim": True}
              for name, src in TRIM_SRC.items()]
    # 讲稿 [[视频 …]] 引用的视频（draft_md.draft_video 在生成页面时登记），和其余视频走同一套压缩流程
    vjobs = merge_video_jobs(c["vjobs"], plan_videos(NOTION_VIDEOS, args.crf, args.force_videos)[0])
    if args.pages:   # 只写点名的页（其余页的工作区版本不动）；点了不存在的页就停止
        wanted = {s.strip() for s in args.pages.split(",") if s.strip()}
        missing = wanted - {p.stem for p in pages}
        if missing:
            raise SystemExit(f"[build_site] --pages 里没有这些页：{sorted(missing)}")
        pages = {p: t for p, t in pages.items() if p.stem in wanted}
    # 只压缩 / 复制页面真正引用的文件（扫描每档的视频不一定都上页面，没用到的不进 assets）
    used = "".join(pages.values())
    vjobs = [j for j in vjobs if f"assets/videos/{j['dst'].name}" in used]
    ijobs = [j for j in ijobs if f"assets/images/{j['dst'].name}" in used]

    if args.preview:     # 审稿预览：只写 week3_4 页与它引用的图片到 --preview 目录
        notes = json.loads(args.preview_notes.read_text(encoding="utf-8")) if args.preview_notes else None
        write_preview(args.preview, pages, [j for j in ijobs if f"assets/images/{j['dst'].name}" in pages[
            next(p for p in pages if p.name == PREVIEW_PAGE)]], notes)
        return 0
    if args.html_only:   # 回归：只写 html 到指定目录（文件名同仓库里的），其余一概不动
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for p, text in pages.items():
            (args.out_dir / p.name).write_text(text, encoding="utf-8")
            print(f"[build_site] 写入 {args.out_dir / p.name}")
        return 0
    print_plan(args, c, pages, vjobs, ijobs)
    if not args.execute:
        print("[build_site] DRY-RUN 结束，什么都没写。")
        return 0
    execute(args, pages, vjobs, ijobs, c["manifest"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
