# 免费分享操作说明

电脑运行程序，手机和朋友只打开网址。需要提供网站的电脑保持开机、联网；免费临时链接不是永久云服务器。

## 更新已能运行的 Windows 版本

关闭程序，备份 `data`。将新源码覆盖到原来包含 `start.bat` 的文件夹，保留原来的 `.venv`、`models`、`data`、`ffmpeg.exe` 和 `ffprobe.exe`。`app` 应合并到原来的 app，不要套成 app/app。不需要重新下载已准备好的 Kokoro 模型。

## 第一次分享

1. 访问 https://github.com/cloudflare/cloudflared/releases 。常见的Windows 64位电脑下载 `cloudflared-windows-amd64.exe`，改名为 **cloudflared.exe**。
2. 将其放在 **share-online.bat同一层**，不要放进app。
3. 双击share-online.bat。首次创建用户名（3–40位小写字母/数字等）和至少12位密码。输入密码时窗口不显示字符，这是正常的，输完按回车。
4. 出现 `Start sharing now? [y/N]` 时，输入y，按回车。此时才创建临时公网隧道。
5. 等待显示 `Website URL: https://…trycloudflare.com`。手机和电脑浏览器使用这个完整地址登录。
6. 保持黑色窗口运行；按Ctrl+C停止。关机、休眠或断网也会让网址失效。

运行分享脚本时，不需要另外打开start.bat。端口默认8766，避免与原来本地8765冲突；不要同时打开两份分享脚本。

## 给朋友创建独立账号

双击manage-users.bat，选择create，输入朋友使用的用户名和初始密码。朋友登录后可点“修改密码”。reset重置已有账号密码，list查看用户名。不开放公众自行注册，不要让朋友共用你的账号。

## 文件在哪里

- 旧本地项目：data/，保留不动。
- 网站账号和项目：data-online/，初次使用为空，不自动导入旧本地笔记。
- 模型：models/，可复用原来的安装。

生成成功后自动保存，可在左侧项目列表和第4步历史版本中找回。临时网址重开会变化，但电脑上的这些文件不会因此删除。新网址属于新浏览器来源，可能需要重新登录和选择项目。重要音频建议下载备份。

共享笔记通过HTTPS隧道发到你这台电脑，流量经过Cloudflare；朋友通过应用只能看自己的项目，电脑主人仍能管理磁盘中的全部数据。免费启动器强制关闭付费外部API，不会租服务器、购买域名或自动下载LLM。

## 想用较固定的免费地址

可自行安装Tailscale个人免费方案并配置Funnel。运行 `tailscale funnel 8766`，按提示批准后，会给出设备的HTTPS地址。然后在程序目录的另一个命令窗口运行：

```bat
.venv\Scripts\python.exe share.py start --url https://这里替换为实际获得的地址.ts.net
```

两个窗口都要保留。此模式只启动应用，不启动cloudflared。设备或tailnet名称变化可能改变地址；Funnel有带宽等限制，不能当成无限量永久云服务。

Cloudflare官方说明：https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/
Tailscale官方说明：https://tailscale.com/docs/features/tailscale-funnel

以上外网连接在本次发布环境未实测。软件的回环地址启动测试不代表你的校园/公司/家庭网络一定允许隧道。

## 排错

- 找不到cloudflared：确认它叫cloudflared.exe，和share-online.bat同层。
- 找不到FFmpeg：确认ffmpeg.exe和ffprobe.exe在程序根目录，或其文件夹已加入PATH。
- 手机打不开：使用窗口中的HTTPS地址，不是localhost或127.0.0.1；检查电脑和分享窗口还在运行。
- 密码输入看不到：窗口不回显，正常输入后按回车。
- 分享窗口报错：复制最后几行错误，不要把密码贴出来。
- 手机锁屏或AirPods：网页行为因iOS而异，可靠收听可下载到原生音频播放器。没有真实设备验证。
