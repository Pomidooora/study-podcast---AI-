# Study Podcasts · AI 复习播客

**中文：** 将大学复习笔记转换为可编辑的学习播客，支持双主持人问答、主动回忆停顿、Kokoro 本地语音、音频导出，以及通过免费分享链接和独立账号在多设备使用。

**English:** Turn university revision notes into editable study podcasts with two-host Q&A, active recall pauses, local Kokoro voices, audio exports, and multi-device access through free sharing links and separate user accounts.

> GitHub stores the source; it does not run the podcast generator. 手机和朋友可以通过分享网址使用，但提供网站的电脑必须开机、联网并运行程序。免费临时网址不是永久云服务器。

![Study Podcasts login](docs/login.png)

## 中文快速开始

### 在自己的电脑运行

1. 安装 **Python 3.12（64位，推荐）**、**FFmpeg** 和语音引擎。FFmpeg需同时提供 `ffmpeg.exe`、`ffprobe.exe`；将其所在文件夹加入 PATH，或者把两个文件放在程序根目录。
2. 在 GitHub 点击 **Code → Download ZIP**，解压。Windows 双击 `start.bat`；macOS/Linux 运行 `./start.sh`。
3. 浏览器打开 **http://127.0.0.1:8765**，保持终端窗口运行。首次安装 Python 依赖需要联网，不会自动下载大模型。
4. 试用 `samples/management-notes.md`：上传笔记 → 生成并编辑脚本 → 生成音频 → 播放和导出。

原来已能运行的用户：升级前备份 `data/`，覆盖源码，保留自己的 `.venv/`、`models/`、FFmpeg和数据目录。不要将这些私人/大文件上传GitHub。

### 推荐自然语音 Kokoro

下载前说明：ONNX模型约 **311 MiB**，声音包约 **27 MiB**，运行依赖另计；CPU可运行，建议至少 **1–2 GB 可用内存**及数GB磁盘空间。模型不包含在源码仓库中，不会在启动时自动下载。

先运行一次 `start.bat` 创建环境，然后在程序目录打开命令提示符，依次执行：

```bat
.venv\Scripts\python.exe -m pip install -r requirements-kokoro.txt
.venv\Scripts\python.exe setup_kokoro.py --download
```

重启后，在第3步选择 Kokoro，确认已完成安装，并试听两个声音。macOS/Linux把 `.venv\Scripts\python.exe` 换成 `.venv/bin/python`。

也可安装 eSpeak NG 作为基础语音引擎，体积小但声音较机械。FFmpeg只处理音频，不能代替语音引擎。

### 免费分享给手机或朋友

已能在本机生成音频后，参照 [免费分享操作说明](ONLINE_START_ZH.md)：

1. 从 [Cloudflare 官方发布页](https://github.com/cloudflare/cloudflared/releases)下载适合电脑的 cloudflared。常见Windows x64版文件名为 `cloudflared-windows-amd64.exe`，改名为 `cloudflared.exe`，放在 `share-online.bat` 旁边。
2. 双击 `share-online.bat`，首次创建网站用户名和至少12位密码。
3. 输入 `y` 确认开始分享，等待窗口显示 `Website URL: https://…trycloudflare.com`。
4. 手机和朋友打开这个地址登录。`manage-users.bat` 用来创建朋友账号或重置密码。

分享启动器关闭外部付费API。你的电脑承担计算、电力和网络；Cloudflare中转流量。临时链接会随重启变化，停止进程后失效；没有可用性保证。网站数据保存在 `data-online/`，旧本地项目仍在 `data/`。初次分享不会把旧本地笔记自动分配给任何新账号。

## 功能与限制

| Feature / 功能 | Behavior / 行为 |
|---|---|
| Notes / 输入 | PDF、DOCX、UTF-8 TXT、Markdown、粘贴；扫描/低文本PDF逐页警告，无内置OCR |
| Modes / 模式 | Solo Lecture、Two-Host Q&A、Rapid Revision、Active Recall（回答前静音3–6秒） |
| Editing / 编辑 | 完整脚本、章节编辑和单独重新生成；严格脚本格式和精确定义检查 |
| Voices / 语音 | Kokoro双英语声音或eSpeak NG；速度、试听、发音替换词典 |
| Exports / 导出 | MP3、M4A（FFmpeg支持时）、章节MP3、TXT/Markdown、M3U、ZIP |
| Saved projects / 保存 | SQLite与本机文件；旧音频历史可找回，返回保存不会清空已完成音频 |
| Playback / 播放 | 播放/暂停、章节切换、±15秒、速度、循环、当前浏览器的位置恢复 |
| Sharing / 分享 | 邀请制账号、项目/文件/任务隔离、密码修改、串行生成队列 |

**Offline baseline** 不需要LLM，保留源文并包装成复习提示，但不会智能压缩、自动翻译或保证目标时长；其Rapid Revision模式也以保留内容为主。智能整理可选Ollama，需管理员自行安装并评估模型大小；在线模式须显式设置 `STUDY_ENABLE_OLLAMA=1`。不会自动下载LLM。

本地模式可选OpenAI兼容脚本API，通过服务器环境变量 `STUDY_API_KEY`、`STUDY_API_BASE` 配置；笔记会离开电脑并可能收费，用户必须勾选同意。推荐免费分享启动器强制关闭此功能。中英混合解释/中文语音需要额外模型和依赖，本次发布未验证，详情见[脚本与语音说明](docs/USAGE.md)。

AI输出必须与原始笔记核对，程序不能保证完全消除幻觉。复杂PDF、图表、方程与DOCX布局需要人工检查。

## English quick start

Install Python 3.12 (recommended), FFmpeg including ffprobe, and either eSpeak NG or the optional Kokoro runtime/model. Run `start.bat` on Windows or `./start.sh` on macOS/Linux, then open `http://127.0.0.1:8765` on the same computer.

For natural English voices, install `requirements-kokoro.txt` in the created virtual environment and explicitly run `setup_kokoro.py --download` after reading the size notice above. No model weights are bundled.

To share from your own computer, install the official cloudflared binary, run `share-online.bat`, create an account, and use the printed HTTPS URL. Visitors need only a browser and their own invited account. Keep the host computer on and connected. Quick Tunnel URLs are temporary and change on restart; this is not an always-on cloud deployment. See [sharing instructions](ONLINE_START_ZH.md).

The offline script baseline preserves source content rather than intelligently summarizing it. Optional Ollama supports local AI rewriting; optional API mode sends notes to the configured provider and may cost money. External API mode is disabled by the free sharing launcher.

## Privacy, storage and operating limits

- Personal notes, account database, generated audio and model files are excluded by `.gitignore`. GitHub's manual file uploader does not apply `.gitignore`; check files before uploading.
- In sharing mode, visitors' notes travel over the HTTPS tunnel to the host computer. Users are isolated at the application level; the host computer's owner can manage all files on that computer. Files are not encrypted at rest.
- Sharing defaults: 20 projects and 2 GiB files per account; one queued/running task per user; eight queued/running tasks globally; one generation worker. Estimated audio above 45 minutes must be split. Small-group use, not unrestricted high-concurrency hosting.
- Keep one app process; jobs are marked interrupted after a restart, while completed projects/audio remain. Important exports should be backed up. Old local projects remain private and are not automatically imported into online accounts.
- Browser resume is per browser/origin. A new temporary hostname may require signing in and selecting the saved project again. Host files are unaffected by the URL change.

## iPhone / AirPods

Export MP3/M4A to a native player with Repeat One, or import through macOS Music and sync using Finder. Saving an MP3 in Files does **not** automatically add it to Apple Music. [iPhone workflow](docs/IPHONE.md).

Browser background audio and Media Session controls vary by device. Physical iPhone/AirPods compatibility has **not** been tested.

## Validation

```bash
python tests/run_checks.py
```

Requires app dependencies and FFmpeg. The local/online suites run in separate processes. The export test deliberately substitutes a PCM test tone for TTS: it checks pipeline/encoding/metadata, not voice quality. No large models or paid APIs are needed by the test suite. Browser smoke tests require Playwright/Chromium separately. [Validation details and limitations](docs/TESTING.md).

## License and references

Independent application code: [MIT License](LICENSE). Models, system tools and dependencies retain their own terms. [Third-party notes](docs/THIRD_PARTY.md).

Narrator by MattiaAlessi was consulted as a local-TTS feature reference: https://github.com/MattiaAlessi/Narrator . No upstream application implementation was copied. [Original project evaluation](docs/REPOSITORY_REVIEW.md).
