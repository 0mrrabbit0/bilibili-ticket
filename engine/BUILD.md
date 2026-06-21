# Python 引擎打包说明

## 使用 PyInstaller 打包为单文件可执行

```bash
python3 -m pip install pyinstaller
cd engine
pyinstaller --onefile --name bili-engine main.py
```

打包完成后会在 `engine/dist/` 下生成 `bili-engine`（或 Windows 下的 `bili-engine.exe`）。

## 作为 Tauri sidecar 的接入思路

1. 将生成的可执行文件放到 Tauri sidecar 可读取的位置。
2. 在 Rust sidecar 管理逻辑中优先检测打包后的引擎可执行文件。
3. 开发环境继续使用 `python3 main.py --port <port>`，发布环境切换到单文件 sidecar。
