# 🎙️ 小爪完整版 A2.5 · 推荐日常固件

[回硬件首页](../README.md) · [下载这块板的语音 BIN](https://github.com/hanghang0321/LittlePaw-Firmware/releases/download/v1.0.0/LittlePaw-Full-A2.5-Voice-0x0.bin) · [下载 Windows 控制台](https://github.com/hanghang0321/LittlePaw-Console/releases/download/v1.0.0/LittlePaw-Console-Windows-x64.exe) · [其他系统](https://github.com/hanghang0321/LittlePaw-Console/releases/tag/v1.0.0)

**先做自检，后装声音。** 这里的 v1.0.0 是配合本硬件的首板验证版，包含了引导程序、分区表、日常语音应用和模型。可与同目录的校验表一起离线使用。还没有在实物新板上完成通电和声学验证。

| 什么时候用 | 选哪个 |
| --- | --- |
| 第一次上电检查 | 按[原版首板自检手册](../hardware/工程与验证/首板自检/首板点亮.md)操作。工装文件为 `LP-A25-LIGHT-0x0.bin` |
| 自检通过，想用它说话 | 选本目录的 [LittlePaw-Full-A2.5-Voice-0x0.bin](https://github.com/hanghang0321/LittlePaw-Firmware/releases/download/v1.0.0/LittlePaw-Full-A2.5-Voice-0x0.bin)。无需另外写入工装或其他分区 |
| 已装过这版，只换网络 | 在日常程序运行时长按 BOOT 重新配网，跳过刷写 |

### 🪄 用电脑和手机让它开口

1. 打开[小爪控制台](https://github.com/hanghang0321/LittlePaw-Console)，在「固件与配网」选择 **完整版 A2.5**。Windows 版本内置同一份镜像，确认实物和串口后写入。手动刷写请看[完整步骤](https://github.com/hanghang0321/LittlePaw-Firmware/blob/v1.0.0/docs/FLASH.md)。两款小爪的 USB 标识相同，务必核对板型。
2. 写入从 **0x0** 开始，使用 16 MB Flash、DIO、40 MHz。会覆盖原固件和配网区，需要保留时先备份。写入校验完成后若没自动启动，松开 BOOT，再点按 RESET。
3. 蓝色光点沿七灯灯环移动，热点名以 `LittlePaw-Full-` 开头。日常程序启动后如需重新配网，按住 Key4 约 4 秒再松开。 Key4 是 BOOT，Key5 是 RESET。按键说明只适用于日常语音固件。
4. 在电脑上创建独立设备、配置自己的模型服务，保留配网二维码。「固件与配网」里的「读取配网码」给出本次热点的 12 位临时密码。
5. 手机连小爪热点，保持连接，扫描控制台设备二维码，选择家里的 2.4 GHz Wi-Fi。若不自动弹出，手动打开 `http://192.168.4.1/`。二维码带有设备凭据，不要公开。配好网后保持控制台运行。

### 🔎 核对文件

- 文件长 6,645,061 字节，SHA-256 为 `57902e8c61027dd967a5af8f6d9edb77b3da527c626b8dd5e1622db8a14187d4`。
- 在硬件仓库根目录运行 `python software/verify.py`，可离线核对文件、板型和空白配网区。原有硬件文件可继续使用 `python verify.py` 核对。
- [版本固定的固件工程](https://github.com/hanghang0321/LittlePaw-Firmware/tree/v1.0.0/full) · [本板镜像报告](https://github.com/hanghang0321/LittlePaw-Firmware/blob/v1.0.0/verification/full.json) · [完整固件发布页](https://github.com/hanghang0321/LittlePaw-Firmware/releases/tag/v1.0.0) · [控制台源码](https://github.com/hanghang0321/LittlePaw-Console)
- 原创应用使用 [MIT](LICENSE-MIT.txt)。[第三方与模型许可](Firmware-Notices.txt) 随镜像提供。硬件原始资料和工装的许可见[硬件声明](../NOTICE.md)。
