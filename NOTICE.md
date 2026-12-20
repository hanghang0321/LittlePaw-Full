# 小爪 Full · 来源与许可

Copyright © 2026 hanghang0321 and LittlePaw contributors.

SPDX-License-Identifier: CERN-OHL-P-2.0

Source location: https://github.com/hanghang0321/LittlePaw-Full

本项目中由贡献者原创并有权授权的硬件设计、制造和装配资料、说明文档及配套测试代码以 [CERN Open Hardware Licence Version 2 – Permissive](LICENSE) 提供。可用于制作、修改及商业用途。分发时请保留适用的许可、署名和其他声明，发布修改后的源文件时请注明修改日期和修改内容。完整权利义务以许可原文为准。可参阅 [CERN 开放硬件许可指引](https://ohwr.org/licences/)。

## 参考设计与第三方材料

项目参考 [Waveshare ESP32-S3-AUDIO-Board 文档](https://docs.waveshare.net/ESP32-S3-AUDIO-Board/)和[官方参考原理图](https://files.waveshare.net/wiki/ESP32-S3-AUDIO-Board/ESP32-S3-AUDIO-Board-schematic.pdf)。小爪为独立工程项目，未获微雪、乐鑫或板厂的官方认证或背书。相关厂商的名称、商标、手册、参考设计与元件数据仍受其原有权利和条款约束。仓库的 CERN 许可仅适用于项目可授权的部分。

- [测试工装第三方声明](hardware/工程与验证/首板自检/Notices) 涉及 ESP-IDF、FreeRTOS、mbedTLS 和 newlib。
- 工程根据原理图公开接口和结构基准重新布线、绘制并修改。分层、供电、时钟、物料和打印外壳有调整。没有对微雪原板切片，也未声称与原件各层相同。
- PCB 工具、构建工具及其他外部依赖按各自许可证使用。物料表引用的第三方商品资料和价格为选型参考，库存与报价以采购时为准。

## 制作前请读

这是 A2.5 工程样板设计，文件检查与仿真不能保证实物可用。制造者须自行复核工艺、供电、发热、锂电池、装配及合规性。未完成工厂审单、首件焊装及实物验证，请先做小批试制，勿直接批量生产。

## 2026-12-20 · 日常语音应用

新增 [software](software) 作为完整版 A2.5 语音程序的推荐入口，附带合并镜像、只读校验脚本与许可。原有 `hardware` 下的 A2.5 生产文件、原工装和发行标签保持不变。原创应用及新增校验脚本按 [MIT](software/LICENSE-MIT.txt) 提供，编译依赖与模型保留[第三方许可](software/Firmware-Notices.txt)。源码见 [LittlePaw-Firmware v1.0.0](https://github.com/hanghang0321/LittlePaw-Firmware/tree/v1.0.0/full)。
