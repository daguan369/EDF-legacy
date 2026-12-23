# EEPAS — 全 EDF 电极阵列芯片生产系统（历史概念原型，已更正）

> ⚠️ **开源状态**：本项目是 2026-06 的历史概念原型，其核心物理机制（用静电场引导中性原子定向沉积、近场电极阵列超分辨）**已被证明不成立**。
> 正确结论、可复现验证与替代路线见独立项目 **EEPAS_v2**。
> 本仓库保留作**历史记录与教训案例**，不得用于技术可行性判断。完整勘误见 [PHYSICS_AND_DATA_CORRECTIONS.md](PHYSICS_AND_DATA_CORRECTIONS.md)。

## 这是什么

一个名为 EEPAS 的概念原型 + 演示工程：设想用可编程电极阵列产生的“EDF 场”引导原子直接沉积，跳过光刻机和 EUV；
代码包含 FastAPI 演示服务（端口 8894）、数值演示脚本、自动生成“PCB 原型交付包”的工具与 3 个演示网页。

## 快速开始

```bash
pip install -r requirements.txt
python engine/analyzer.py          # 分辨率/吞吐演示（含已知局限说明）
python engine/generate_package.py  # 重新生成 output/ 交付包（含真实二进制 GDSII）
python server.py                   # 可选：Web 演示，端口 8894
```

## 本次开源化修复（2026-12-23）

| 问题 | 修复 |
|---|---|
| 明文 DeepSeek API key（历史脚本中） | 移除硬编码，改读 `DEEPSEEK_API_KEY` 环境变量；**旧 key 已于 2026-12-23 吊销** |
| `physics.py` 像素尺寸单位错（`pitch*10/N`） | 改为 `pitch/10`（网格 res=N·10 覆盖 N 个间距）；N=64 时原值高估 1.5625× |
| `audit.py` 扩散项量纲错误（`3e-9/pitch` 无量纲加到 nm 上） | 改为扩散长度 √(2Dt)（D=1e-9 m²/s、t=10 ns → 4.47 nm） |
| `output/adder8bit.gds` 为带分号 ASCII 伪 GDS | 新增 `engine/gds_writer.py`，改写为真正二进制 GDSII（604 个多边形，gdstk 可读） |
| BOM 合计 ¥52,350 ≠ 条目和 ¥62,320 | 合计改为动态求和（¥62,320）；补充 DAC 通道 144 vs 4096、5µm L/S 非 FR-4 可制造等说明 |
| 规格书 12-bit/1kHz 与 BOM 16-bit DAC 矛盾 | 改为 16 位（0.076mV/LSB），并注明 1kHz 仅对 144 通道子集成立 |
| 自检把“5µm PCB 可制造”写死 pass | 改为如实判定 False 并给出原因；结论改为“含已知限制” |
| 项目声明夸大（替代 EUV/9 项胜 ASML） | 顶部加更正声明；审计脚本等加历史原型标注（历史白皮书/概览未纳入公开发布包） |

## 目录

- `core/` 常数（`J=1.6065` 为经验参数 `j_eff`，正确数学常数 `√(2π)(e−1)/e≈1.58449`）
- `engine/` 物理演示、分析、审计、交付包生成、`gds_writer.py`
- `output/` 交付包（BOM/规格书/测试方案/自检/真实二进制 GDS/版图与电压矩阵 CSV）
- `web/` 3 个演示页面；`server.py` FastAPI 演示

## 已知限制

本项目的物理机制（中性原子 + 静电场 + 近场电极）在已知物理下不成立；所有“审计/评分/ASML 对标”为演示性内容。
真实可行的替代路线（多束直写 / NIL+SAQP / DUV+3D 堆叠 / EUV 全链条）与量化门禁见独立项目 **EEPAS_v2**。

## 公开发布范围

本公开发布包只保留运行演示与交付包所需的代码、`output/` 与更正说明；**不包含** `OVERVIEW.md`、`WHITEPAPER.md`、`docs/`、`patents/`、`docker-compose.yml`、`tests/`、`engine/six_tasks.py`（历史/失效/内部/含外部 API 演示脚本）。完整桌面项目仍保留这些文件。

## 许可

- **非商业许可**：**PolyForm Noncommercial License 1.0.0**（见 [LICENSE](LICENSE)）：个人学习/研究、教育机构、公益组织、公共科研机构、政府机构等非商业用途可免费使用、修改、分发（须随附许可文本与 `Required Notice`）。
- **商业用途需授权**：任何商业用途须事先取得版权持有人的书面商业授权，见 [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md)。
- 因限制商业使用，本许可属于「源码可用（source-available）」，不是 OSI 批准的开源许可。
