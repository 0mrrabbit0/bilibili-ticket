<div align="center">
  <h1>Bilibili 抢票助手</h1>
  <p>基于 Tauri v2 + React + Python FastAPI 的 B站会员购桌面抢票工具</p>
  <p>
    <img alt="version" src="https://img.shields.io/badge/version-0.6.0-1677ff">
    <img alt="tauri" src="https://img.shields.io/badge/Tauri-v2-FF6A00">
    <img alt="react" src="https://img.shields.io/badge/React-18-00A1D6">
    <img alt="python" src="https://img.shields.io/badge/Python-3.10+-2F855A">
    <img alt="license" src="https://img.shields.io/badge/License-MIT-6B7280">
  </p>
</div>

## 功能特性

- 🔍 **演出搜索** — 支持关键词或 `project_id` 搜索，查看票档与售卖状态
- 🎫 **智能抢票** — 多通道并发抢票，支持倒计时精准触发
- 🔄 **错误恢复** — 自动处理拥堵、售罄、限流、Token 过期等常见异常
- 🌐 **代理支持** — 支持 HTTP / SOCKS5 代理轮换，降低单 IP 限流风险
- 📋 **订单管理** — 实时查看订单状态、支付链接并支持取消
- 🔐 **QR 登录** — 扫码登录，Cookie 自动写入本地配置

## 技术架构

| 层级 | 技术栈 |
| --- | --- |
| 桌面壳 | Tauri v2 (Rust) |
| 前端 | React 18 + TypeScript + Ant Design |
| 后端 | Python FastAPI + httpx (HTTP/2) |
| 通信 | WebSocket 实时推送 |

## 环境要求

- Node.js 18+
- Python 3.10+
- Rust toolchain（rustup，用于 Tauri v2 编译）
- npm 或 pnpm

## 安装

```bash
# 1. 克隆仓库
git clone <repo-url>
cd bilibili-ticket

# 2. 安装前端依赖
npm install

# 3. 安装 Python 依赖
python3 -m pip install -r engine/requirements.txt

# 4. 复制配置模板
cp config.example.json config.json
```

## 启动方式

### 方式一：Tauri 桌面应用（推荐）

```bash
npm run tauri dev
```

这会同时启动：

- Vite 前端开发服务器（http://localhost:1420）
- Tauri 桌面窗口
- Python FastAPI 引擎（自动分配端口，由 Rust sidecar 管理）

### 方式二：纯前端开发（不启动引擎）

```bash
npm run dev
```

只启动 Vite 前端，用于调试 UI。不连接 Python 引擎，功能受限。

### 方式三：单独启动 Python 引擎

```bash
cd engine
python3 main.py --port 9527
```

手动启动后端引擎，适合调试 API 或无 Tauri 环境时使用。前端需要在 Vite 预览模式下手动连接 `http://127.0.0.1:9527`。

## 构建发布

### 前端构建

```bash
npm run build
```

输出到 `dist/` 目录。

### Python 引擎打包

```bash
cd engine
python3 -m pip install pyinstaller
pyinstaller --onefile --name bili-engine main.py
```

生成 `engine/dist/bili-engine` 可执行文件。

### Tauri 桌面应用打包

```bash
npm run tauri build
```

生成平台原生安装包（.msi / .dmg / .AppImage）。

## 配置说明

复制 `config.example.json` 为 `config.json`：

```bash
cp config.example.json config.json
```

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `cookie` | string | `""` | B站登录 Cookie，应用内扫码自动写入 |
| `project_id` | int | `0` | 演出项目 ID，在演出页选择后自动写入 |
| `screen_id` | int | `0` | 场次 ID |
| `sku_id` | int | `0` | 票档 ID |
| `pay_money` | int | `0` | 票价（分），选票后自动写入 |
| `count` | int | `1` | 购票数量（= 选中购票人数） |
| `buyer_id` | int/null | `null` | 主购票人 ID |
| `buyer_ids` | int[] | `[]` | 所有选中购票人 ID |
| `contact_tel` | string | `""` | 真实联系手机号（B站脱敏，需手动输入） |
| `sale_time` | string/null | `null` | 开售时间，格式 `"YYYY-MM-DD HH:MM:SS"` |
| `concurrency` | int | `3` | 并发抢票通道数，建议 3-5 |
| `proxies` | string[] | `[]` | 代理列表，如 `["http://ip:port", "socks5://ip:port"]` |
| `max_attempts` | int | `500` | 最大尝试次数 |
| `interval` | float | `1.0` | 重试间隔（秒） |

> ⚠️ `config.json` 包含敏感信息（Cookie、手机号），已在 `.gitignore` 中排除，请勿提交到版本控制。

## 项目结构

```text
bilibili-ticket/
├── src/                    # React 前端
│   ├── components/         # 通用组件
│   ├── pages/              # 页面组件
│   │   ├── Shows.tsx       # 演出搜索与选票
│   │   ├── ShowDetail.tsx  # 演出详情与配置
│   │   ├── Grab.tsx        # 抢票控制台
│   │   ├── Orders.tsx      # 订单管理
│   │   ├── Login.tsx       # QR 登录
│   │   └── Status.tsx      # 系统状态
│   ├── App.tsx             # 应用入口
│   └── styles.css          # 全局样式
├── engine/                 # Python 后端
│   ├── api/                # API 层
│   │   ├── auth.py         # 认证（QR 登录、Cookie）
│   │   ├── shows.py        # 演出搜索与票档
│   │   ├── grab.py         # 抢票引擎核心
│   │   └── orders.py       # 订单管理
│   ├── core/               # 核心模块
│   │   ├── client.py       # HTTP 客户端（HTTP/2、代理）
│   │   ├── fingerprint.py  # 设备指纹
│   │   ├── timing.py       # 精准计时
│   │   └── warmup.py       # 连接预热
│   ├── models/             # 数据模型
│   └── main.py             # FastAPI 入口
├── src-tauri/              # Tauri 桌面壳 (Rust)
├── docs/                   # 文档
├── config.example.json     # 配置模板
└── README.md
```

## 使用流程

1. 启动应用并扫码登录 B站账号
2. 在「演出」页搜索目标演出，选择场次和票档
3. 填写联系手机号并选择购票人，保存配置
4. 在「抢票」页确认配置并开始抢票
5. 抢票成功后跳转到「订单」页继续支付

## 抢票引擎工作原理

```text
开始
  ↓
连接预热（TCP/TLS 提前建立）
  ↓
加载购票人信息
  ↓
等待开售时间（精准倒计时）
  ↓
┌─── 抢票循环（最多 max_attempts 次）───┐
│                                       │
│  并发 N 路（concurrency 个 lane）     │
│  每路独立执行：                        │
│    1. POST /order/prepare → 获取 token │
│    2. POST /order/createV2 → 下单      │
│                                       │
│  任一路成功 → 取消其余路 → 返回订单号  │
│  全部失败 → 分析错误类型：             │
│    售罄 → 继续重试                     │
│    拥堵 → 短暂等待后重试               │
│    限流 → 退避 2-4s                    │
│    限购/登录失效 → 停止                 │
└───────────────────────────────────────┘
  ↓
成功 → Modal 弹窗通知 + 跳转订单页
```

## 高级配置

### 并发数

`concurrency` 控制同时发出的抢票请求数。更高的并发增加成功概率，但也增加被限流风险。建议值：

- 普通演出：3
- 热门演出：5
- 超热门：配合代理使用，可设 5-10

### 代理轮换

```json
{
  "proxies": [
    "http://proxy1:8080",
    "socks5://proxy2:1080"
  ]
}
```

每个并发通道轮换使用不同代理。无代理时所有通道使用直连。

## 错误处理

| 错误类型 | 引擎行为 |
|---------|---------|
| 库存不足 / 售罄 | 继续重试（间隔 interval） |
| 系统拥堵 | 短暂重试（0.3-0.8s） |
| 被限流 / 请求过快 | 退避等待（2-4s） |
| Token 过期 | 立即重新 prepare（0.2s） |
| 票价变化 | 自动更新价格后重试 |
| 限购 / 已有订单 | 停止并提示取消现有订单 |
| 登录失效 | 停止并提示重新登录 |
| 联系人信息缺失 | 停止并提示填写手机号 |

## 文档

- `docs/ARCHITECTURE.md` — 系统架构与模块职责
- `CHANGELOG.md` — 版本演进记录
- `CONTRIBUTING.md` — 协作与提交规范

## License

MIT
