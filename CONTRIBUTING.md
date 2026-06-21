# 贡献指南

感谢你关注 `bilibili-ticket`。当前仓库处于 Phase 1 基础框架阶段，欢迎通过 Issue、文档修订和代码提交参与建设。

## 行为准则

本项目采用 [Contributor Covenant 2.1](https://www.contributor-covenant.org/version/2/1/code_of_conduct/) 作为社区行为准则。请默认以尊重、专业、可复现的方式沟通问题与方案。

## 如何贡献

### 报告 Bug

提交 Issue 时请至少提供以下信息：

- 操作系统与版本
- Node.js / Python / Rust 版本
- 复现步骤
- 预期结果
- 实际结果
- 关键日志或报错截图

### 提出功能建议

建议说明以下内容：

- 使用场景
- 现有痛点
- 期望行为
- 是否影响前端、Rust bridge、Python engine 三层中的哪一层

### 提交代码

请先确认改动与当前 Phase 路线一致。对未实现能力的设计性提交，建议先开 Issue 或 Draft PR 对齐边界。

## 开发流程

1. Fork 仓库并创建功能分支
2. 在分支上完成开发、自测与文档更新
3. 按约定提交 Commit
4. 发起 Pull Request 并说明改动背景

推荐分支命名：

- `feature/<name>`
- `fix/<name>`
- `docs/<name>`
- `refactor/<name>`

推荐 Commit 规范：Conventional Commits

- `feat:`
- `fix:`
- `docs:`
- `style:`
- `refactor:`
- `test:`
- `chore:`

## 代码规范

### TypeScript / React

- 保持 `strict` 模式通过
- 避免 `any`
- 组件 Props 与事件类型显式声明
- 不把未接通的功能伪装成已完成流程

### Python / FastAPI

- 补全类型标注
- 新增接口优先使用 Pydantic 模型约束输入输出
- 保持 REST 与 WebSocket 事件字段稳定

### Rust / Tauri

- 提交前执行 `cargo fmt`
- 修改 Rust 逻辑后执行 `cargo check --manifest-path src-tauri/Cargo.toml`
- Sidecar 相关改动必须说明启动、关闭、异常处理逻辑

## PR 要求

每个 PR 至少应包含：

- 改动内容与原因
- 风险说明
- 自测结果
- 涉及 UI 时附截图

提交前建议检查：

- `npm run build`
- `cargo check --manifest-path src-tauri/Cargo.toml`（如修改 Rust）
- `python3 -m compileall engine`（如修改 Python）

如果新增或修改 API，请同步更新：

- `docs/API.md`
- `docs/ARCHITECTURE.md`
- `CHANGELOG.md`

## 代码审查标准

评审优先级如下：

1. 正确性
2. 安全性
3. 可维护性
4. 性能
5. 风格一致性

重点关注以下风险：

- 凭据、Cookie、Token 泄漏
- 命令注入与不受控进程启动
- WebSocket / HTTP 协议字段不兼容
- 未处理的异常导致 sidecar 残留进程

## 文档与测试

- 新增用户可见能力时，必须同步更新 README 与 docs
- 计划中的功能只能出现在路线图、规划章节或 Draft 设计中
- 如果当前仓库缺少自动化测试，请至少提供手工验证步骤
