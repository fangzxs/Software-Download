# 列出/清除窗口的"总在最前"（WS_EX_TOPMOST）状态。
# 用法：
#   powershell -File tools\clear_topmost.ps1                 # 只列出
#   powershell -File tools\clear_topmost.ps1 -Clear          # 清除所有置顶窗口
#   powershell -File tools\clear_topmost.ps1 -Clear -Name Code   # 只处理 Code.exe

param(
    [switch]$Clear,
    [string]$Name = ""
)

Add-Type @"
using System;
using System.Text;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;

public class TopmostTool {
    public delegate bool Proc(IntPtr h, IntPtr l);

    [DllImport("user32.dll")] public static extern bool EnumWindows(Proc p, IntPtr l);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern IntPtr GetWindowLongPtr(IntPtr h, int idx);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);

    public const int GWL_EXSTYLE = -20;
    public const long WS_EX_TOPMOST = 0x00000008;
    public const uint SWP_NOSIZE = 0x0001, SWP_NOMOVE = 0x0002, SWP_NOACTIVATE = 0x0010;

    public static List<string> Run(bool clear, string filter) {
        var lines = new List<string>();
        EnumWindows((h, l) => {
            if (!IsWindowVisible(h)) return true;
            long style = GetWindowLongPtr(h, GWL_EXSTYLE).ToInt64();
            if ((style & WS_EX_TOPMOST) == 0) return true;

            uint pid;
            GetWindowThreadProcessId(h, out pid);
            string proc = "?";
            try { proc = Process.GetProcessById((int)pid).ProcessName; } catch { }
            if (filter.Length > 0 && proc.IndexOf(filter, StringComparison.OrdinalIgnoreCase) < 0) return true;

            var title = new StringBuilder(256);
            GetWindowTextW(h, title, 256);

            if (!clear) {
                lines.Add("[TOP] " + proc + " (pid " + pid + "): " + title);
                return true;
            }

            SetWindowPos(h, new IntPtr(-2), 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE);
            long after = GetWindowLongPtr(h, GWL_EXSTYLE).ToInt64();
            string state = (after & WS_EX_TOPMOST) == 0 ? "cleared" : "still-top";
            lines.Add("[" + state + "] " + proc + ": " + title);
            return true;
        }, IntPtr.Zero);
        return lines;
    }
}
"@

$result = [TopmostTool]::Run([bool]$Clear, $Name)
if ($result.Count -eq 0) {
    Write-Host "没有处于置顶状态的可见窗口。"
} else {
    $result | ForEach-Object { Write-Host $_ }
}
