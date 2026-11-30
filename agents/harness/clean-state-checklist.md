# 干净收尾检查清单

> 会话完成 = 当前任务通过适用验证 + 下一 session 无需人工排障即可继续。逐项当场检查，不凭上一轮结论。

## 构建与运行

- [ ] `init.sh` 能执行到标准启动命令；若跳过安装，原因已明确记录。
- [ ] 改动了打包输入时，已按 `agents/workflow.md` 重建并验证产物；纯 Harness 文档/脚本不冒充 exe 已验证。
- [ ] 标准启动路径仍是 `python wid.py`；本轮没有要求下一 session 先修环境。

## 验证与证据

- [ ] `$PY scripts/harness.py check` 已实际运行且全绿，或不适用项及阻塞已写明。
- [ ] 当前功能的 `verification_commands` 全部成功，evidence 由验证器写入；没有假 `passing`。
- [ ] 跨组件、GUI、打包或真实语义改动已加跑 `agents/verification.md` 规定的测试。
- [ ] 失败输出包含失败位置、原因与修复方向；没有只写“已验证”。
- [ ] 清理临时文件后已复验，清理动作可安全重复执行。

## 范围与状态

- [ ] `feature_list.json` 最多一个 `in_progress`，其进展/阻塞真实；没有未记录的半成品。
- [ ] `PROGRESS.md` 已更新当前状态、已完成、进行中、已知问题、下一步；没有写当前 HEAD 或待提交数量。
- [ ] 新设计决策及否决原因已写入 `agents/decisions.md`；长会话已更新 `agents/harness/session-handoff.md`。
- [ ] 重要会话已更新 `agents/harness/quality-document.md`，弱项与验证缺口没有被人为拔高。

## 临时产物与隐私

- [ ] 本轮调试日志、临时代码、注释掉的代码和无归属 TODO 已清理；有意保留项已写明原因与过期条件。
- [ ] `state/harness/` 仅含命令轨迹与测试输出，无配置、API Key、截图、OCR 或真实用户文本，且保持 git 忽略。
- [ ] 没有使用破坏性清理命令处理用户数据或既有未提交改动。
- [ ] `git status --short` 已当场执行，输出中的既有改动与本轮改动能区分；没有 reset/clean 用户工作。

## 交接

- [ ] 下一步是具体、有序、可执行的动作，包含必要命令和解除阻塞条件。
- [ ] 本机未做的 commit/push/tag/Release 明确交给 iMac 侧，不声称已经完成。
- [ ] 若无法留下干净状态，已回滚本轮自己的改动或明确标记 blocked；没有留下“半成品但应该没事”。
