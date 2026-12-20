![小爪完整版 A2.5，七彩灯环与圆筒式语音盒。图为工程模型渲染。](docs/cover.png)

# 🐾 小爪完整版 · 会亮灯的桌面语音盒

圆圆的机身里，藏着**两颗麦克风、七颗彩灯和五个按键**。想试试接屏幕、相机，或者把语音项目装进一个能自己打印的外壳？这一版都留好了位置。

[**📦 下载完整工程**](https://github.com/hanghang0321/LittlePaw-Full/releases/download/A2.5/LittlePaw-Full-A2.5-Hardware.zip)　·　[嘉立创三件套](https://github.com/hanghang0321/LittlePaw-Full/releases/download/A2.5/LittlePaw-Full-A2.5-JLC.zip)　·　[外壳打印包](https://github.com/hanghang0321/LittlePaw-Full/releases/download/A2.5/LittlePaw-Full-A2.5-Print.zip)　·　[🪶 看更小的 Mini](https://github.com/hanghang0321/LittlePaw-Mini)

> **第一次来，先打开离线小手册。** 完整解压工程，打开 `hardware` 里的 `A2.5-先看这里.html`。无需先安装电路设计软件。只看电路也可以直接读[原理图 PDF](hardware/工程与验证/PCB/LittlePaw-A2.5-Schematic.pdf)。

**当前进度**　A2.5 是参照[微雪 ESP32-S3-AUDIO-Board](https://docs.waveshare.net/ESP32-S3-AUDIO-Board/)公开资料重新设计的四层工程样板。布线、部分器件和供电有调整，原板内部层数未经切片确认。本版已做文件检查和数字试装，尚未实物打样、打印或通电。硬件包中保留硬件和灯环自检程序，配套日常语音固件已单独提供。

## 🎙️ 让小爪开口说话

**[下载完整版 A2.5 推荐语音固件](https://github.com/hanghang0321/LittlePaw-Firmware/releases/download/v1.0.0/LittlePaw-Full-A2.5-Voice-0x0.bin)**　·　[Windows 控制台，内置镜像](https://github.com/hanghang0321/LittlePaw-Console/releases/download/v1.0.0/LittlePaw-Console-Windows-x64.exe)　·　[其他系统](https://github.com/hanghang0321/LittlePaw-Console/releases/tag/v1.0.0)

第一次上电，请先按[原版工装手册](hardware/工程与验证/首板自检/首板点亮.md)做硬件自检。通过后，再到 [software](software) 使用这一版的语音程序。原硬件压缩包仍按发布时的内容保留。日常程序从 `0x0` 写入，会覆盖配网区。换 Wi-Fi 时不用重刷。

[配网和按键说明](software/README.md)　·　[校验值](software/SHA256SUMS.txt)　·　[本板固件源码](https://github.com/hanghang0321/LittlePaw-Firmware/tree/v1.0.0/full)　·　[控制台源码](https://github.com/hanghang0321/LittlePaw-Console)

## 🧭 先认认小爪的正反面

![USB-C 朝上。正面有五键、TF 卡、两个排线座、排针与双麦。背面有七颗彩灯、主电池、后备电源和喇叭座。](docs/board-guide.png)

[放大看正面](hardware/工程与验证/PCB/3D/LittlePaw-A2.5-top.png) · [放大看背面](hardware/工程与验证/PCB/3D/LittlePaw-A2.5-bottom.png) · [下载装好元件的主板 STEP](hardware/工程与验证/PCB/3D/LittlePaw-A2.5-assembled.step)

两处都写着「18」时，看外形最容易分清。**能数到两排金属针的是 P1，能插扁平排线的是 J6。**

| 看板上的位置 | 它做什么 | 什么时候装 |
|:--|:--|:--|
| P1 · 靠近双麦 | 2 × 9 共 18 根弯针，供扩展和调试 | C706890，分板后从正面另焊，弯脚朝双麦 |
| J6 · 中央靠 USB 一侧 | 18 芯屏幕排线座 | 座子随贴片装，接屏时金手指朝下 |
| J3 · J6 下方 | 24 芯相机排线座 | 座子随贴片装，先锁好排线再装上盖 |
| TF1 · 左侧 | 单数据线 TF 卡槽 | 自检时先不插卡 |

> **先给两个长得很像的白色插座贴标签。** 背面 J1 是主电池，**1 负、2 正**。H3 是喇叭，**1 正、2 负**，两个端子均不得接地。Mini 的喇叭线序相反。按原理图和实物脚号逐线核对，不要凭插头能不能插进去判断。J9 是后备电源，第一次测试留空。

## 🧩 把图纸变成第一块板

把 `LittlePaw-Full-A2.5-JLC.zip` **只解压一层**，或打开工程里的 [上传嘉立创](hardware/上传嘉立创)。只用下列三个文件，里面的 Gerber 保持压缩状态，CSV 保持原样。

| 嘉立创页面 | 选哪个文件 | 预览时核什么 |
|:--|:--|:--|
| PCB 制板 | [LittlePaw-A2.5-SMT80-Gerber.zip](hardware/上传嘉立创/LittlePaw-A2.5-SMT80-Gerber.zip) | 80 × 80 mm 方框，只有一块圆形主板 |
| BOM 物料表 | [BOM.csv](hardware/上传嘉立创/BOM.csv) | 买哪些零件，共 75 个料号 |
| CPL 贴片坐标 | [CPL.csv](hardware/上传嘉立创/CPL.csv) | 零件放在哪儿，共 231 处，正面 110、背面 121 |

- **留着外框。** 成品板约 57.63 × 56.54 mm。外框方便机器夹持，用四座 4.20 mm 实心桥连接。事先约好贴片后由谁用治具铣开，切勿手掰。无需再拼板。
- **一定选整框坐标。** `PCB/SMT` 和 `PCB/Fabrication` 是用于工程比对的无框单板，原点不同。底面不用自己翻转。如果预览里整批零件移位，先停下核对。
- **让工厂先回传预览。** 带上[工厂备注与层压说明](hardware/嘉立创工厂备注与层压说明.md)、[分板图](hardware/工程与验证/分板/四桥分板定位图.pdf)和[物料对照表](hardware/工程与验证/用料/选料与采购核对.csv)，逐件复核方向、备料与替代方案。

<details>
<summary>🔍 展开看四层顺序和钻孔工艺</summary>

FR-4，成品厚 1.20 mm，沉金，绿油白字。由正面向背面依次压合，两张内层均为正片，不能反相。

| L1 · GTL | L2 · G1 | L3 · G2 | L4 · GBL |
|:--|:--|:--|:--|
| 正面器件、信号、射频、USB | 数字地与模拟地分区、局部电源 | 电源、局部地、信号 | 背面器件、信号 |

普通机械贯通孔，过孔双面盖油。没有盲埋孔、盘中孔或激光微孔。J2 四个固定槽要金属化。请工厂按实际材料复算射频和 USB 阻抗，先确认结果再下单。

</details>

## 🧁 打印一个圆圆的小窝

标准机身外径 **58 mm**。打开 [Print](hardware/工程与验证/Case/Print)，七个文件各打一件。另备喇叭、线束、螺柱和紧固件。喇叭参考外廓为直径 40 mm、高 20.5 mm，先按实际尺寸和功率核对。[打印参数与五金清单](hardware/工程与验证/Case/打印和装配.md)

| 件号 | 准备什么 | 装的时候留意 |
|:--|:--|:--|
| 01 | 圆筒，浅色 PETG | 先装柱子和朝下的喇叭，走线留给 H3 |
| 02 | 导光圈兼托盘，半透明 PETG | 清理六处让位，灯面向下，侧键、拨杆和 USB 对孔 |
| 03 | 乳白或透光上盖 | 两个拾音孔对准麦克风，别用胶堵住 |
| 04 | 底部出音格栅 | 82 个孔朝外，给振膜留出活动空间 |
| 05A、05B、05C | 三只 TPU 软脚 | 薄胶固定，避免挡住出音孔 |

[Options](hardware/工程与验证/Case/Options) 里是替换件。想从盖子上方接排针，就用 03H 替换 03。想把托盘和导光圈分开打印，就用 02A 和 02B 一起替换 02。保持毫米、100% 比例和文件原方向。先无电池试装。

## 🌈 收到板，怎样看见第一圈光

- [ ] **先检查。** 按[分板核对单](hardware/工程与验证/分板/分板核对单-双页.pdf)确认分板、焊点和方向。J1、J9、H3、相机、屏幕和 TF 卡先都留空。
- [ ] **再测电。** 排除短路后只用一路限流 USB。拨杆关掉时 USB 仍可供电。网名 `3V3` 的设计标称值是 **3.42 V**。按[首板点亮手册](hardware/工程与验证/首板自检/首板点亮.md)实测供电边界，禁用自动写 eFuse。出现异常立即断电。
- [ ] **只给全新的 A2.5 空白板烧录自检。** 空白板上电不会自己跑彩虹。USB 朝上时，右上靠近 USB 的 Key5 是复位，旁边的 Key4 是下载键。写入前核对型号、镜像、容量和目标端口，切勿刷到现用设备。
- [ ] **看灯也看串口。** 程序先逐灯点亮，然后显示红、绿、蓝和彩虹，最后显示诊断结果。一次约 15 秒。全绿只表示本轮检查通过，录放音、无线、充电和外设仍需[另行验收](hardware/工程与验证/复核/电气/电气独立核查与首件验收.md)。

**先别急着装电池。** R84 为固定电阻，板子不能感知电芯冷热。选配电池须自带独立温度及充放电保护，完成供电、充电和保护验证后才可接入。J9 不可直接插一次性纽扣电池。

## 🛠️ 想自己改一改

主控为 ESP32-S3R8，配 16 MB Flash 和 8 MB PSRAM。音频部分使用 ES7210、ES8311 与 PAM8302A。灯环由七颗 WS2812B-2020-V6 组成。

| 想做什么 | 从这里打开 |
|:--|:--|
| 改电路和布线 | [KiCad 10.0.9 工程](hardware/工程与验证/PCB/KiCad) · [原理图](hardware/工程与验证/PCB/LittlePaw-A2.5-Schematic.pdf) · [工程复算说明](hardware/工程与验证/工程复算.md) |
| 改机壳或定位 | [结构 STEP](hardware/工程与验证/Case/STEP) · [结构复核](hardware/工程与验证/Case/QA) · [机械复核](hardware/工程与验证/复核/贴片/机械复核.md) |
| 查焊点和测试 | [极性与裸盘图](hardware/工程与验证/复核/电气/装配极性与裸盘.pdf) · [灯环自检源码](hardware/工程与验证/首板自检) · [独立复核工具](hardware/工程与验证/复核/再验证工具) |

<details>
<summary>🧪 可选，用一分钟核对完整下载</summary>

完整解压后，在能看到 `verify.py` 的目录打开终端，使用 Python 3.10 或更新版本运行 `python -B verify.py`。这个小工具只读本地文件，不联网、不访问设备。它会核对硬件文件的 SHA-256、Gerber 内的图层与钻孔文件，以及 BOM 和贴片表的位号与数量。改图或填表前请先另存工作副本。

</details>

## 🐾 一起养小爪

本项目原创硬件设计采用 [CERN-OHL-P 2.0](LICENSE)，允许商用和改版。分发时请保留许可和来源说明，分发修改版源文件时请写明改了什么、何时修改。参考设计与第三方组件各自适用的条款见 [NOTICE](NOTICE.md)。

[本版发布页](https://github.com/hanghang0321/LittlePaw-Full/releases/tag/A2.5) · [硬件文件校验表](hardware/SHA256SUMS.txt) · [反馈打样结果](https://github.com/hanghang0321/LittlePaw-Full/issues)

欢迎带上版本号、照片和测量条件来分享第一台小爪。贴图前记得遮住地址、订单号和设备标识。
