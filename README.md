# Windows AI 管家

## Open-LLM-VTuber 桌面版

本仓库提供 Windows 启动脚本和音频修复。官方中文包和桌面端从 [v1.2.1 发布页](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber/releases/tag/v1.2.1) 获取，后端解压到本仓库的 `vtuber` 目录。

1. 在 `vtuber` 中按 [官方教程](https://docs.llmvtuber.com/docs/quick-start/) 执行 `uv sync --locked --python 3.10`，然后执行 `uv pip install edge-tts==7.4.1`。
2. 从本仓库根目录运行 `git -C vtuber apply ../vtuber-audio.patch`。将 FFmpeg 的 `ffmpeg.exe` 放到本仓库的 `.vtuber-tools` 目录，或把 FFmpeg 加入 Windows PATH。修复让 Edge TTS 输出的 MP3 可以直接解码为前端所需的 WAV。
3. 在 `vtuber/conf.yaml` 里配置自己的模型地址、模型名和密钥。中文发布包自带 SenseVoice 模型，默认使用 Edge TTS。可在角色提示中补充「你的回复会由应用合成为语音并播放。用户请你说一段话时，直接自然地回答即可。」
4. 双击 `start-vtuber.bat` 启动后端。安装并打开官方桌面客户端，连接 `ws://localhost:12393/client-ws`。也可以在浏览器中打开 `http://localhost:12393/`。

本地配置、密钥、聊天记录、模型、运行环境和官方安装包均保留在本机。

第一阶段本地任务原型，使用 Python 自带的 Tkinter 和 SQLite，无第三方依赖。

## 启动

安装包含 Tkinter 的 Python 3.9 或以上版本，在本目录运行：

```powershell
python butler.py
```

也可以双击 `start.bat`。任务存储在同目录的 `butler.sqlite3` 中，使用电脑本地时间。

## 已实现

- 新增任务并指定计划时间，任务重启后保留。
- 查看任务、标记完成、推迟十分钟。
- 程序运行时弹窗提醒；重启时检查尚未提醒的逾期任务。

## 当前边界

已接入 AI 文字聊天，尚未接入自动保存规划、语音、系统托盘、系统通知或开机启动。关闭窗口即退出，关机和休眠时不提醒。弹窗关闭后不会重复提醒，需手动推迟才能再次提醒。

## AI API 设置

点击“AI 接口设置”，选择 DeepSeek、Ollama（本地）或自定义兼容 API，填写基础地址、模型名称和 API Key，保存后在底部输入框聊天。自定义选项支持采用 OpenAI Chat Completions 协议的服务，不支持直接填写 Claude 原生 Messages 或 Gemini 原生接口。基础地址末尾自动追加 `/chat/completions`，也可以直接填写完整聊天地址。

- DeepSeek 预填地址和模型，可按账号实际权限修改。
- Ollama 需要先安装、启动服务并下载模型，填写本机已有模型名，密钥可留空。
- 密钥仅保存在内存，重启后重新填写；非密钥配置保存在 `ai_config.json`。
- 最近十轮成功对话会随下次请求发送至配置的接口；不自动发送任务列表，不保存聊天历史到磁盘。
- “新对话”或保存接口设置会清空模型上下文。请求在后台线程执行，最长等待约 90 秒；失败不会自动重试。
- 当前 AI 只能聊天和提出建议，不能直接创建、修改任务或提醒，请使用任务按钮保存。

协议参考：[DeepSeek](https://api-docs.deepseek.com/)、[Ollama](https://docs.ollama.com/api/openai-compatibility)。

## 后续实现顺序

1. 接入模型 API 和工具调用，实现文字聊天及任务提取。
2. 将任务与日程分表，增加耗时、截止时间、作息设置与冲突检测，确认后保存规划。
3. 增加系统托盘和 Windows 通知。
4. 接入中文语音识别与播报。

API 密钥应保存在环境变量或本地私有配置中，不提交到版本控制。
