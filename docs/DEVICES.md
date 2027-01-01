# 设备与通信

按 **F2** 或说“打开设备识别”。选择型号与通信层，点击「应用并识别」。这会断开当前连接、清空本次撤回记录。选择只在本次运行有效。点击「恢复默认」后再应用，可回到 SDS824X HD + WinUSB。启动时也使用这个默认组合。

| 选择 | 输入 | 行为 |
| --- | --- | --- |
| SIGLENT SDS824X HD + USB | VID F4EC、PID 1017 | 校验厂商、型号后启用原有参数表、测量和控制 |
| 自定义型号 + USB | 型号字段、十六进制 VID 和 PID | 通过 WinUSB、USBTMC 接口 0、端点 0x01 / 0x81 查询一次身份 |
| 任一型号 + LAN | 型号字段、主机地址、原始 SCPI TCP 端口 | 发送一行 `*IDN?`，最多读取 1024 字节，以换行或断开结束 |

请只连接自己有权操作、确认支持该命令的仪器。自定义型号填写仪器 `*IDN?` 回应中第二个逗号分隔字段，例如应答为 `Vendor,Model A,serial,firmware` 时填写 `Model A`。匹配忽略空格和大小写。界面只显示厂商和型号。TCP 端口初值为 5025，请按厂商手册修改。VXI-11、HiSLIP 和 VISA 资源字符串需要另行适配。

仅识别组合查询后立即断开，不能使用 SDS824X 的写指令、测量或截图。不要将本项目的 WinUSB 安装脚本应用到其他型号。使用 USB 时仅连接一台匹配 VID/PID 的目标仪器。

## 二次开发

`devices.py` 中的 `Connection` 保存选择，`PROBES` 将通信层名称映射到识别函数。函数接收配置、发送固定身份查询、返回原始应答字符串，并在成功或失败时释放连接。由 `recognize` 验证型号并去除序列号。新增不同寻址方式时，还要在 `show` 中增加对应输入与校验。

```python
from devices import Connection, TCP, identify

def read_model(host, model, port):
    return identify(Connection(model=model, transport=TCP, host=host, port=port))
```

`desk.worker` 仅在配置等于 `DEFAULT` 时创建 `scope.Scope`。开发完整控制驱动时，按型号增加明确的分派和独立的参数表，验证单位、上下限、读回、触发模式和撤回。禁止让模型决定原始 SCPI。参见 [识别回归测试](../tests/test_devices.py)。
