$CodexArgs = @($args)

$ErrorActionPreference = 'Stop'

function Get-CodexHomes {
    $seen = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    $homes = [System.Collections.Generic.List[string]]::new()

    if ($env:CODEX_FALLBACK_HOMES) {
        foreach ($raw in ($env:CODEX_FALLBACK_HOMES -split ';')) {
            $trimmed = $raw.Trim()
            if ($trimmed -and $seen.Add($trimmed)) {
                $homes.Add($trimmed)
            }
        }
        if ($homes.Count -gt 0) {
            return $homes.ToArray()
        }
    }

    $primary = if ($env:CODEX_HOME) { $env:CODEX_HOME.Trim() } else { Join-Path $env:USERPROFILE '.codex' }
    if ($primary -and $seen.Add($primary)) {
        $homes.Add($primary)
    }

    $candidates = @(
        (Join-Path $env:USERPROFILE '.codex-acc2'),
        (Join-Path $env:USERPROFILE '.codex-acc3'),
        (Join-Path $env:USERPROFILE '.codex-fallback')
    )
    foreach ($candidate in $candidates) {
        if ($seen.Add($candidate) -and (Test-Path -LiteralPath (Join-Path $candidate 'auth.json'))) {
            $homes.Add($candidate)
        }
    }

    return $homes.ToArray()
}

function Test-QuotaOrLimitError {
    param(
        [string]$StderrText,
        [string]$StdoutText
    )
    $errorLines = [System.Collections.Generic.List[string]]::new()
    if ($StderrText) {
        $errorLines.Add($StderrText)
    }
    if ($StdoutText) {
        foreach ($line in ($StdoutText -split "`r?`n")) {
            if ($line -match '^\s*(?:ERROR:\s*|\{.*"type"\s*:\s*"error")') {
                $errorLines.Add($line)
            }
        }
    }
    if ($errorLines.Count -eq 0) { return $false }

    $surface = $errorLines -join "`n"
    $patterns = @(
        'usage_limit_reached',
        "You['’]ve hit your usage limit",
        'out of credits',
        'rate_limit_exceeded',
        'insufficient_quota',
        'exceeded your current quota',
        '429\s+Too\s+Many\s+Requests',
        'HTTP(?:/[\d.]+)?\s+429\b',
        'status(?:\s*code)?\s*[:=]\s*429\b',
        '"status"\s*:\s*429\b'
    )
    return ($surface -match ($patterns -join '|'))
}

function Resolve-CodexTarget {
    $cmd = Get-Command codex -CommandType Application,ExternalScript -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -ne $PSCommandPath } |
        Select-Object -First 1
    if (-not $cmd) {
        throw "Could not locate 'codex' executable on PATH."
    }

    $source = $cmd.Source
    $ext = [System.IO.Path]::GetExtension($source).ToLowerInvariant()
    $dir = [System.IO.Path]::GetDirectoryName($source)

    if ($ext -in @('.ps1', '.cmd', '.bat')) {
        $npmCodexJs = Join-Path $dir 'node_modules\@openai\codex\bin\codex.js'
        if (Test-Path -LiteralPath $npmCodexJs) {
            $siblingNode = Join-Path $dir 'node.exe'
            $nodeExe = if (Test-Path -LiteralPath $siblingNode) {
                $siblingNode
            } else {
                $nodeCmd = Get-Command node -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($nodeCmd) { $nodeCmd.Source } else { $null }
            }
            if ($nodeExe) {
                return @{
                    FileName = $nodeExe
                    PrefixArgs = @($npmCodexJs)
                }
            }
            throw "Found '$npmCodexJs' next to '$source', but could not locate 'node' executable on PATH."
        }
    }

    if ($ext -eq '.ps1') {
        $psExe = (Get-Process -Id $PID).Path
        return @{
            FileName = $psExe
            PrefixArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $source)
        }
    }

    if ($ext -in @('.cmd', '.bat')) {
        $comspec = if ($env:ComSpec) { $env:ComSpec } else { 'cmd.exe' }
        return @{
            FileName = $comspec
            PrefixArgs = @('/d', '/c', $source)
        }
    }

    return @{
        FileName = $source
        PrefixArgs = @()
    }
}

function Get-InvocationMode {
    param([string[]]$Arguments)

    $flagsWithValue = @(
        '-c', '--config',
        '-i', '--image',
        '-m', '--model',
        '-p', '--profile',
        '-s', '--sandbox',
        '-C', '--cd',
        '-a', '--ask-for-approval',
        '--local-provider',
        '--remote',
        '--remote-auth-token-env',
        '--env',
        '--add-dir',
        '--enable',
        '--disable',
        '--thread-source',
        '--cyber-access-program',
        '--output-schema',
        '--color',
        '-o', '--output-last-message'
    )

    $seenPositional = $false
    $isNonInteractiveSubcommand = $false

    for ($idx = 0; $idx -lt $Arguments.Count; $idx++) {
        $arg = $Arguments[$idx]
        if ($arg -eq '--') {
            break
        }
        if ($arg -in @('--help', '-h', '--version', '-V')) {
            return @{ IsNonInteractive = $true; IsHelpOrVersion = $true }
        }
        if ($arg -in $flagsWithValue) {
            $idx++
            continue
        }
        if ($arg -like '-*') {
            continue
        }
        if (-not $seenPositional) {
            $seenPositional = $true
            $isNonInteractiveSubcommand = ($arg -in @('exec', 'e', 'review'))
        }
    }
    return @{ IsNonInteractive = $isNonInteractiveSubcommand; IsHelpOrVersion = $false }
}

function Test-NonInteractiveInvocation {
    param([string[]]$Arguments, [bool]$HasInput = $false)
    if ($HasInput) { return $true }
    return (Get-InvocationMode -Arguments $Arguments).IsNonInteractive
}

Add-Type -TypeDefinition @'
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

public static class CodexProcessRunner
{
    public sealed class RunResult
    {
        public int ExitCode;
        public string StdoutText;
        public string StderrText;
    }

    public static string QuoteWindowsArg(string arg)
    {
        if (arg == null || arg.Length == 0) return "\"\"";
        bool needsQuotes = false;
        foreach (char c in arg)
        {
            if (c == ' ' || c == '\t' || c == '"' || c == '\n' || c == '\r')
            {
                needsQuotes = true;
                break;
            }
        }
        if (!needsQuotes) return arg;

        var sb = new StringBuilder();
        sb.Append('"');
        int backslashes = 0;
        foreach (char c in arg)
        {
            if (c == '\\')
            {
                backslashes++;
            }
            else if (c == '"')
            {
                sb.Append('\\', backslashes * 2 + 1);
                sb.Append('"');
                backslashes = 0;
            }
            else
            {
                if (backslashes > 0)
                {
                    sb.Append('\\', backslashes);
                    backslashes = 0;
                }
                sb.Append(c);
            }
        }
        if (backslashes > 0)
        {
            sb.Append('\\', backslashes * 2);
        }
        sb.Append('"');
        return sb.ToString();
    }

    public static string BuildArgumentString(string[] args)
    {
        if (args == null || args.Length == 0) return string.Empty;
        var parts = new string[args.Length];
        for (int i = 0; i < args.Length; i++)
        {
            parts[i] = QuoteWindowsArg(args[i]);
        }
        return string.Join(" ", parts);
    }

    private sealed class BoundedTailBuffer
    {
        private readonly int _maxBytes;
        private readonly object _gate = new object();
        private readonly byte[] _ring;
        private int _start;
        private int _length;
        private bool _truncated;

        public BoundedTailBuffer(int maxBytes = 65536)
        {
            _maxBytes = Math.Max(1024, maxBytes);
            _ring = new byte[_maxBytes];
        }

        public void Append(byte[] src, int offset, int count)
        {
            if (src == null || count <= 0) return;
            lock (_gate)
            {
                if (count >= _maxBytes)
                {
                    Buffer.BlockCopy(src, offset + (count - _maxBytes), _ring, 0, _maxBytes);
                    _start = 0;
                    _length = _maxBytes;
                    _truncated = true;
                    return;
                }
                int overflow = (_length + count) - _maxBytes;
                if (overflow > 0)
                {
                    _start = (_start + overflow) % _maxBytes;
                    _length -= overflow;
                    _truncated = true;
                }
                int writePos = (_start + _length) % _maxBytes;
                int first = Math.Min(count, _maxBytes - writePos);
                Buffer.BlockCopy(src, offset, _ring, writePos, first);
                int rem = count - first;
                if (rem > 0)
                {
                    Buffer.BlockCopy(src, offset + first, _ring, 0, rem);
                }
                _length += count;
            }
        }

        public string GetUtf8Text()
        {
            lock (_gate)
            {
                if (_length == 0) return string.Empty;
                byte[] buf = new byte[_length];
                int first = Math.Min(_length, _maxBytes - _start);
                Buffer.BlockCopy(_ring, _start, buf, 0, first);
                if (_length > first)
                {
                    Buffer.BlockCopy(_ring, 0, buf, first, _length - first);
                }
                int startOffset = 0;
                if (_truncated)
                {
                    while (startOffset < buf.Length && (buf[startOffset] & 0xC0) == 0x80)
                    {
                        startOffset++;
                    }
                }
                return Encoding.UTF8.GetString(buf, startOffset, buf.Length - startOffset);
            }
        }
    }

    public static RunResult Run(string fileName, string[] args, byte[] stdinBytes, bool hasStdin, Action<string> onStdoutLine)
    {
        var psi = new ProcessStartInfo
        {
            FileName = fileName,
            Arguments = BuildArgumentString(args),
            UseShellExecute = false,
            RedirectStandardInput = hasStdin,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            CreateNoWindow = false
        };

        var origInputEncoding = Console.InputEncoding;
        if (hasStdin)
        {
            Console.InputEncoding = new UTF8Encoding(false);
        }
        try
        {
            using (var proc = new Process { StartInfo = psi })
            {
                IntPtr hJob = CreateConfiguredJob();
                bool started = false;
                try
                {
                    if (!proc.Start())
                    {
                        throw new InvalidOperationException("Failed to start process: " + fileName);
                    }
                    started = true;
                }
                finally
                {
                    if (!started && hJob != IntPtr.Zero)
                    {
                        try { CloseHandle(hJob); } catch { }
                        hJob = IntPtr.Zero;
                    }
                }

                int rootPid = proc.Id;
                long rootStartFileTime = GetHandleCreationFileTime(proc.Handle, false);
                hJob = AttachProcessTreeToJob(hJob, proc.Handle, rootPid, rootStartFileTime);
                var outBuffer = new BoundedTailBuffer(65536);
                var errBuffer = new BoundedTailBuffer(65536);
                bool rawStdout = onStdoutLine == null;
                BlockingCollection<string> lineQueue = rawStdout ? null : new BlockingCollection<string>(1024);
                CancellationTokenSource queueCts = rawStdout ? null : new CancellationTokenSource();
                Task inTask = Task.CompletedTask;
                Task outTask = Task.CompletedTask;
                Task errTask = Task.CompletedTask;
                bool completedNormally = false;

                try
                {
                    inTask = hasStdin
                        ? Task.Run(() =>
                        {
                            try
                            {
                                if (stdinBytes != null && stdinBytes.Length > 0)
                                {
                                    proc.StandardInput.BaseStream.Write(stdinBytes, 0, stdinBytes.Length);
                                    proc.StandardInput.BaseStream.Flush();
                                }
                            }
                            catch (IOException)
                            {
                                // Child closed stdin early before reading all bytes.
                            }
                            finally
                            {
                                try { proc.StandardInput.Close(); } catch { }
                            }
                        })
                        : Task.CompletedTask;

                    outTask = Task.Run(() =>
                    {
                        try
                        {
                            if (rawStdout)
                            {
                                var stdout = Console.OpenStandardOutput();
                                byte[] buf = new byte[4096];
                                int read;
                                while ((read = proc.StandardOutput.BaseStream.Read(buf, 0, buf.Length)) > 0)
                                {
                                    outBuffer.Append(buf, 0, read);
                                    stdout.Write(buf, 0, read);
                                    stdout.Flush();
                                }
                            }
                            else
                            {
                                using (var reader = new StreamReader(proc.StandardOutput.BaseStream, new UTF8Encoding(false)))
                                {
                                    string line;
                                    while ((line = reader.ReadLine()) != null)
                                    {
                                        byte[] lineBytes = Encoding.UTF8.GetBytes(line + "\n");
                                        outBuffer.Append(lineBytes, 0, lineBytes.Length);
                                        try
                                        {
                                            lineQueue.Add(line, queueCts.Token);
                                        }
                                        catch (OperationCanceledException)
                                        {
                                            break;
                                        }
                                    }
                                }
                            }
                        }
                        finally
                        {
                            if (lineQueue != null) lineQueue.CompleteAdding();
                        }
                    });

                    errTask = Task.Run(() =>
                    {
                        var stderr = Console.OpenStandardError();
                        byte[] buf = new byte[4096];
                        int read;
                        while ((read = proc.StandardError.BaseStream.Read(buf, 0, buf.Length)) > 0)
                        {
                            errBuffer.Append(buf, 0, read);
                            stderr.Write(buf, 0, read);
                            stderr.Flush();
                        }
                    });

                    if (lineQueue != null)
                    {
                        try
                        {
                            foreach (var line in lineQueue.GetConsumingEnumerable())
                            {
                                onStdoutLine(line);
                            }
                        }
                        finally
                        {
                            if (queueCts != null) queueCts.Cancel();
                        }
                    }

                    Task.WaitAll(inTask, outTask, errTask);
                    proc.WaitForExit();
                    completedNormally = true;

                    return new RunResult
                    {
                        ExitCode = proc.ExitCode,
                        StdoutText = outBuffer.GetUtf8Text(),
                        StderrText = errBuffer.GetUtf8Text()
                    };
                }
                finally
                {
                    if (queueCts != null)
                    {
                        try { queueCts.Cancel(); } catch { }
                    }
                    if (!completedNormally)
                    {
                        KillProcessTree(proc, hJob, rootPid, rootStartFileTime);
                    }
                    else
                    {
                        try
                        {
                            if (!proc.HasExited)
                            {
                                proc.Kill();
                                proc.WaitForExit(5000);
                            }
                        }
                        catch { }
                    }
                    if (hJob != IntPtr.Zero)
                    {
                        try { CloseHandle(hJob); } catch { }
                    }
                    bool drained = false;
                    try { drained = Task.WaitAll(new[] { inTask, outTask, errTask }, 5000); } catch { }
                    if (drained && lineQueue != null) lineQueue.Dispose();
                    if (drained && queueCts != null) queueCts.Dispose();
                }
            }
        }
        finally
        {
            if (hasStdin)
            {
                Console.InputEncoding = origInputEncoding;
            }
        }
    }

    private const uint TH32CS_SNAPPROCESS = 0x00000002;
    private const uint PROCESS_TERMINATE = 0x0001;
    private const uint PROCESS_SET_QUOTA = 0x0100;
    private const uint PROCESS_QUERY_LIMITED_INFORMATION = 0x1000;
    private const uint SYNCHRONIZE = 0x00100000;
    private const int JobObjectExtendedLimitInformation = 9;
    private const uint JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000;
    private static readonly IntPtr INVALID_HANDLE_VALUE = new IntPtr(-1);

    [StructLayout(LayoutKind.Sequential)]
    private struct JOBOBJECT_BASIC_LIMIT_INFORMATION
    {
        public long PerProcessUserTimeLimit;
        public long PerJobUserTimeLimit;
        public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize;
        public UIntPtr MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass;
        public uint SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct IO_COUNTERS
    {
        public ulong ReadOperationCount;
        public ulong WriteOperationCount;
        public ulong OtherOperationCount;
        public ulong ReadTransferCount;
        public ulong WriteTransferCount;
        public ulong OtherTransferCount;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    {
        public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
        public IO_COUNTERS IoInfo;
        public UIntPtr ProcessMemoryLimit;
        public UIntPtr JobMemoryLimit;
        public UIntPtr PeakProcessMemoryUsed;
        public UIntPtr PeakJobMemoryUsed;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct PROCESSENTRY32W
    {
        public uint dwSize;
        public uint cntUsage;
        public uint th32ProcessID;
        public IntPtr th32DefaultHeapID;
        public uint th32ModuleID;
        public uint cntThreads;
        public uint th32ParentProcessID;
        public int pcPriClassBase;
        public uint dwFlags;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)]
        public string szExeFile;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr CreateToolhelp32Snapshot(uint dwFlags, uint th32ProcessID);

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode, EntryPoint = "Process32FirstW")]
    private static extern bool Process32FirstW(IntPtr hSnapshot, ref PROCESSENTRY32W lppe);

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode, EntryPoint = "Process32NextW")]
    private static extern bool Process32NextW(IntPtr hSnapshot, ref PROCESSENTRY32W lppe);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint dwDesiredAccess, bool bInheritHandle, int dwProcessId);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool TerminateProcess(IntPtr hProcess, uint uExitCode);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern uint WaitForSingleObject(IntPtr hHandle, uint dwMilliseconds);

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    private static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool SetInformationJobObject(
        IntPtr hJob,
        int JobObjectInfoClass,
        ref JOBOBJECT_EXTENDED_LIMIT_INFORMATION lpJobObjectInfo,
        uint cbJobObjectInfoLength);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool AssignProcessToJobObject(IntPtr hJob, IntPtr hProcess);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool TerminateJobObject(IntPtr hJob, uint uExitCode);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetProcessTimes(
        IntPtr hProcess,
        out System.Runtime.InteropServices.ComTypes.FILETIME lpCreationTime,
        out System.Runtime.InteropServices.ComTypes.FILETIME lpExitTime,
        out System.Runtime.InteropServices.ComTypes.FILETIME lpKernelTime,
        out System.Runtime.InteropServices.ComTypes.FILETIME lpUserTime);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool CloseHandle(IntPtr hObject);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GetExitCodeProcess(IntPtr hProcess, out uint lpExitCode);

    private static long GetHandleCreationFileTime(IntPtr handle, bool requireAlive = true)
    {
        if (handle == IntPtr.Zero || handle == INVALID_HANDLE_VALUE) return 0;
        try
        {
            if (requireAlive)
            {
                // ExitProcess sets exit code before kernel EPROCESS teardown completes;
                // use WaitForSingleObject(..., 0) first when SYNCHRONIZE is available.
                uint waitState = WaitForSingleObject(handle, 0);
                if (waitState == 0) return 0;
                if (waitState == 0xFFFFFFFF)
                {
                    uint exitCode;
                    if (!GetExitCodeProcess(handle, out exitCode) || exitCode != 259) return 0;
                }
            }
            System.Runtime.InteropServices.ComTypes.FILETIME c, e, k, u;
            if (!GetProcessTimes(handle, out c, out e, out k, out u)) return 0;
            return ((long)(uint)c.dwHighDateTime << 32) | (uint)c.dwLowDateTime;
        }
        catch
        {
            return 0;
        }
    }

    private static long GetPidCreationFileTime(int pid)
    {
        IntPtr h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, false, pid);
        if (h == IntPtr.Zero)
        {
            h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid);
        }
        if (h == IntPtr.Zero) return 0;
        try
        {
            return GetHandleCreationFileTime(h);
        }
        finally
        {
            CloseHandle(h);
        }
    }

    private static List<int> CollectDescendantPids(int rootPid, long rootStartFileTime)
    {
        var result = new List<int>();
        var childrenByParent = new Dictionary<int, List<int>>();
        IntPtr snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if (snap != IntPtr.Zero && snap != INVALID_HANDLE_VALUE)
        {
            try
            {
                var entry = new PROCESSENTRY32W();
                entry.dwSize = (uint)Marshal.SizeOf(typeof(PROCESSENTRY32W));
                if (Process32FirstW(snap, ref entry))
                {
                    do
                    {
                        int pid = unchecked((int)entry.th32ProcessID);
                        int ppid = unchecked((int)entry.th32ParentProcessID);
                        if (pid <= 0 || ppid <= 0 || pid == ppid) continue;
                        List<int> list;
                        if (!childrenByParent.TryGetValue(ppid, out list))
                        {
                            list = new List<int>();
                            childrenByParent[ppid] = list;
                        }
                        list.Add(pid);
                    }
                    while (Process32NextW(snap, ref entry));
                }
            }
            finally
            {
                CloseHandle(snap);
            }
        }

        var queue = new Queue<int>();
        var visited = new HashSet<int>();
        visited.Add(rootPid);
        queue.Enqueue(rootPid);
        while (queue.Count > 0)
        {
            int cur = queue.Dequeue();
            List<int> children;
            if (!childrenByParent.TryGetValue(cur, out children)) continue;
            foreach (int childPid in children)
            {
                if (!visited.Add(childPid)) continue;
                if (rootStartFileTime > 0)
                {
                    long childStart = GetPidCreationFileTime(childPid);
                    if (childStart == 0 || childStart < rootStartFileTime) continue;
                }
                result.Add(childPid);
                queue.Enqueue(childPid);
            }
        }
        return result;
    }

    private static IntPtr CreateConfiguredJob()
    {
        IntPtr hJob = CreateJobObject(IntPtr.Zero, null);
        if (hJob == IntPtr.Zero) return IntPtr.Zero;
        try
        {
            var info = new JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
            uint len = (uint)Marshal.SizeOf(typeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
            if (!SetInformationJobObject(hJob, JobObjectExtendedLimitInformation, ref info, len))
            {
                CloseHandle(hJob);
                return IntPtr.Zero;
            }
            return hJob;
        }
        catch
        {
            CloseHandle(hJob);
            return IntPtr.Zero;
        }
    }

    private static IntPtr AttachProcessTreeToJob(IntPtr hJob, IntPtr procHandle, int rootPid, long rootStartFileTime)
    {
        if (hJob == IntPtr.Zero) return IntPtr.Zero;
        try
        {
            if (!AssignProcessToJobObject(hJob, procHandle))
            {
                CloseHandle(hJob);
                return IntPtr.Zero;
            }
            if (rootStartFileTime > 0)
            {
                foreach (int childPid in CollectDescendantPids(rootPid, rootStartFileTime))
                {
                    IntPtr hChild = OpenProcess(
                        PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE,
                        false,
                        childPid);
                    if (hChild == IntPtr.Zero) continue;
                    try
                    {
                        long childBirth = GetHandleCreationFileTime(hChild);
                        if (childBirth != 0 && childBirth >= rootStartFileTime)
                        {
                            AssignProcessToJobObject(hJob, hChild);
                        }
                    }
                    finally
                    {
                        CloseHandle(hChild);
                    }
                }
            }
            return hJob;
        }
        catch
        {
            CloseHandle(hJob);
            return IntPtr.Zero;
        }
    }

    public static bool TerminateTrackedTree(int rootPid, long expectedBirthFileTime)
    {
        if (rootPid <= 0 || expectedBirthFileTime <= 0) return false;
        long currentRootBirth = GetPidCreationFileTime(rootPid);
        if (currentRootBirth != 0 && currentRootBirth != expectedBirthFileTime)
        {
            return false;
        }
        bool sawKillFailure = false;
        var seenChildren = new Dictionary<int, long>();
        for (int sweep = 0; sweep < 3; sweep++)
        {
            long recheck = GetPidCreationFileTime(rootPid);
            if (recheck != 0 && recheck != expectedBirthFileTime)
            {
                return false;
            }
            List<int> descendants = CollectDescendantPids(rootPid, expectedBirthFileTime);
            bool killedAny = false;
            for (int i = descendants.Count - 1; i >= 0; i--)
            {
                int childPid = descendants[i];
                long childBirth = GetPidCreationFileTime(childPid);
                if (childBirth == 0 || childBirth < expectedBirthFileTime) continue;
                seenChildren[childPid] = childBirth;
                IntPtr h = OpenProcess(PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, false, childPid);
                if (h == IntPtr.Zero)
                {
                    if (GetPidCreationFileTime(childPid) == childBirth) sawKillFailure = true;
                    continue;
                }
                try
                {
                    if (GetHandleCreationFileTime(h) == childBirth)
                    {
                        bool termOk = TerminateProcess(h, 1);
                        uint waitRes = WaitForSingleObject(h, 5000);
                        if ((!termOk || waitRes != 0) && GetHandleCreationFileTime(h) == childBirth)
                        {
                            sawKillFailure = true;
                        }
                        else
                        {
                            killedAny = true;
                        }
                    }
                }
                finally
                {
                    CloseHandle(h);
                }
            }
            bool killedRoot = false;
            if (sweep == 0 && recheck == expectedBirthFileTime)
            {
                IntPtr hRoot = OpenProcess(PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, false, rootPid);
                if (hRoot == IntPtr.Zero)
                {
                    if (GetPidCreationFileTime(rootPid) == expectedBirthFileTime) sawKillFailure = true;
                }
                else
                {
                    try
                    {
                        if (GetHandleCreationFileTime(hRoot) == expectedBirthFileTime)
                        {
                            bool rootTermOk = TerminateProcess(hRoot, 1);
                            uint rootWait = WaitForSingleObject(hRoot, 5000);
                            if ((!rootTermOk || rootWait != 0) && GetHandleCreationFileTime(hRoot) == expectedBirthFileTime)
                            {
                                sawKillFailure = true;
                            }
                            else
                            {
                                killedRoot = true;
                            }
                        }
                    }
                    finally
                    {
                        CloseHandle(hRoot);
                    }
                }
            }
            if (!killedAny && !killedRoot) break;
        }
        if (GetPidCreationFileTime(rootPid) == expectedBirthFileTime) return false;
        foreach (var kv in seenChildren)
        {
            if (GetPidCreationFileTime(kv.Key) == kv.Value) return false;
        }
        return !sawKillFailure;
    }

    private static void KillProcessTree(Process proc, IntPtr hJob, int rootPid, long rootStartFileTime)
    {
        var waitHandles = new List<IntPtr>();
        try
        {
            if (rootStartFileTime > 0)
            {
                // Snapshot and pin bottom-up handles before termination so fast parent
                // exits cannot break the parent-child chain or skip kernel waits.
                var descendants = CollectDescendantPids(rootPid, rootStartFileTime);
                var pids = new List<int>(descendants.Count + 1);
                for (int i = descendants.Count - 1; i >= 0; i--)
                {
                    pids.Add(descendants[i]);
                }
                pids.Add(rootPid);
                foreach (int pid in pids)
                {
                    IntPtr h = OpenProcess(PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, false, pid);
                    if (h == IntPtr.Zero) continue;
                    long birth = GetHandleCreationFileTime(h);
                    if (birth == 0 || (pid == rootPid ? birth != rootStartFileTime : birth < rootStartFileTime))
                    {
                        CloseHandle(h);
                        continue;
                    }
                    waitHandles.Add(h);
                }
            }
            if (hJob != IntPtr.Zero)
            {
                try { TerminateJobObject(hJob, 1); } catch { }
            }
            foreach (IntPtr h in waitHandles)
            {
                try { TerminateProcess(h, 1); } catch { }
            }
            foreach (IntPtr h in waitHandles)
            {
                try { WaitForSingleObject(h, 5000); } catch { }
            }
        }
        finally
        {
            foreach (IntPtr h in waitHandles)
            {
                try { CloseHandle(h); } catch { }
            }
        }
        try
        {
            if (rootStartFileTime > 0)
            {
                TerminateTrackedTree(rootPid, rootStartFileTime);
            }
        }
        catch { }
        try
        {
            long handleBirth = GetHandleCreationFileTime(proc.Handle);
            if ((rootStartFileTime <= 0 || handleBirth == 0 || handleBirth == rootStartFileTime) && !proc.HasExited)
            {
                proc.Kill();
                proc.WaitForExit(5000);
            }
        }
        catch { }
    }
}
'@

$target = Resolve-CodexTarget
$homes = @(Get-CodexHomes)

$invocationMode = Get-InvocationMode -Arguments $CodexArgs
$isHelpOrVersion = $invocationMode.IsHelpOrVersion

$hasPipelineInput = $MyInvocation.ExpectingInput
$hasOsStdin = (-not $hasPipelineInput) -and (-not $isHelpOrVersion) -and [Console]::IsInputRedirected

[byte[]]$stdinBytes = $null
$hasStdin = $false
if ($hasPipelineInput) {
    $pipelineItems = @($input)
    if ($pipelineItems.Count -eq 0 -or ($pipelineItems.Count -eq 1 -and ($null -eq $pipelineItems[0] -or $pipelineItems[0] -eq ''))) {
        $stdinBytes = [byte[]]@()
    } else {
        $joined = ($pipelineItems | ForEach-Object { if ($null -eq $_) { '' } else { "$_" } }) -join "`n"
        $stdinBytes = [System.Text.Encoding]::UTF8.GetBytes($joined)
    }
    $hasStdin = $true
} elseif ($hasOsStdin) {
    $ms = [System.IO.MemoryStream]::new()
    try {
        [Console]::OpenStandardInput().CopyTo($ms)
        $stdinBytes = $ms.ToArray()
    } finally {
        $ms.Dispose()
    }
    $hasStdin = $true
}

$isNonInteractive = Test-NonInteractiveInvocation -Arguments $CodexArgs -HasInput $hasStdin
$originalCodexHome = $env:CODEX_HOME

try {
    if (-not $isNonInteractive) {
        $env:CODEX_HOME = $homes[0]
        $fullArgs = @($target.PrefixArgs) + @($CodexArgs)
        & $target.FileName @fullArgs
        if ($null -eq $LASTEXITCODE) { exit 1 }
        exit $LASTEXITCODE
    }

    $fullArgs = @($target.PrefixArgs) + @($CodexArgs)
    for ($i = 0; $i -lt $homes.Count; $i++) {
        $homeDir = $homes[$i]
        $env:CODEX_HOME = $homeDir
        if ($i -gt 0) {
            [Console]::Error.WriteLine("[codex_fallback] Quota/rate-limit hit on previous account. Switching CODEX_HOME to: $homeDir")
        }

        $exitCode = 1
        $result = $null
        try {
            $stdoutCallback = if ([Console]::IsOutputRedirected) { $null } else { { param($l) Write-Output $l } }
            $result = [CodexProcessRunner]::Run($target.FileName, [string[]]$fullArgs, $stdinBytes, $hasStdin, $stdoutCallback)
            $exitCode = $result.ExitCode
        } catch {
            [Console]::Error.WriteLine("[codex_fallback] Failed to launch '$($target.FileName)': $($_.Exception.Message)")
            exit 1
        }

        if ($exitCode -eq 0) {
            exit 0
        }

        $hasNext = ($i + 1) -lt $homes.Count
        if ($hasNext -and (Test-QuotaOrLimitError -StderrText $result.StderrText -StdoutText $result.StdoutText)) {
            continue
        }

        exit $exitCode
    }
} finally {
    if ($null -eq $originalCodexHome) {
        Remove-Item Env:CODEX_HOME -ErrorAction SilentlyContinue
    } else {
        $env:CODEX_HOME = $originalCodexHome
    }
}
