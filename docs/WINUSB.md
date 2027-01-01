# WinUSB 驱动与 USB 连接

ScopeDesk 通过 USBTMC 与仪器通信，使用微软的 WinUSB 驱动和 `libusb`，不依赖
NI-VISA。SDS824X HD 在 Windows 上常见的 VISA/USBTMC 驱动与 WinUSB 不是同一个绑定，
所以首次使用本程序前需要把该设备的驱动接口切换为 WinUSB。

> WinUSB 只用于本程序。切换后在用的厂商软件、SigScopeLab、EasyScopeX 或 NI-VISA
> 程序可能无法再访问这台示波器。关闭所有其它仪器控制软件后再操作；不要把驱动
> 绑定当作普通配置项随意切换。

## 1. 连接设备

1. 给示波器开机；
2. 用 USB 数据线连接示波器的 **USB DEVICE** 口和电脑；
3. 关闭其它占用设备的软件。

程序查找的 USB 标识为 `VID_F4EC&PID_1017`（SDS824X HD）。如果找不到，先确认
USB 线支持数据传输，并且插的是 DEVICE 口而不是 USB HOST 口。

## 2. 用仓库自带脚本安装（推荐）

普通 PowerShell 窗口（未安装时可先只读检查）：

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\install_winusb.ps1
```

该命令只列出候选驱动信息，不会修改驱动。确认找到设备后，以**管理员身份**重新打开
PowerShell，执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\install_winusb.ps1 -Install
```

脚本会：

- 用 `Get-PnpDevice`（或 CIM 回退）查找 `USB\VID_F4EC&PID_1017\*`；
- 若只有一个候选设备，自动使用它；若有多个，会列出实例 ID 并要求用 `-DeviceId` 指定；
- 通过 `tools/WinUsbInstaller.cs` 调用 Windows `winusb.inf` 安装通用 WinUSB 驱动；
- 报告是否需要重启。

出现多个候选时：

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\install_winusb.ps1 -Install `
  -DeviceId 'USB\VID_F4EC&PID_1017\YOUR_SERIAL'
```

脚本仅接受 `USB\VID_F4EC&PID_1017\` 前缀的设备实例 ID；设备 ID 不在仓库中硬编码，
需要从本机设备管理器或脚本输出中读取。

安装完成后，重新插拔 USB 或重启程序。如果程序仍找不到设备，检查设备管理器中该
设备是否显示为 WinUSB 设备（可能显示在“通用串行总线设备”下）。

## 3. 替代方法：Zadig

也可以使用 [Zadig](https://zadig.akeo.ie/) 手工安装 WinUSB：

1. 打开 Zadig，选择对应的 SDS824X HD 设备（不是复合设备的父节点，必要时选
   USB 接口 0）；
2. 目标驱动选择 **WinUSB**；
3. 点击 Replace Driver / Install Driver；
4. 完成后关闭 Zadig，再启动 ScopeDesk。

Zadig 是第三方工具，不随本仓库分发；界面和选项可能随版本变化。

## 4. 恢复原驱动

如果之后要重新使用厂商上位机或 NI-VISA 流程：

- 在设备管理器中卸载该 USB 设备（勾选“删除驱动程序”时请确认），重新插拔并安装
  厂商软件；
- 或者使用 Siglent 官方驱动/软件重新识别设备。

不同 Windows 版本和设备状态可能要求重启。恢复步骤以 Windows 设备管理器和厂商软件
的说明为准。

## 5. 排查

| 现象 | 处理 |
| --- | --- |
| 启动提示找不到 SDS824X HD | 检查 DEVICE 口、USB 线、驱动是否为 WinUSB；关闭其它仪器软件；点击「重新连接」 |
| 设备管理器有感叹号 | 重装/恢复驱动；确认是 64 位 Windows |
| 安装后仍无法访问 | 拔插 USB 或重启；确认没有其它进程占用设备 |
| 安装脚本提示需要管理员 | 以管理员身份打开 PowerShell |
| 找到多个实例 | 用 `-DeviceId` 明确指定；确认只连接了一台目标示波器 |
| 使用厂商软件时找不到仪器 | 该软件可能需要原来的 USBTMC/VISA 驱动；本程序与它不能同时占用同一驱动绑定 |

关于权限和系统修改风险，请同时阅读 [SAFETY.md](SAFETY.md)。
