param(
    [switch]$Install,
    [string]$DeviceId
)
$ErrorActionPreference = 'Stop'

if ($Install) {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw '安装驱动程序需要以管理员身份运行 PowerShell。'
    }
}

if ([string]::IsNullOrWhiteSpace($DeviceId)) {
    if (Get-Command Get-PnpDevice -ErrorAction SilentlyContinue) {
        $devices = @(Get-PnpDevice -PresentOnly -ErrorAction Stop |
            Where-Object { $_.InstanceId -like 'USB\VID_F4EC&PID_1017\*' })
    } else {
        $devices = @(Get-CimInstance Win32_PnPEntity |
            Where-Object { $_.PNPDeviceID -like 'USB\VID_F4EC&PID_1017\*' } |
            ForEach-Object { [pscustomobject]@{ InstanceId = $_.PNPDeviceID; FriendlyName = $_.Name } })
    }
    if ($devices.Count -eq 0) {
        throw '没有找到 USB\VID_F4EC&PID_1017\* 设备。请检查示波器电源、USB 数据线和连接方式。'
    }
    if ($devices.Count -gt 1) {
        $devices | Format-Table InstanceId, FriendlyName -AutoSize
        throw '找到多个候选设备，请用 -DeviceId 指定要安装的那个实例 ID。'
    }
    $DeviceId = $devices[0].InstanceId
}

Write-Host "目标设备: $DeviceId"
Write-Host '注意：此操作会改写该设备的 Windows 驱动绑定，其他使用 VISA/USBTMC 的软件可能无法再访问它。'
Add-Type -Path (Join-Path $PSScriptRoot 'WinUsbInstaller.cs')
[WinUsbInstaller]::Run($Install.IsPresent, $DeviceId)
