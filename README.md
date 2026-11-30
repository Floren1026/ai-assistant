# Just A Rather Very Intelligent System

[项目仓库](https://github.com/Floren1026/ai-assistant)

本仓库提供 Windows 启动脚本、音频修复和对话自动恢复。安装所需的中文包、桌面客户端与基础教程见文末致谢。将后端解压到本仓库的 `vtuber` 目录。

1. 在 `vtuber` 中执行 `uv sync --locked --python 3.10`，然后执行 `uv pip install edge-tts==7.4.1`。
2. 从本仓库根目录运行 `git -C vtuber apply ../vtuber-audio.patch ../vtuber-history.patch`，再运行 `git -C vtuber/frontend apply ../../vtuber-brand.patch`。将 FFmpeg 的 `ffmpeg.exe` 放到本仓库的 `.vtuber-tools` 目录，或把 FFmpeg 加入 Windows PATH。
3. 在 `vtuber/conf.yaml` 里配置自己的模型地址、模型名和密钥。中文发布包自带 SenseVoice 模型，默认使用 Edge TTS。可在角色提示中补充「你的回复会由应用合成为语音并播放。用户请你说一段话时，直接自然地回答即可。」
4. 双击 `start-vtuber.bat` 启动后端。安装并打开官方桌面客户端，连接 `ws://localhost:12393/client-ws`。也可以在浏览器中打开 `http://localhost:12393/`。

本地配置、密钥、聊天记录、模型、运行环境和官方安装包均保留在本机。

客户端连接时自动恢复当前角色最近有消息的对话。点击「＋」仍可开始新对话。

待办面板需要先应用 `git -C vtuber apply ../vtuber-tasks.patch`，再运行 `python apply-brand.py` 并重启后端。页面右上角「待办事项」可查看语音日程、添加待安排事项、标记完成或重新打开。播报后的日程仍会保留，直到手动完成。

启用语音提醒需要应用 `vtuber-reminders.patch` 和最新版 `vtuber-history.patch`，再用 `start-vtuber.bat` 启动。可以说「明天晚上八点我要交报告」或「每天 08:30 提醒我吃药」。日程保存在本机 SQLite；到点后，后端通过已连接的客户端主动播报。离线时保留待播提醒，重连后补播。说「查看提醒」可获取编号，说「取消提醒 1」可取消。

安排日程后可以回复「普通」「重要」或「非常重要」。默认提前 10 分钟，重要事项提前 1 小时和 15 分钟，非常重要的事项提前 1 天、1 小时和 15 分钟。单次任务在最后一次提醒发出后进入已完成，每日任务继续安排下一次。

安装桌面客户端到本仓库的 `vtuber-desktop` 目录后，先退出客户端，再从仓库根目录运行 `python apply-brand.py`。脚本会更新网页、桌面客户端内的标题及后端显示名称，并将前端的项目链接指向本仓库。Windows 安装程序和卸载项仍使用原发行包的名称。

## 致谢

感谢 Open-LLM-VTuber 项目及其贡献者。本部署使用其 [v1.2.1 中文包和 Windows 客户端](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber/releases/tag/v1.2.1)。如需准备 Windows 依赖，可查阅[上游基础教程](https://docs.llmvtuber.com/docs/quick-start/)。

上游组件的许可见[前端许可](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber-Web/blob/main/LICENSE)和[后端许可](https://github.com/Open-LLM-VTuber/Open-LLM-VTuber/blob/v1.2.1/LICENSE)。
