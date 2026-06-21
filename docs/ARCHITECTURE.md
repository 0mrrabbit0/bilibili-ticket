# 架构设计

## 1. 架构总览

```mermaid
graph TB
    subgraph Frontend
        APP[React App]
        PAGES[Status / Login / Shows / Grab / Orders]
        COMP[components]
    end
    subgraph Rust
        TAURI[Tauri v2 Sidecar]
    end
    subgraph Python
        API[FastAPI]
        CORE[core]
        MODELS[models/events.py]
    end
    APP --> PAGES
    PAGES --> COMP
    APP -->|invoke get_engine_port| TAURI
    PAGES -->|REST + WebSocket| API
    API --> CORE
    API --> MODELS
    TAURI -->|spawn + monitor| API
```

## 2. 分层说明

### 前端层

- `src/App.tsx`：应用入口、导航与全局成功弹窗
- `src/pages/Status.tsx`：引擎在线状态
- `src/pages/Login.tsx`：二维码登录
- `src/pages/Shows.tsx` / `src/pages/ShowDetail.tsx`：演出搜索、票档和购票人配置
- `src/pages/Grab.tsx`：抢票控制台、实时日志、状态摘要
- `src/pages/Orders.tsx`：订单列表、支付链接与取消操作

### 桌面桥接层

- `src-tauri/src/main.rs`：窗口、插件和命令注册
- `src-tauri/src/sidecar.rs`：Python FastAPI sidecar 的端口分配、拉起与回收

### 后端引擎层

- `engine/main.py`：统一注册 REST / WebSocket 路由
- `engine/api/auth.py`：扫码登录、Cookie 保存、登录状态查询
- `engine/api/shows.py`：演出详情、购票人查询、配置写入
- `engine/api/grab.py`：抢票状态、并发抢票、代理轮换、倒计时与错误恢复
- `engine/api/orders.py`：订单会话管理与远程取消
- `engine/core/client.py`：HTTP/2 客户端与代理支持
- `engine/core/timing.py`：精准等待与时间同步
- `engine/core/warmup.py`：连接预热
- `engine/core/fingerprint.py`：设备相关参数生成
- `engine/models/events.py`：WebSocket 事件模型

## 3. 通信协议

### Tauri IPC

前端通过 `get_engine_port` 获取当前 Python 引擎监听端口。

### REST

- `/api/auth/*`：登录与状态恢复
- `/api/shows/*`：演出查询、购票人列表、票档配置保存
- `/api/grab/*`：启动、停止、状态查询
- `/api/orders/*`：订单列表、支付与取消

### WebSocket

统一事件信封为 `EventMessage(type, data, timestamp)`，当前主要事件：

- `login_status`
- `log_line`
- `countdown_tick`
- `grab_result`
- `order_update`

## 4. 抢票链路

```mermaid
sequenceDiagram
    participant FE as Grab.tsx
    participant API as GrabEngine
    participant CLI as BiliHttpClient
    participant BILI as Bilibili API

    FE->>API: POST /api/grab/start
    API->>CLI: prewarm()
    API->>BILI: buyer/list
    API->>API: precise_wait_until()
    loop each attempt
        API->>API: spawn N concurrent lanes
        par lane 1..N
            API->>BILI: order/prepare
            API->>BILI: order/createV2
        end
        API-->>FE: log_line / grab_result
    end
    API-->>FE: order_update
```

## 5. 配置与状态

`config.json` / `config.example.json` 中的主要字段：

- `cookie`
- `project_id`
- `screen_id`
- `sku_id`
- `pay_money`
- `count`
- `buyer_id`
- `buyer_ids`
- `contact_tel`
- `sale_time`
- `concurrency`
- `proxies`
- `max_attempts`
- `interval`

其中 `cookie` 和 `contact_tel` 属于敏感数据，不应提交到仓库。
