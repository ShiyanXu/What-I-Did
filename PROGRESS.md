# PROGRESS.md — What-IDid

> **这是唯一的进度事实来源。** 新会话从这里接续，不要凭记忆或聊天记录猜。
> 维护规则：每次会话结束前更新本文件；只写事实与下一步，不写过程感想。
> v1.0–v1.4.0 的详细发布流水与 R1/R2 移除实况已归档至 `agents/history/v1.0-v1.4.md`。
> 最后更新：2026-11-30

## 当前状态

> **这一节刻意不写当前 HEAD。** 当前值一律用下面自查命令现查；只有**已经不动了的**历史提交号/tag 目标才写成字面量。

- **已发布基线**：`v1.4.0`（tag `4283584` → `18de063`，GitHub Release 已发布，见 `agents/history/v1.0-v1.4.md`）。
- **本轮未提交演进（工作区中）**：
  - **产品能力（F-01 – F-10 全部落地）**：记录方式全面转向「每日完成清单（Done List）优先、过程进度默认折叠」，新增完成项导向 Prompt/Schema、人工完成项快补/隐藏、可选本地完成信号（`src/signals.py`，默认关闭）、一键复制收工简报、本周完成汇总与 GUI 入口、GUI 跨日检索、收工托盘轻提示、项目规则自动归类、离线规则完成清单。详见 `agents/backlog.md`。
  - **文档与代码结构优化**：根目录 6 份 Harness 流程文档收归 `agents/harness/`；新增 `docs/README.md` 双语导航；清理 `docs/` 中 v1.4.0 遗留过时描述；`PROGRESS.md` 瘦身并归档历史至 `agents/history/v1.0-v1.4.md`；推进 `src/gui/` 模块拆分与 `wid.py` 瘦身。
- **自测**：以当场运行 `$PY scripts/harness.py check` 为准（静态校验 + Harness 自测 + 隐私检查 + 隔离 E2E）。

**自查（不要只信上面的断言，直接跑）**：

```bash
git status --short                              # 查看工作区改动
git rev-list --left-right --count @{u}...HEAD   # 查看本地与远端差异
git rev-parse v1.4.0^{commit}                   # 应为 18de063
PY=.../Python310/python.exe; $PY scripts/harness.py check
```

## 已完成（近期里程碑）

- [x] v1.0 – v1.4.0 公开发布、证据分档（D-08）、Harness 工作系统与范围收窄（D-19），详见 `agents/history/v1.0-v1.4.md`
- [x] **结果优先重构（F-01 – F-10）**：日报/看板/Markdown/GUI 转向「今日已完成 + 未完待续」首屏、过程折叠，配套完成项快补/隐藏、本地完成信号（可选）、一键复制简报、周完成汇总、GUI 跨日检索、项目归类与离线规则清单
- [x] **文档结构整理**：6 份 Harness 文档归入 `agents/harness/`、补齐 `docs/README.md`、修复 `docs/` 两处 v1.4.0 遗留过时说明、`PROGRESS.md` 归档瘦身（S-05）
- [x] **代码结构重构**：拆分 `src/gui.py` 为模块化 `src/gui/` 包（`theme / widgets / page_dash / page_reports / page_settings / page_diag / app`，S-01）；抽离 `wid.py` 的 CLI 处理器至 `src/cli.py`（S-02）；同步登记 `build.spec:MODULES`

## 进行中

- 本轮功能项（F-01 – F-10）与结构优化（S-01 / S-02 / S-05）均已完成并通过本地验证。
- 提交与推送仍由提交侧按 `agents/workflow.md` 执行；本机只改与验。

## 已知问题

1. **`src/paths.py:56-60` 存在等价分支**：`portable.marker` 分支与后续可写分支返回相同路径，marker 实际未生效。
2. **`W:` 共享与凭据边界**：Windows 侧对 `W:` 不能改名/删除且无 git 凭据，commit/push/tag/Release 由 iMac 侧完成。
3. **块清单的「分类」是本地按标题粗猜的**：只用于聚类，不可当行为判定依据（prompt 已写死）。
4. **`v1.3.0` tag 内 CHANGELOG 少两条说明**：已随 Release 发布不再移动 tag（`v1.4.0` 起已根治）。
5. **采集进程曾无日志消失一次（2026-11-06，原因未定位）**：可通过 `state/heartbeat.json` 的 `ts` 是否超时 >2 分钟判断存活。

## 下一步

1. 完成 `S-01`（`src/gui/` 拆分）与 `S-02`（`wid.py` 瘦身），同步更新 `build.spec:MODULES` 与 `agents/architecture.md`。
2. 跑通 `scripts/harness.py check`、隔离 `gui_regression.py` 与 `verify_dpi.py`，确认零回归。
3. 在真实工作日数据上观察新版「今日已完成」日报效果，按需微调 `digest.py` 提示词。
