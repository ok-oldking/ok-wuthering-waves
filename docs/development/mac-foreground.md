# Mac 前台运行

适用范围为 Apple Silicon、原生 Python 3.12、国际服客户端、简体中文、Asia 服、主显示器 1920×1080 全屏和已有登录状态。当前配置仅支持前台运行。不要在自动化期间移动鼠标或切换窗口。系统授权、账号验证、协议和其他弹窗由用户处理。

使用单独的虚拟环境和本地构建的 OK-Script，须包含 macos_capture_area 的 fullscreen 模式。Windows 的 requirements.txt 与安装器仍走原流程。以下命令在 OK-WW 根目录运行，将路径改为本地框架目录。

```sh
python3.12 -m venv .venv
source .venv/bin/activate
OK_SCRIPT_BUILD_VERSION=0.0.0+local python -m pip install '/path/to/ok-script[default,macos,ocr,qt]' opencv-python openvino OpenCC
python main.py enter
python main.py status
python main.py daily
```

- `enter` 也是默认入口。未运行时用 Launch Services 打开对应的应用包一次。已运行时只绑定同一进程。等待过场窗口消失、画面和焦点稳定，再由 AutoLoginTask 检查连接按钮和现有服务器。进入大世界后退出 OK-WW，保留游戏。
- `status` 通过指南读取活跃度、五个领取标记和自然波片，返回大世界。已用波片目标不在当前页时 used 为 None。
- `daily` 调用注册的 DailyTask。先查活跃度，满分且五档已领时直接返回 already_complete。未完成时仅支持已有培养目标配置，检查剩余预算和自然波片，跳过兑换、额外任务和补充波片。识别不确定时停止，先核查游戏状态再决定是否重新运行。
- `python main.py mcp` 显式启动仅监听本机的 MCP 服务。会先验证游戏前台，使用随机端口。仅在可信的本机使用。不要分享 logs/mcp 下的连接文件。失焦后需重新明确启动，工具调用不会自动恢复输入。
- 单独运行 `python tests/manual/mac_mcp_smoke.py` 可从空闲大世界检查服务握手、只读状态查询和关闭。不要同时运行另一个 OK-WW 进程。单元测试用 `python run_test.py tests/TestMacForeground.py`。Windows 采用项目 CI 方式，每个模块独立运行。

运行时需已授予屏幕录制与辅助功能权限，并保持其他触发任务关闭。主窗口必须处于前台，自动隐藏的标题栏必须完全收起。诊断证据位于本机 logs/mcp 对应运行目录。不要提交包含游戏画面或用户信息的文件。
