# week9.md 每条结论的出处（内部留档，不上页面）

NAS 根：/nas/xiaoyingwang/Neural-IPC/outputs

| 页面结论 | 出处文件（数字直接取自文件） | job.exit |
|---|---|---|
| 局部转动 9 个有效算例表、平移/包含率、Spearman −0.567 p=0.946、鸭压龙 1/20 作废 | demos/scratch/local_rotation_1202/runs/all/cells/*.json 与 runs/all/summary.json（r_linear、r_corotational、tangential_shift_over_radius、containment_ratio、aggregate.spearman、void_cells）；jobs/batch_all_10cells | 0 |
| 本构定义（线弹性、共旋、极分解） | demos/scratch/local_rotation_1202/code/diagnose_local_rotation_and_contact_migration.py:273-304 | 同上 |
| 细长度 t/a 定义、239/236 样本 | week9_1201/analysis/week9_4_slender_local_1202/slender_local.md §1-2；slender_local.json（位于该目录根部，由 run8 写出：run8/.run_with_watchdog 的 --out 就是该目录，json 修改时间 2026-12-02 17:23:49.37，run8/job.exit=0 写于 17:23:49.47，run8/job.log 打印 n_analysed 241 与 json 一致）；run9/slender_local.json 是之后的逐字节相同副本，run9 本身 job.exit=1（ipctk 导入失败），不作为出处 | run8=0 |
| 分组差、区间、阈值 2.22/2.49/3.75、param 差 +18.8/+19.0、网络差 −5～+6.3 | 同目录 verdict_w9_4.md §二、verdict_w9_4_table.md、verdict_w9_4_numbers.json | 脚本由 verdict_w9_4.done 标记，无 job.exit |
| 对内去均值 ρ=−0.064 [−0.321, 0.210]，236 点 | 同目录 within_pair_demean.md/.json | 同上，无 job.exit |
| thin3 方向相反 | verdict_w9_4.md §二表 thin3 行 | 同上 |
| 网络留一形状对表（中位/P90/最大）、240 样本、11+12 对、76+164 样本、13 个剔除 | week9_1201/final/rel_energy_median3_ckpt_1202/lopo_mlp64.json、lopo_mlp32.json、eval_mlp64.json（config、excluded_tags） | 0（code_commit 358b7a05） |
| 网络形式 U_net=U_sk e^g、y=ln(U_ref/U_sk)、损失 (e^{g−y}−1)² | neuralipc_clean 358b7a0:experiments/train_network_correction.py:139、218、296 | — |
| 数据量表（每轴 n=2…10/11，5 种子均值） | week9_1201/analysis/network_capacity_check_1202/per_axis_curve/per_axis_or_excl0_results.json、per_axis_param_excl2_results.json（learning_curve.mlp128 各种子 med/p90 取均值） | job_or=0、job_param_excl2=0 |
| 跨轴 46.9–78.8 vs 或系列内 24.5–35.7（只用其余 10 对训练，5000 轮）；幂律 9 条拟合 3 条 b≤0、不给点估计；训练内 P90 三种子 1.01/1.09/0.71、留出 91–140% | 同目录上级 expB_summary.md (3)(4)(2) 节和读法；followup_summary.md (b) | expB 16 分片 0 |
| 13 个剔除样本及原因（2 个 p06 d22 法向抵消，6 个 no_overlap，5 个 zone_fail 标注修复后重评） | final/rel_energy_median3_ckpt_1202/eval_mlp64.json : config.exclude_tag_reasons | 0 |
| 局部转角阈值 7.5°/10° high、15° mixed、rotation_threshold_consistent=false | demos/scratch/local_rotation_1202/runs/all/summary.json : aggregate.decisions | 0 |
| 耗时里「骨架 + 网络」所用网络为上一周的 week8 l1b 权重 | bench_3a_cd28a8b_vs_hydro_1202/r1/*/profile.json : args.neural_ckpt | 0 |
| 每步耗时 359–387/365–388、114–117/131–135；准备占 80–87%；网络不足 1% | week9_1201/analysis/bench_3a_cd28a8b_vs_hydro_1202/r{1,2,3}/{headon_r1,or029_r1}/profile.json（methods.*.all_steps.step_total.mean_ms、groups.*.share；prep_tracked+prep_reseed+prep_tracked_fallback） | 0 |

## 页面没写的项和原因

- 项 2（刚体 vs Romero 速度/正确率）：数字来自 final/week9_rigid_b_7pairs_and_romero2023_d1cad14（job.exit=2；or008、or014 动态失败），误差用 libuipc 参考解，而该参考解在 GT 材料修复 0bc7e61 前的 StableNeoHookean 写入 μ 为请求值的 4/3（analysis/snh_mismatch_scope_1202/scope.md；exchange §780），修复后未重跑（final/ 下没有 *_431dcef 目录）。耗时是争用下的非同卡读数（rigid_speed.md §3）。这些数不作为最终数字上页。
- 项 3 的 IPC 高斯牛顿（造标签）速度：batch_v2_102 job.exit=3、n_ramp 对比 ab_3b_nramp_10_vs_20_1202 无 job.exit，没有可引用的完成结果；页面只写了骨架每步耗时构成。骨架与 hydro 同卡 A/B 在 cd28a8b 之后没有读数。
- 项 5 的 Gent 对 Neo-Hookean 测试：没有结果文件；页面只写了局部转动 10 格里同一形变下 Neo-Hookean 与共旋线弹性的能量比（项 5 的现有测量）。nonlinear_falsification_1202 里的球压平板、厚板对照是理想形状诊断，按「只用普通软体 mesh」底线不上页。
- 配图：三张图由 sandbox `tools/figs/web_week7_8_1127/data_charts.py` 的 `w9_rotation`、`w9_network`、`w9_slender` 画出，输出到 `/nas/xiaoyingwang/Neural-IPC/outputs/week9_1201/figures/week9_page/`（w9_fig01–03）。数据只读上表列出的文件。没有用旧的 slender_vs_error_1202 散点图（含旧代码混杂）。
