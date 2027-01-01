using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using Microsoft.Win32;
using Microsoft.Win32.SafeHandles;

// Installs Microsoft's generic WinUSB driver for one USB device instance.
// Admin rights are required. The caller supplies the device instance ID so no
// machine-specific serial number is stored in this repository.
public static class WinUsbInstaller {
    const string api = "setupapi.dll";
    const string expectedPrefix = @"USB\VID_F4EC&PID_1017\";

    [DllImport(api, SetLastError = true)]
    static extern IntPtr SetupDiCreateDeviceInfoList(IntPtr x, IntPtr y);

    [DllImport(api, SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool SetupDiOpenDeviceInfoW(IntPtr s, string id, IntPtr h, int f, IntPtr d);

    [DllImport(api, SetLastError = true)]
    static extern bool SetupDiGetDeviceInstallParamsW(IntPtr s, IntPtr d, IntPtr p);

    [DllImport(api, SetLastError = true)]
    static extern bool SetupDiSetDeviceInstallParamsW(IntPtr s, IntPtr d, IntPtr p);

    [DllImport(api, SetLastError = true)]
    static extern bool SetupDiBuildDriverInfoList(IntPtr s, IntPtr d, int type);

    [DllImport(api, SetLastError = true)]
    static extern bool SetupDiEnumDriverInfoW(IntPtr s, IntPtr d, int type, int index, IntPtr v);

    [DllImport(api, SetLastError = true)]
    static extern bool SetupDiGetDriverInfoDetailW(IntPtr s, IntPtr d, IntPtr v, IntPtr buf, int size, out int needed);

    [DllImport(api, SetLastError = true)]
    static extern IntPtr SetupDiOpenDevRegKey(IntPtr s, IntPtr d, int scope, int profile, int type, int access);

    [DllImport("newdev.dll", SetLastError = true)]
    static extern bool DiInstallDevice(IntPtr h, IntPtr s, IntPtr d, IntPtr v, int flags, out bool reboot);

    [DllImport(api)]
    static extern bool SetupDiDestroyDeviceInfoList(IntPtr s);

    static void Check(bool ok, string op) {
        if (!ok) {
            int n = Marshal.GetLastWin32Error();
            throw new Exception(op + " 0x" + n.ToString("X") + " " + new Win32Exception(n).Message);
        }
    }

    public static string Run(bool install, string id) {
        if (IntPtr.Size != 8) throw new Exception("64-bit Windows required");
        if (String.IsNullOrWhiteSpace(id)) throw new ArgumentException("A device instance ID is required.", "id");
        if (!id.StartsWith(expectedPrefix, StringComparison.OrdinalIgnoreCase)) {
            throw new ArgumentException("Expected a SIGLENT SDS824X HD USB device: " + expectedPrefix, "id");
        }

        IntPtr s = SetupDiCreateDeviceInfoList(IntPtr.Zero, IntPtr.Zero);
        IntPtr d = Marshal.AllocHGlobal(16384), p = d + 64, v = d + 1024, b = d + 4096;
        try {
            Marshal.Copy(new byte[16384], 0, d, 16384);
            // 64-bit SP_DEVINFO_DATA, SP_DEVINSTALL_PARAMS_W and SP_DRVINFO_DATA_V2_W.
            Marshal.WriteInt32(d, 32);
            Marshal.WriteInt32(p, 584);
            Marshal.WriteInt32(v, 1568);
            Check(SetupDiOpenDeviceInfoW(s, id, IntPtr.Zero, 0, d), "open " + id);
            Check(SetupDiGetDeviceInstallParamsW(s, d, p), "get params");
            Marshal.WriteInt32(p, 4, Marshal.ReadInt32(p, 4) | 0x810000);
            Marshal.WriteInt32(p, 8, Marshal.ReadInt32(p, 8) | 0x800);
            string file = Environment.GetFolderPath(Environment.SpecialFolder.Windows) + @"\INF\winusb.inf";
            Marshal.Copy((file + "\0").ToCharArray(), 0, p + 60, file.Length + 1);
            Check(SetupDiSetDeviceInstallParamsW(s, d, p), "set params");
            Check(SetupDiBuildDriverInfoList(s, d, 1), "build list");
            string seen = "";
            for (int i = 0; SetupDiEnumDriverInfoW(s, d, 1, i, v); i++) {
                Marshal.WriteInt32(b, 1584);
                int n;
                Check(SetupDiGetDriverInfoDetailW(s, d, v, b, 8192, out n), "get details");
                string section = Marshal.PtrToStringUni(b + 32), hw = Marshal.PtrToStringUni(b + 1576);
                seen += Marshal.PtrToStringUni(b + 544) + " " + section + " " + hw + "\n";
                if (section != "WINUSB" || hw.ToUpperInvariant() != @"USB\MS_COMP_WINUSB"
                    || !file.Equals(Marshal.PtrToStringUni(b + 544), StringComparison.OrdinalIgnoreCase)) continue;
                if (!install) return "Candidate: " + seen;
                using (RegistryKey k = Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Enum\" + id)) {
                    string service = (string)k.GetValue("Service", "");
                    if (service != "" && service != "WinUSB") throw new Exception("Existing driver: " + service);
                }
                IntPtr key = SetupDiOpenDevRegKey(s, d, 1, 0, 1, 0x2001f);
                Check(key != new IntPtr(-1), "open hardware key");
                using (RegistryKey k = RegistryKey.FromHandle(new SafeRegistryHandle(key, true))) {
                    if (k.GetValue("DeviceInterfaceGUIDs") == null) {
                        k.SetValue("DeviceInterfaceGUIDs", new string[] { "{F9445A2F-A0C8-4D09-93D5-F3754186EF3D}" },
                                   RegistryValueKind.MultiString);
                    }
                }
                bool reboot;
                Check(DiInstallDevice(IntPtr.Zero, s, d, v, 0, out reboot), "DiInstallDevice");
                return "Installed Microsoft WinUSB for " + id + " reboot=" + reboot;
            }
            throw new Exception("No generic WinUSB entry: " + seen + " error=" + Marshal.GetLastWin32Error());
        } finally {
            Marshal.FreeHGlobal(d);
            SetupDiDestroyDeviceInfoList(s);
        }
    }
}
