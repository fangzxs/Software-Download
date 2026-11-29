# 监视 VS Code 窗口，一旦被设为"总在最前"就立刻取消。
# 用法（后台隐藏运行）：
#   powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File tools\vscode_unpin.ps1
# 日志：%TEMP%\vscode-unpin.log

param(
    [int]$IntervalMs = 250,
    [string]$LogPath = (Join-Path $env:TEMP 'vscode-unpin.log')
)

Add-Type @"
using System;
using System.Text;
using System.Diagnostics;
using System.Runtime.InteropServices;
public class VscodeUnpin {
    public delegate bool Proc(IntPtr h, IntPtr l);

    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool EnumWindows(Proc p, IntPtr l);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowTextW(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] public static extern IntPtr GetWindowLongPtrW(IntPtr h, int idx);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    public struct RECT { public int L, T, R, B; }

    public const int GWL_EXSTYLE = -20;
    public const uint SWP_NOSIZE = 0x1, SWP_NOMOVE = 0x2, SWP_NOACTIVATE = 0x10;

    static string procOf(uint pid) {
        try { return Process.GetProcessById((int)pid).ProcessName; } catch { return "?"; }
    }

    public static string Foreground() {
        IntPtr h = GetForegroundWindow();
        uint pid; GetWindowThreadProcessId(h, out pid);
        return procOf(pid) + "(" + pid + ")";
    }

    // 返回本次被取消置顶的窗口描述，没有则为空
    public static string Sweep() {
        string hit = "";
        EnumWindows((h, l) => {
            uint pid; GetWindowThreadProcessId(h, out pid);
            string proc = procOf(pid);
            if (!proc.Equals("Code", StringComparison.OrdinalIgnoreCase)) return true;

            if (!IsWindowVisible(h)) return true;
            RECT rect; GetWindowRect(h, out rect);
            if (rect.R - rect.L < 400 || rect.B - rect.T < 300) return true;

            var title = new StringBuilder(400);
            GetWindowTextW(h, title, 400);
            if (title.Length == 0) return true;

            long style = GetWindowLongPtrW(h, GWL_EXSTYLE).ToInt64();
            if ((style & 0x8) == 0) return true;

            SetWindowPos(h, new IntPtr(-2), 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE);
            long after = GetWindowLongPtrW(h, GWL_EXSTYLE).ToInt64();
            hit += DateTime.Now.ToString("HH:mm:ss.fff")
                 + " cleared=" + ((after & 0x8) == 0)
                 + " visible=" + IsWindowVisible(h)
                 + " title=[" + title + "]";
            return true;
        }, IntPtr.Zero);
        return hit;
    }
}
"@

$count = 0
while ($true) {
    $hit = [VscodeUnpin]::Sweep()
    if ($hit) {
        $count++
        $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff') #$count $hit foreground=$([VscodeUnpin]::Foreground())"
        Add-Content -LiteralPath $LogPath -Value $line -Encoding UTF8
        Write-Host $line
    }
    Start-Sleep -Milliseconds $IntervalMs
}
