# week9_10.md 每条数字 / 结论的出处（内部留档，不上页面）

根：/nas/xiaoyingwang/Neural-IPC/outputs。T = tasks/。所有 12-10 文件的数字直接取自文件原文，未重算（标「重算」者除外）。

## 第一部分 底座与误差

| 页面内容 | 出处 |
|---|---|
| 训练端深度定义（0.0795 记成 0.2205） | T/change_3858_trainer_max_depth_1210.md「问题」 |
| 只留 IPC 官方一条停机规则 | 12-08 草稿 week10.md（已提交）停机判据节；IPC 官方 Optimizer.cpp 引用；**数值部分未写入页面** |
| 同对同材料一套 mode | T/tmp_plan_wave1_static_labels_a328e5c5_1210.md「同对同材料模态统一」 |
| Romero B 体质心 0.471 / 2.73% / 27276→50090 | T/change_romero_b_center_of_mass_1210.md（其中实测引用 verify_romero_pose_convention_1210.md，我未打开） |
| Romero 续跑 | T/change_3857_romero_resumable_1210.md |
| a0 跳变做功 18.51% / 9.41 pp | T/change_3852_a0_jump_impulse_1210.md「问题与必要性证据」 |
| axis 子采样写出权重 | T/change_3857_axis_ckpt_fail_closed_1210.md |
| 假检查删除 | T/change_3858_k_eps_fake_check_removal_1210.md |
| 244 条分布（中位 0.080/0.420、52/28/0、11/124/29、残差 −0.115/+0.603、材料条数 7/50） | T/plan_dataset_static_design_3b2d8107_1210.md §一；数据 week10_1208/dataset_cross_set_ccc1874_1210/distribution_244.txt（只读了设计文档里的表，未直接打开 txt）。材料条数：or=Gent 4+ν 3；param=Gent 29+ν0.45 17+ν0.49 4=50 |
| 15 格骨架误差（8.7–34.4、12.1–12.8、106.7/536.3、636.9） | week10_1208/equiv_15cells_main_e982b95_1210/eval_summary_15cells.md 与 T/conclusion_65_neural_necessity_draft_1210.md「端到端」表 |
| 网络三方表（32.2/29.5/37.2；46.0/16.5/24.6；p90；80/164 样本） | week10_1208/neural_vs_constant_main_9ced99f_r2_1210/lopo_mlp64.json，经 T/conclusion_65_...md 读数（草稿，未单独重算） |
| 种子对照 25.1% / 4.4 点；141/164 | T/conclusion_65_...md 07:36 补；p3852_seed_control_1210 |
| 13 格 34.4/20.0/45.6；5 格降 1/2–1/20；4 格变差 5.4–27.7 | 同 conclusion_65「端到端」 |

## 第二部分 数据集

| 页面内容 | 出处 |
|---|---|
| 12 篇文献数据量表（Dubey 25、Li 100/50/50、Romero 30/22、Pfaff 1000/100/100） | T/plan_dataset_design_literature_1210.md §二（该文档声称已核原文；我未重读论文原文） |
| 447–32,676 s、≤510、22 OOD、37 条动态 | 同文档 §二.1、§三.2、§四 |
| 13 臂消融表（29.5、24.8、209.0、23.2/26.3/24.8、38.9/34.8/24.8；4.77 pp；29%） | 同文档 §三.2（ba95bdf）；臂目录 week10_1208/dataset_cross_set_ccc1874_1210/{C_,D25s*,E25s*,...}；**未逐个打开各臂 lopo.json 复核** |
| 配额表 21/22/66/36/121/22 | 同文档 §三.1 |
| 第一波完成表（143 格 / 119 读出 / 3 硬失败 / 74 场景，12-11 02:58） | T/wave1_progress_d9c007b3_1211.py 对 week10_1208/wave1_static_labels_7ddb140{,_auto,_capfix}_1210/*/readout/cell/result.json 的 acceptance.hard_failures 与 wave1_scenes_e17a7311_1210/scenes 计数；场景 75 个中 or009_eq_d3 为硬失败旧场景（scenes_7 已拒，待删），故 74；硬失败格名见 scenes_7/job.log |
| 4 对只测不训、固定种子 | T/tmp_plan_wave1_...md「锁死测试对」（对名 or020/017/019/022 页面未写） |
| 5 个试标格 4 个无硬失败；U 与旧值 | week10_1208/a0_step0_c1e-7_main_91a31c8_1210/<格>/readout_clean/cell/result.json 的首个 "U"（hard_failures=[] 已读）；旧值 T/a0_step0_cells_1205.md gt_u_old；相对差为我重算：1.04e-4、5.2e-5、1.3e-6、1.92e-4。第 5 格 or013_Bx10_d3 无 done 文件 |
| 等价检验 3.9e-6；×100 测时 551–1581 s；Newton 上限 201/177、2819/5660 | T/tmp_plan_wave1_...md 进度与「Newton 上限」「×100 测时」节 |
| 多稳定极小 | 仅定性；数值表（12-08 草稿 week10.md 中的 529088–529254 等）**找不到原始结果文件，未上页面，记为占位** |

## 第三部分 物理难点

| 页面内容 | 出处 |
|---|---|
| 12 体 r_lin / r_corot / 局部转角表；6 个虚高 2.6–29.7 倍；0.967–1.001 | T/impl_3854_1210/plan_3854_stage_a_1210.md 第一节（rotation_ratio.json，代码 321e37e） |
| 阶段 A 5/5、7/7 | 同文件「12 体齐」18:19 |
| B0 塌缩根因 | T/impl_3854_1210/design_3854_stage_b_1210.md 20:56 节 |
| 严格消元表（20 轮：2.57/2.36、8.16/8.19、0.0194/0.0211、0.0654/0.0651、0.38%、0.15%）与塌缩对比图 | T/impl_3854_1210/c2_on_state/or003_eq_d12/union_basis_online2_diag_projected_exact_fields_rerun.json（321e37e，存了位移场的 20 轮重跑；20:56 节的 3.14/0.0159 等是 5 轮那次 union_basis_online2_diag_projected_exact.json），读数脚本 T/show_projected_solve_df610023_1211.py |
| 5 轮 3.85/2.02、20 轮 2.75/1.15；梯度对 | 同文件 20 轮结果表与 22:12/22:33 节 |
| 协调者给的「2.0–3.9 倍」 | 对应 or003 两体 5 轮读数 2.02–3.85；页面按 5 轮/20 轮分开写 |
| 鸭兔 / 龙兔：0.98、0.93、91%、0.214 vs 1.146、4 倍、77.3–80.7%、1.2–1.3%、9.5、3–4 倍、oracle 6.79/5.45 | T/impl_3853_1210/plan_3853_o2a_gate_1210.md（行 ~342–513）；oracle 数在该文档「判定」节 |
| 薄突出部、最终修法 | 占位（c_offdiag3 在排队） |

## 第四部分

| 页面内容 | 出处 |
|---|---|
| 8 轴 37 格设计 | T/plan_dataset_design_literature_1210.md §四；outputs/week10_1208/dynamic_stress_matrix_1210/cells.tsv（未打开）。「泊松比按各泊松比重建 mode」「990 步」同 §四.1 |
| 边界：重力静置、三体堆叠、Π3≈1 | 同 §四.1 末与 §四.3 |
| 未写：库仑摩擦（协调者线索，未找到出处）；块状体 3.6–14.4%、薄壁 60–121%（协调者线索，未找到出处，analyze_error_by_axis_1210.py 因环境无 numpy 未能运行，无保存输出） |

## 第九周旧页逐项处理（9-10 合页，不单设「上周」）

| week9.md 项 | 处理 | 原因 |
|---|---|---|
| 局部转动 9 算例表、平移/包含率、Spearman、阈值 | replaced | 旧表来自 12-02 脚本与旧骨架重叠区；改用 12-10 的 12 体全网格结果（物理机理结论保留：线弹性把转动算成能量） |
| 压深 1/6 材料非线性 8.5–12.4% | placeholder | 旧标签与旧定义，未在当前主线重测 |
| 细长度 t/a 分组差、相关、岭回归 | removed | 依赖 12-02 旧骨架误差；当前证据改为 15 格按几何类别分层；t/a 在最新主线重测列为后续 |
| 网络留一表（20.7/23.6、18.6/14.7，76 样本） | replaced | 旧格距与旧标签；换为统一定义后 80/164 样本读数 |
| 数据量（幂律、n=2…10 曲线、跨轴 46.9–78.8） | replaced | 旧 240 样本与 mlp128；改用 13 臂消融；幂律不再给出 |
| 每步耗时 114–388 ms、80–87%、网络<1% | placeholder | 旧代码、上一周网络；速度 A/B 待最终主线 |
| Winkler | placeholder | 旧层厚定义 |

## 问题几何的样子、原因、图（第二轮新增）

| 页面内容 | 出处 |
|---|---|
| 薄鳍折弯：既非仿射也非局部凹陷，12 维无法表达；鸭颈弯曲影响所有方法 | week7_8.md 第 474、542 行；图 week8_1127/web_figs/w78_fig41.png（week7_8.md 第 478 行已用） |
| 9 对网格总览图 | week8_1127/web_figs/w78_dataset_gallery.png（week7_8.md 第 288 行已用）；图内同名对没有（一）（二）标注，所以另设图位 |
| 多接触片：训练集中仅两对有多区，配额补 1–2 个双峰对 | tasks/plan_dataset_static_design_3b2d8107_1210.md §五「凹面 / 多个分离接触片」；原因本身没找到出处，页面写「尚未分离出来」 |
| 深压宽接触的原因（压深越大非线性越强） | week7_8.md 中该原因标注为推测；页面只写原理并指向占位，未写数字 |
| 龙撞兔：尖角接触；兔受压处是薄突出部 | week7_8.md 龙撞兔小节标题；tasks/impl_3853_1210/plan_3853_o2a_gate_1210.md 的 10:40、20:38 节（「两体只有一个点进入接触距离」12-11 00:40 撤下，换成下面第 214 步读数） |
| 龙撞兔第 214 步接触斑：三维面积比 0.980、投影后 QP 只有 17.0% 落在标准答案接触格内 | week10_1208/figures_3853/run_step214_classes.log；图 contact_patch_dragon_presses_bunny_step214_classes.png |
| 速度小节：38.9/31.7/19.4/5.0/15.9 s、93 步接触、131.4 ms、5.89 ms、93/93 越界、CG 5243/5201、活动格 215950/215882、格距迭代 QP 1.83/0.12 s | week10_1208/dynamic_stress_matrix_1210/or029_dt0.005_probe100/out/summary.json 与 job.log 的 [zone_fail]、[spacing] 行；代码 3fae9c8 |
| 已做提速：CG 25715→6566、跨区块 178.6→1.98 ms / 270.6→3.78 ms、正定检验 CG 157 s→3.35 s | neuralipc_clean 3fae9c8 docs/pipelines/contact_preparation.md「改动记录」第 1、4、5 条（各自引原始 json） |
| IPC 加速实验表：Anderson m5 −5.5% 步 / +21.3% 墙钟，m3 −16.6% / +17.3%；Hessian psd 383、abs 388、auto 389/404/403、true 与 barrier_true 450 步不收敛；验收线步数 −30% | outputs/tasks/ipc_label_levers_or029_summary_440c14c3_1211.md（440c14c3 核过「淘汰」出处）；psd 383 我按 DIAG_psd_rep_t7_run1/job.log 的 newton_iters 抽核 |
| 试标第 5 格 or013_Bx10_d3：U 597270.22 / 旧 596661.42 / 1.0e-3，hard_failures=[]，压入量 3.7708（0.408 H）两次相同 | week10_1208/a0_step0_c1e-7_main_91a31c8_1210/or013_Bx10_d3/readout_clean/cell/result.json（energy.U、acceptance）；旧值 tasks/a0_step0_cells_1205.md 第 15 行 gt_u_old 与旧 readout general_shapes/kkt_ipc_1120/affine12_full_1125/readout/or013_Bx10_d3/result.json |
| 导师代码对照表 | NeuralIPC 7172737：nipc/teacher/gen3d_softsoft.py :45–56 与文件头注释；nipc/teacher/condense_newton.py :40–50、:139；nipc/softsoft/free_states.py :35 |
| 线弹性虚高随转角四次方 | 页面推导 $\psi_{lin}\approx\tfrac12(\mu+\lambda)\theta^4$；局部转角 70° 取自 12 体表 |
| 无现成图的三项：龙撞兔接触斑、局部转角着色、塌缩位移场 | 在 outputs 下搜索 png（含 impl_3853_1210、impl_3854_1210、week9_1201、local_rotation_1202）未发现，设图位 |
| REG 1e-12 两次 355 / 383 步，终点 Π 相对差 3.0e-7 / 1.4e-5（对 psd 383 步） | outputs/demos/scratch/ipc_label_levers_or029_0e17e4f_1209/DIAG_reg1e-12_t7_rep1、_rep2 的 label/records.jsonl 末行 index 7（newton_iters、Pi），对照 DIAG_psd_rep_t7；代码 exp/reg-1e-12-diag-1211 2b24f92 |
| REG 结论限第 7 个目标：κ 8.4e7、上限 8.4e9 | DIAG_gn_t7_rep1/label/kappa.json（播种自同一 psd 存档，barrier_stiffness 83803263.9、barrier_stiffness_max 8380326390.1）；收窄依 Gemini §4542 |
| 判停放宽表（1298 步；0.1/0.03/0.01/0.003 × d̂：577/567/24/13 步，213/210/9/5 s，Π 差 1.7e-5/1.7e-5/9.4e-11/4.7e-11） | T/ipc_speed_untested_1211/rung2_stop_curve_or029_519c316_A0.json（回放 demos/scratch/ab_adaptive_kappa_519c316_or029_formal_params_1203/job.log 第 4317–5614 行，首尾行已核：newton 0 full 1.72e-4、newton 1297 Π 212180.07533 full 1.17e-7）；路径来自 Gemini §4545 |
| 冻结分解 PCG：每段每步耗时 1.8–4.3 倍，终点 U / Π 差 7.5e-6；模式已删 | T/ipc_speed_untested_1211/freuse_r2_vs_a0_r2.json（A0_r2 对 FREUSE_r2，6f8707b，--factor_reuse 20）逐段 t_per_step 比由 T/freuse_ratio_check_d9c007b3_1211.py 重算（Gemini 写 2.2–4.3，按原文 index 7 为 1.78）；删除提交 2430fe3（12-04 10:23，在 main） |
| 真 Hessian 惯性探针排队 | 6bcef72e §4546：C_probe50_l1 重排队 |
| GN（实现 A 60c6a13 + bebebec）：组装 0.262 s 其中 c.dof 0.229 s、ipctk psd 0.011 s；每步 0.90–0.93 s 对 psd 0.69–0.83 s；严格 A/B 401/177/480/154 步、280.7/159.7/331.3/143.1 s、Π 72231.444/72184.846/72227.011/72190.014；终点位移差 0.047–0.056（psd 两次 0.010） | 计时 outputs/demos/scratch/profile_gn_assembly_86aba5f3_1211/job.log；A/B outputs/demos/scratch/gn_wallclock_ab_strict_bebebec_1211（18:27:57–18:44 rc 0，读数 outputs/tasks/readout_gn_wallclock_ab_86aba5f3_1211.py）；终点 outputs/tasks/compare_endpoints_gn_psd_86aba5f3_1211.py；测试 outputs/tests/gn_speed_bebebec_1211（53 passed）；审 Gemini §4888、§4916 |
| 龙撞兔病因为 QP 活动集（IoU 0.253；同 C 同 w 真实接触集 cos 0.770 对 0.225；逐步 0.57–0.80 对 0.16–0.33；兔 0.976；负压格 22.8%；格数 3181–3572 / 4745–4944） | T/impl_3853_1210/plan_3853_o2a_gate_1210.md 01:58 节（4f359d45，作业 fault_a_active_set_split_dragon_true_gap，§4521） |
| 极浅压 12 格两级网格 Richardson（全部不入选，6.4%–36.6%，结论「未判」）；兔压龙 1/100 接触对 9 / 48；兔压兔 1/100 0.08 对 0.065 差 0.063% | outputs/week10_1208/a0_bgroup_c1e-7_1211/richardson_e005.tsv（outputs/tasks/richardson_bgroup_e005_86aba5f3_1211.py，p = 2 假设）；接触对 outputs/tasks/compare_levels_or004_86aba5f3_1211.py；兔压兔 verify_c/network_correction_data_1130/refine_e0065_depth_curve/grid_error_vs_depth.tsv；规则 outputs/tasks/a0_shallow_coverage_spec_1205.md §3 :196-203、§4 :234；名称 or002 鸭压兔（一）、or004 兔压龙（一）、or008 鸭压龙、or012 龙压兔（二）；审 Gemini §4910、§4919 |
| 极浅压三级网格实测阶数 0.91；U 287.43 / 276.85 / 273.21；外推偏差 11.8%（0.08）、6.3%（0.04）；1% 需 h 0.0053、四面体 430 倍 | outputs/tasks/order_e004_86aba5f3_1211.py；e0.04 格 outputs/week10_1208/a0_bgroup_c1e-7_1211/or002_ax10_f1-50_e004（19:07 rc 0）；e0.04 网格四面体 1038531 + 1477994；审 Gemini §4923 |

## 第五部分 动态矩阵、刚体表、GN 续跑（12-12 22:30，按审核 b51305ae 补；正文已去掉路径、提交号、票号、json 字段名，出处只留这里）

| 页面内容 | 出处 |
|---|---|
| 动态矩阵 17 格表（取数 22:58，新增 or029 刚体、or003 刚度 ×1000、or029 质量 ×10 三行）；前 3 格在待合入分支提交 612a243（不在 main），其余 14 格在批次冻结副本 75273fd（计算代码同为 612a243）；网络权重为 12-02 的 week9_1201/final/rel_energy_median3_ckpt_1202/ckpt_mlp64.pt | outputs/week10_1208/web_tables_f3825ff5_1212/dynamic_matrix_3887_finished_cells_2258.tsv；队列 #3887 |
| 刚体表（4 格，旋转误差）：待合入分支提交 612a243，网络权重为 lopo_feature_ab_3852_1210/variant_c_r2/ckpt_mlp64.pt；刚度 ×100 骨架 + 网络旋转误差 8.93（矩阵）对 8.10（刚体表）；越界 57/57、×10 为 18/61；旧代码 cdd818b / 130b781 对照相差不超过 0.03% | outputs/week10_1208/rigid_baseline_3852_612a243_1212 四个 out/summary.json（network_range_guard 状态 failed）；参考解判停口径 #3890；压深指标 #3974 |
| 动态数的已知偏差（平衡间隙旧常数 1.25e-4 比参考解实测接触间距 0.0086–0.0098 小约 75 倍；屏障平衡式 d* 0.0095 最吻合；d̂ = 0.01） | outputs/week10_1208/reference_contact_gap_3956_1212/gap.tsv（脚本 outputs/tasks/reference_contact_gap_vs_offset_42a00347_1212.py，or029 刚度 ×10/×100/×1000 三格 libuipc 参考解，每格 9–10 个接触帧，A 表面点到 B 表面三角形距离）；各 run 的 summary.json gap_offset_mode legacy_1p25e4；交换节 6449、6451 |
| 第一波评测占位：d̂ 统一后两个问题（接触区 41619 / 39075 格、耦合块 1.63e9、旧值 4.2 s；静止自接触 372 场景 45 个 > 1%，最大 or014 14.7%） | outputs/tests/probe_zone_fail_gap_offset_3956_1212/job.log 与 probe_zone_fail_gap_offset_new_3956_1212/job.log 的 [zone_system] 行；outputs/week10_1208/rest_self_contact_3956_1212/table_all.tsv（ratio_self 列）；修复方案 outputs/tasks/tmp_change_3956_zone_footprint_gap_offset_42a00347_1212.md；交换节 6432、6438 |
| 矩阵 6 格区域检测失败：已核到 or029_long_horizon 第 623 步（#3955）、or029_speed5 第 242 步（replay_zone_prep_or029_speed5_step242_75273fd）、or003_baseline 第 81 步（replay_zone_prep_or003_baseline_step81_75273fd）；其余 3 格格名在待办队列与 12-12 交换记录里没查到 | 待办队列 #3955 / #3887 条；outputs/week10_1208/dynamic_stress_matrix_1210 |
| GN 续跑与 psd 终点（|Pg| 为容限 1227–5066 倍；0.0897 / 3.17 倍；ΔΠ 46.09；6.39e-4）；步数、墙钟合计 62.4% / 50.5%、逐对 55.9–67.9% / 43.1–56.8% 为本页复算 | outputs/tasks/tmp_plan_3972_psd_from_gn_endpoint_1212.md（723462d）；gn_wallclock_ab_strict_bebebec_1211 |
| 提速 ABBA：骨架 + 网络 新/旧 0.356，221.8 / 238.2 对 82.0 / 81.6 ms；入口 2f9fd91 | outputs/week10_1208/idle_core_abba_3924_24d0af1_vs_1584c46_1212/r2b/verdict.txt；对照主代码 24d0af1 |
| 提交号对应（正文已去掉）：骨架端到端 7ddb140；Hydro 层厚 3e58fbc、7cab1ec；探针 3fae9c8；逐段计时 9cfdb72；提速对照旧 eada74e / 6e79a4f 对新 744ebfa；回放曲率 358b7a0；逐折续跑 73f30fb；一致求解 12 个物体能量比来自 union_energy_readout_diag10_pairs_recheck_1211.json | 对应页面各节 |

## 第六部分 r5：参考解容差与骨架分阶段耗时（12-14）

| 页面内容 | 出处 |
|---|---|
| 参考解容差表（动量漂移 0.0019→0.0001 / 0.0493→0.0035；默认对 1e-5 0.081% / 3.20%（B 9.47%）；1e-5 对 1e-6 0.043% / 0.072%；1e-6 对 1e-7 0.053% / 0.090%）；取值 1e-5 在主代码 4fbdd072 | outputs/tests/diag_4027_tol_select_1213/cells/{or029_baseline,or003_stiffness1000}/compare.json，读数 outputs/tasks/web_r5_tol_table_1214.py |
| 骨架每步分阶段耗时表（主方法，all_steps；两个场景各 R1/R2；占比为两次平均）；主代码 d5e0186 | outputs/week10_1208/stage_profile_d5e0186_1213/{or029,headon}/out_R{1,2}/profile.json，读数 outputs/tasks/web_r5_stage_table_1214.py；找接触种子 = prep_tracked 的 seeds_rest + seed_query.closest_point + seed_query.inside；跨区块 = love_cross.block（兔正撞兔 26 步，p50 784.0/779.6 ms）；候选筛选在 CPU、距离与内外判断数值核在 GPU 见 outputs/tasks/analysis_p0_contact_prep_gpu_agent_1214.md |
