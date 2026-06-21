# 更新日志

本项目的所有版本变更记录。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [0.6.0] - 2026-06-20

### 新增 (Added)

- React.lazy 代码分割（按页面懒加载）
- 全局 `ErrorBoundary` 错误边界
- `engine/BUILD.md` 打包说明
- 最终版 README / API / 架构 / 快速开始文档

### 变更 (Changed)

- 项目版本统一更新至 `0.6.0`
- Vite Rollup 分包策略调整，减少单文件产物体积

## [0.5.0] - 2026-06-20

### 新增 (Added)

- `Orders.tsx` 订单管理页面
- `OrderManager` 订单管理模块
- 支付引导（系统浏览器跳转）
- 抢票成功桌面通知
- `order_update` WebSocket 事件

## [0.4.0] - 2026-06-20

### 新增 (Added)

- 高性能异步抢票引擎 `GrabEngine`
- `BiliHttpClient`（httpx HTTP/2）
- NTP 时间同步与精准倒计时
- 连接预热与设备指纹管理
- `prepare -> createV2` 异步流水线
- 实时日志组件 `LiveLog`
- 倒计时组件 `CountdownTimer`
- 抢票控制台页面 `Grab.tsx`

## [0.3.0] - 2026-06-20

### 新增 (Added)

- 演出浏览页面 `Shows.tsx`
- 演出详情与票档选择 `ShowDetail.tsx`
- 购票人列表获取
- 票档选择保存到 `config.json`

## [0.2.0] - 2026-06-20

### 新增 (Added)

- 扫码登录页面 `Login.tsx`
- QR 码生成与轮询 API
- Cookie 持久化到 `config.json`
- 登录状态检查与自动恢复
- 登录后菜单解锁

## [0.1.0] - 2026-06-20

### 新增 (Added)

- 基于 Tauri v2 的桌面应用框架
- React 18 + Ant Design 5 前端 Shell
- Bilibili 粉蓝配色主题
- Python FastAPI 引擎 sidecar
- `/health` 与 `/ws` 基础接口
- `engine_status`、`log_line`、`countdown_tick`、`grab_result`、`login_status` 事件模型
