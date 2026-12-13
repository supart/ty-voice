# 从源码运行 TY Voice

本仓库保留 Windows 离线版的目录结构。日常配音可直接[下载整合包](README.md#下载整合包)。要修改源码，请在独立目录中操作，避免替换已有的个人配置。

## 复用 1.0 整合包

克隆项目后，在仓库根目录运行 PowerShell。将 `$bundle` 改为解压后的目录。下列命令只复制运行依赖和三个通用音色，目标已存在时停止。

```powershell
$bundle = 'D:\TY-Voice'
$parts = 'runtime', 'models', 'voices', 'tools\ffmpeg'
foreach ($part in $parts) {
    if (Test-Path -LiteralPath $part) { throw "已存在 $part" }
    if (!(Test-Path -LiteralPath (Join-Path $bundle $part))) { throw "整合包缺少 $part" }
}
New-Item -ItemType Directory -Path tools -Force | Out-Null
foreach ($part in $parts) {
    Copy-Item -LiteralPath (Join-Path $bundle $part) -Destination $part -Recurse
}
.\ty-tts.cmd doctor
.\ty-tts.cmd voices
.\ty-tts.cmd render --input ".\examples\留白.json" --out ".\TY配音"
```

第一次运行 `doctor` 时应识别显卡与模型。示例用时 16 秒，在本机验证的第 7 至 12 秒没有旁白。不同设备的生成时长可能有变化，先检查 `status` 与 `conflicts`，再把人声放进剪辑软件。

## 自备依赖

| 相对路径 | 1.0 使用的文件 |
| --- | --- |
| `runtime/python.exe` | Python 3.11.9 Windows x64 独立环境，含 PyTorch 与 torchaudio 2.7.1+cu128、voxcpm 2.0.3。[versions.txt](versions.txt) 是版本记录。 |
| `models/VoxCPM2/` | 从 [ModelScope](https://www.modelscope.cn/models/OpenBMB/VoxCPM2) 或 [Hugging Face](https://huggingface.co/openbmb/VoxCPM2) 获取原版模型。按[七个运行文件的校验值](model-sha256.txt)核对目录层级与版本。 |
| `tools/ffmpeg/ffmpeg.exe` | Windows FFmpeg 可执行程序及对应动态库。 |
| `voices/` | 缺少预设时，准备好前面三项后用下方命令在本机生成。 |

```powershell
.\runtime\python.exe -I -B -X utf8 .\build\presets.py
.\ty-tts.cmd voices
```

1.0 使用 `-I` 隔离运行，依赖需在该解释器可用的包路径中。整合包已在 Windows RTX 4090 上验证。手工从零组装环境的步骤尚未在全新机器上验证。依赖与许可说明见[第三方组件](第三方组件.txt)。

## 修改与调试

`engine/main.py` 处理参数和 JSON 输出，`engine/synth.py` 负责音色与推理，`engine/timeline.py` 管理发音、波形缓存、时间轴和 SRT。`engine/install.py` 会把 [Skill](skill/ty-tts) 注册到当前用户目录。只测试命令行时无需安装。要在 Codex 中切换到这个副本，运行 `00_安装Codex技能.cmd`，再打开新会话。移动目录后需要重新注册。

可用当前终端的 `TY_VOICE_HOME` 指向独立的个人音色测试目录。不要将用户录音、模型权重、生成缓存或本机 `location.txt` 提交到仓库。

## English quick start

Run the first PowerShell block in a fresh checkout with `$bundle` pointing at the extracted Windows bundle. It copies the four runtime directories, runs diagnostics, lists voices and renders a 16-second example. Registration is optional for CLI use. For a manual setup, match the paths and versions in the table and generate the three presets with the second command block. The version list describes the tested bundle. A clean manual installation on another machine has not been verified.
