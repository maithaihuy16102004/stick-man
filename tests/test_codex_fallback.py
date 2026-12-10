import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
FALLBACK_SCRIPT = REPO_ROOT / "scripts" / "codex_fallback.ps1"


class CodexFallbackTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="codex_fallback_test_"))
        self.addCleanup(lambda: shutil.rmtree(self.temp_dir, ignore_errors=True))
        self.bin_dir = self.temp_dir / "bin"
        self.bin_dir.mkdir()
        self.home1 = self.temp_dir / "home1"
        self.home2 = self.temp_dir / "home2"
        self.home1.mkdir()
        self.home2.mkdir()
        self.log_file = self.temp_dir / "calls.jsonl"

        # Mimic the real npm Codex CLI layout: codex.ps1 + node_modules/@openai/codex/bin/codex.js
        # so Resolve-CodexTarget runs node.exe directly via CodexProcessRunner without PowerShell 5.1 BOM/quote mangling.
        codex_js_dir = self.bin_dir / "node_modules" / "@openai" / "codex" / "bin"
        codex_js_dir.mkdir(parents=True)
        self.fake_js = codex_js_dir / "codex.js"
        self.fake_js.write_text(
            "import fs from 'node:fs';\n"
            "const logPath = process.env.FAKE_LOG_FILE;\n"
            "const mode = process.env.FAKE_CODEX_MODE || 'ok';\n"
            "if (mode === 'large_io_before_stdin') {\n"
            "  process.stdout.write('O'.repeat(131072) + '\\n');\n"
            "  process.stderr.write('E'.repeat(131072) + '\\n');\n"
            "}\n"
            "const stdinBuf = fs.readFileSync(0);\n"
            "const entry = {\n"
            "  codex_home: process.env.CODEX_HOME ?? null,\n"
            "  argv: process.argv.slice(2),\n"
            "  stdin_b64: stdinBuf.toString('base64'),\n"
            "};\n"
            "fs.appendFileSync(logPath, JSON.stringify(entry) + '\\n', 'utf8');\n"
            "if (mode === 'quota_then_ok' && process.env.CODEX_HOME === process.env.FAKE_FAIL_HOME) {\n"
            "  process.stderr.write(\"ERROR: You've hit your usage limit (usage_limit_reached).\\n\");\n"
            "  process.exit(1);\n"
            "}\n"
            "if (mode === 'curly_usage_limit' && process.env.CODEX_HOME === process.env.FAKE_FAIL_HOME) {\n"
            "  process.stderr.write(\"ERROR: You\u2019ve hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again at Dec 10th, 2026 3:54 PM.\\n\");\n"
            "  process.exit(1);\n"
            "}\n"
            "if (mode === 'out_of_credits' && process.env.CODEX_HOME === process.env.FAKE_FAIL_HOME) {\n"
            "  process.stdout.write('ERROR: Your workspace is out of credits. Ask your workspace owner to refill in order to continue.\\n');\n"
            "  process.exit(1);\n"
            "}\n"
            "if (mode === 'non_quota_with_quota_word') {\n"
            "  process.stdout.write('Review note: mention of quota and 429 in text\\n');\n"
            "  process.stderr.write('ERROR: syntax error in target file\\n');\n"
            "  process.exit(3);\n"
            "}\n"
            "if (mode === 'non_quota_fail') {\n"
            "  process.stderr.write('ERROR: unknown argument --bad-flag\\n');\n"
            "  process.exit(2);\n"
            "}\n"
            "if (mode === 'all_quota') {\n"
            "  process.stderr.write('ERROR: rate_limit_exceeded HTTP 429\\n');\n"
            "  process.exit(1);\n"
            "}\n"
            "if (mode === 'stderr_check') {\n"
            "  process.stdout.write('STDOUT_ONLY_LINE\\n');\n"
            "  process.stderr.write('STDERR_ONLY_LINE\\n');\n"
            "  process.exit(0);\n"
            "}\n"
            "process.stdout.write(`CODEX_APPROVED from ${process.env.CODEX_HOME}\\n`);\n"
            "process.exit(0);\n",
            encoding="utf-8",
        )
        (codex_js_dir.parent / "package.json").write_text('{"type":"module"}', encoding="utf-8")

        shim_ps1 = self.bin_dir / "codex.ps1"
        shim_ps1.write_text("# marker shim for Resolve-CodexTarget\n", encoding="utf-8")

    def _find_node_dir(self) -> str | None:
        which_node = shutil.which("node")
        if which_node:
            return str(Path(which_node).parent)
        prog = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        candidates = [
            prog / "nodejs" / "node.exe",
            *sorted(prog.glob("WindowsApps/OpenAI.Codex_*/app/resources/cua_node/bin/node.exe"), reverse=True),
        ]
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            candidates.extend(sorted((Path(local_app) / "Microsoft/WinGet/Packages").glob("OpenJS.NodeJS*/node-*/node.exe"), reverse=True))
        for cand in candidates:
            if cand.is_file():
                return str(cand.parent)
        return None

    def _base_env(self, mode: str, homes: str | None = None):
        node_dir = self._find_node_dir()
        if not node_dir:
            self.skipTest("Node.js executable not available on host")
        env = os.environ.copy()
        env["PATH"] = f"{self.bin_dir}{os.pathsep}{node_dir}{os.pathsep}{env.get('PATH', '')}"
        env["FAKE_LOG_FILE"] = str(self.log_file)
        env["FAKE_CODEX_MODE"] = mode
        env["FAKE_FAIL_HOME"] = str(self.home1)
        if homes is not None:
            env["CODEX_FALLBACK_HOMES"] = homes
        else:
            env["CODEX_FALLBACK_HOMES"] = f"{self.home1};{self.home2}"
        return env

    def _read_calls(self):
        return [
            json.loads(line)
            for line in self.log_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def _run_fallback(self, mode: str, stdin_bytes: bytes = b"hello prompt\n", extra_args=None, homes=None):
        args = extra_args or ["exec", "--skip-git-repo-check", "review"]
        return subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(FALLBACK_SCRIPT),
                *args,
            ],
            input=stdin_bytes,
            capture_output=True,
            env=self._base_env(mode, homes=homes),
            timeout=30,
        )

    def test_primary_success_does_not_fallback(self):
        proc = self._run_fallback("ok")
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["codex_home"], str(self.home1))

    def test_quota_error_falls_back_and_preserves_exact_stdin_variants(self):
        payloads = [
            b"",
            b"no trailing newline",
            b"line1\nline2\n\n",
            "Tiếng Việt có dấu UTF-8".encode("utf-8"),
            b"null\x00byte\x00inside",
        ]
        cmd = f'& "{FALLBACK_SCRIPT}" exec --skip-git-repo-check review'
        for idx, payload in enumerate(payloads):
            self.log_file.unlink(missing_ok=True)
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                input=payload,
                capture_output=True,
                env=self._base_env("quota_then_ok"),
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, f"payload {idx}: {proc.stderr}")
            calls = self._read_calls()
            self.assertEqual(len(calls), 2)
            self.assertEqual(base64.b64decode(calls[0]["stdin_b64"]), payload)
            self.assertEqual(base64.b64decode(calls[1]["stdin_b64"]), payload)

    def test_powershell_pipeline_empty_string_sends_zero_bytes(self):
        env = self._base_env("quota_then_ok")
        cmd = f'"" | & "{FALLBACK_SCRIPT}" exec --skip-git-repo-check review'
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            capture_output=True,
            env=env,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual(len(calls), 2)
        self.assertEqual(base64.b64decode(calls[1]["stdin_b64"]), b"")

    def test_stdout_and_stderr_remain_strictly_separated(self):
        proc = self._run_fallback("stderr_check")
        self.assertEqual(proc.returncode, 0)
        stdout = proc.stdout.decode("utf-8")
        stderr = proc.stderr.decode("utf-8")
        self.assertIn("STDOUT_ONLY_LINE", stdout)
        self.assertNotIn("STDERR_ONLY_LINE", stdout)
        self.assertIn("STDERR_ONLY_LINE", stderr)
        self.assertNotIn("STDOUT_ONLY_LINE", stderr)

    def test_non_quota_error_with_word_quota_does_not_fallback(self):
        proc = self._run_fallback("non_quota_with_quota_word")
        self.assertEqual(proc.returncode, 3)
        calls = self._read_calls()
        self.assertEqual(len(calls), 1)

    def test_non_quota_error_stops_immediately(self):
        proc = self._run_fallback("non_quota_fail")
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(len(self._read_calls()), 1)

    def test_all_accounts_exhausted_returns_nonzero(self):
        proc = self._run_fallback("all_quota")
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(len(self._read_calls()), 2)

    def test_special_characters_in_arguments_preserved(self):
        special = 'prompt with "quotes" & | %TEMP% and spaces'
        proc = self._run_fallback("ok", extra_args=["exec", "--skip-git-repo-check", special])
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual(calls[0]["argv"], ["exec", "--skip-git-repo-check", special])

    def test_duplicate_and_empty_homes_deduplicated(self):
        homes = f" ; {self.home1} ; {self.home1} ;; {self.home2} ; "
        proc = self._run_fallback("all_quota", homes=homes)
        self.assertNotEqual(proc.returncode, 0)
        calls = self._read_calls()
        self.assertEqual([c["codex_home"] for c in calls], [str(self.home1), str(self.home2)])

    def test_codex_home_restored_after_exception_or_run(self):
        env = self._base_env("ok", homes=str(self.home1))
        env["CODEX_HOME"] = str(self.temp_dir / "original_home")
        cmd = (
            f'$null = & "{FALLBACK_SCRIPT}" exec --help; '
            'Write-Output "RESTORED:$($env:CODEX_HOME)"'
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(f"RESTORED:{env['CODEX_HOME']}", proc.stdout)

    def test_missing_codex_executable_returns_nonzero(self):
        env = self._base_env("ok")
        env["PATH"] = str(self.temp_dir / "empty_bin")
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(FALLBACK_SCRIPT), "exec", "hi"],
            input=b"",
            capture_output=True,
            env=env,
            timeout=30,
        )
        self.assertNotEqual(proc.returncode, 0)

    def test_profile_named_review_treated_as_interactive_not_subcommand(self):
        # Test Test-NonInteractiveInvocation directly by dot-sourcing/inspecting or passing --profile review --help vs interactive
        cmd = (
            f'$src = Get-Content -LiteralPath "{FALLBACK_SCRIPT}" -Raw; '
            "$fnEnd = $src.IndexOf('Add-Type'); "
            "$script:PSCommandPath = ''; "
            "Invoke-Expression $src.Substring(0, $fnEnd); "
            '$r1 = Test-NonInteractiveInvocation -Arguments @("--profile", "review") -HasInput $false; '
            '$r2 = Test-NonInteractiveInvocation -Arguments @("-c", "model=o3", "exec", "hi") -HasInput $false; '
            '$m3 = Get-InvocationMode -Arguments @("exec", "--", "--help"); '
            '$m4 = Get-InvocationMode -Arguments @("--profile", "--help"); '
            '$m5 = Get-InvocationMode -Arguments @("--", "exec"); '
            '$m6 = Get-InvocationMode -Arguments @("hello", "--help"); '
            'Write-Output "R1=$r1;R2=$r2;H3=$($m3.IsHelpOrVersion);H4=$($m4.IsHelpOrVersion);N5=$($m5.IsNonInteractive);H5=$($m5.IsHelpOrVersion);N6=$($m6.IsNonInteractive);H6=$($m6.IsHelpOrVersion)"'
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("R1=False;R2=True;H3=False;H4=False;N5=False;H5=False;N6=True;H6=True", proc.stdout)

    def test_large_stdin_and_concurrent_stdout_stderr_no_deadlock(self):
        large_stdin = b"0123456789ABCDEF\n" * 16384  # 272 KB > OS pipe buffer
        cmd = f'& "{FALLBACK_SCRIPT}" exec --skip-git-repo-check review'
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            input=large_stdin,
            capture_output=True,
            env=self._base_env("large_io_before_stdin"),
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual(len(calls), 1)
        self.assertEqual(base64.b64decode(calls[0]["stdin_b64"]), large_stdin)
        self.assertIn("O" * 1024, proc.stdout.decode("utf-8"))
        self.assertIn("E" * 1024, proc.stderr.decode("utf-8"))

    def test_help_flag_after_double_dash_preserves_redirected_stdin(self):
        payload = b"prompt literally mentioning --help"
        proc = self._run_fallback("ok", stdin_bytes=payload, extra_args=["exec", "--", "--help"])
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual(calls[0]["argv"], ["exec", "--", "--help"])
        self.assertEqual(base64.b64decode(calls[0]["stdin_b64"]), payload)

    def test_curly_apostrophe_usage_limit_triggers_fallback(self):
        proc = self._run_fallback("curly_usage_limit")
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual([c["codex_home"] for c in calls], [str(self.home1), str(self.home2)])

    def test_auto_discovery_single_and_multi_profile(self):
        fake_profile = self.temp_dir / "profile"
        primary = fake_profile / ".codex"
        acc2 = fake_profile / ".codex-acc2"
        primary.mkdir(parents=True)
        acc2.mkdir(parents=True)

        env = self._base_env("ok")
        env.pop("CODEX_FALLBACK_HOMES", None)
        env.pop("CODEX_HOME", None)
        env["USERPROFILE"] = str(fake_profile)
        env["FAKE_FAIL_HOME"] = str(primary)

        proc1 = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(FALLBACK_SCRIPT), "exec", "review"],
            input=b"",
            capture_output=True,
            env=env,
            timeout=30,
        )
        self.assertEqual(proc1.returncode, 0, proc1.stderr.decode("utf-8", "replace"))
        self.assertEqual(self._read_calls()[0]["codex_home"], str(primary))

        (acc2 / "auth.json").write_text("{}", encoding="utf-8")
        self.log_file.unlink(missing_ok=True)
        env["FAKE_CODEX_MODE"] = "quota_then_ok"
        proc2 = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(FALLBACK_SCRIPT), "exec", "review"],
            input=b"",
            capture_output=True,
            env=env,
            timeout=30,
        )
        self.assertEqual(proc2.returncode, 0, proc2.stderr.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual([c["codex_home"] for c in calls], [str(primary), str(acc2)])

    def test_npm_codex_js_without_node_fails_fast(self):
        env = os.environ.copy()
        sys_root = env.get("SystemRoot", r"C:\Windows")
        env["PATH"] = os.pathsep.join([
            str(self.bin_dir),
            str(Path(sys_root) / "System32"),
            str(Path(sys_root) / "System32" / "WindowsPowerShell" / "v1.0"),
        ])
        env["CODEX_FALLBACK_HOMES"] = f"{self.home1};{self.home2}"
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(FALLBACK_SCRIPT), "exec", "hi"],
            input=b"",
            capture_output=True,
            env=env,
            timeout=30,
        )
        self.assertNotEqual(proc.returncode, 0)
        stderr = proc.stderr.decode("utf-8", "replace")
        self.assertIn("could not locate 'node'", stderr)
        self.assertFalse(self.log_file.exists())

    def test_large_output_is_bounded_and_still_triggers_quota_fallback(self):
        # Emit >256 KB stdout + >128 KB stderr with quota error at tail, testing BoundedTailBuffer directly.
        raw_py = (
            "import sys; "
            "sys.stdout.write(('A'*1023 + '\\n')*300); "
            "sys.stderr.write(('E'*1023 + '\\n')*160); "
            "sys.stderr.write(\"You've hit your usage limit.\\n\"); "
            "sys.exit(1)"
        )
        b64 = base64.b64encode(raw_py.encode("utf-8")).decode("ascii")
        cmd = (
            f'$src = Get-Content -LiteralPath "{FALLBACK_SCRIPT}" -Raw; '
            "$fnEnd = $src.IndexOf('$target = Resolve-CodexTarget'); "
            "$script:PSCommandPath = ''; "
            "Invoke-Expression $src.Substring(0, $fnEnd); "
            f"$pyExe = '{sys.executable}'; "
            f"$pyScript = 'import base64; exec(base64.b64decode(\"{b64}\").decode())'; "
            "$pyCmd = [string[]]@('-c', $pyScript); "
            "$r = [CodexProcessRunner]::Run($pyExe, $pyCmd, [byte[]]@(), $false, { param($l) }); "
            "$hit = Test-QuotaOrLimitError -StderrText $r.StderrText -StdoutText $r.StdoutText; "
            'Write-Output "OUTLEN=$($r.StdoutText.Length);ERRLEN=$($r.StderrText.Length);HIT=$hit;EXIT=$($r.ExitCode)"'
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("HIT=True;EXIT=1", proc.stdout)
        # Both captured tails must stay bounded at <= 65536 chars instead of ~460 KB unbounded.
        for key in ("OUTLEN=", "ERRLEN="):
            idx = proc.stdout.index(key) + len(key)
            val = int(proc.stdout[idx:proc.stdout.index(";", idx)])
            self.assertLessEqual(val, 65536)
            self.assertGreater(val, 0)

    def test_callback_exception_kills_and_waits_child_process(self):
        raw_py = (
            "import os, subprocess, sys, time; "
            "gc = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
            "print(f'{os.getpid()},{gc.pid}', flush=True); "
            "time.sleep(30)"
        )
        b64 = base64.b64encode(raw_py.encode("utf-8")).decode("ascii")
        cmd = (
            f'$src = Get-Content -LiteralPath "{FALLBACK_SCRIPT}" -Raw; '
            "$fnEnd = $src.IndexOf('$target = Resolve-CodexTarget'); "
            "$script:PSCommandPath = ''; "
            "Invoke-Expression $src.Substring(0, $fnEnd); "
            "$script:childPid = 0; $script:grandPid = 0; "
            f"$py = '{sys.executable}'; "
            f"$code = 'import base64; exec(base64.b64decode(\"{b64}\").decode())'; "
            "$cb = [System.Action[string]]{ param($ln) "
            "$parts = $ln.Split(','); "
            "$script:childPid = [int]$parts[0]; "
            "$script:grandPid = [int]$parts[1]; "
            "throw [System.InvalidOperationException]::new('cb boom') }; "
            "$threw = $false; "
            "try { [CodexProcessRunner]::Run($py, [string[]]@('-u', '-c', $code), [byte[]]@(), $false, $cb) } "
            "catch { $threw = $true }; "
            "$alive = $null -ne (Get-Process -Id $script:childPid -ErrorAction SilentlyContinue); "
            "$galive = $null -ne (Get-Process -Id $script:grandPid -ErrorAction SilentlyContinue); "
            'Write-Output "PID=$($script:childPid);GPID=$($script:grandPid);THREW=$threw;ALIVE=$alive;GALIVE=$galive"'
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("THREW=True;ALIVE=False;GALIVE=False", proc.stdout)

    def test_terminate_tracked_tree_rejects_mismatched_birth_token(self):
        live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            cmd = (
                f'$src = Get-Content -LiteralPath "{FALLBACK_SCRIPT}" -Raw; '
                "$fnEnd = $src.IndexOf('$target = Resolve-CodexTarget'); "
                "$script:PSCommandPath = ''; "
                "Invoke-Expression $src.Substring(0, $fnEnd); "
                "$badArgs = [CodexProcessRunner]::TerminateTrackedTree(0, 12345); "
                f"$res = [CodexProcessRunner]::TerminateTrackedTree({live.pid}, 12345); "
                f"$alive = $null -ne (Get-Process -Id {live.pid} -ErrorAction SilentlyContinue); "
                f"$realBirth = (Get-Process -Id {live.pid}).StartTime.ToFileTimeUtc(); "
                f"$killedOk = [CodexProcessRunner]::TerminateTrackedTree({live.pid}, $realBirth); "
                f"$deadAfter = $null -eq (Get-Process -Id {live.pid} -ErrorAction SilentlyContinue); "
                'Write-Output "BAD=$badArgs;RES=$res;ALIVE=$alive;KILLED=$killedOk;DEAD=$deadAfter"'
            )
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("BAD=False;RES=False;ALIVE=True;KILLED=True;DEAD=True", proc.stdout)
        finally:
            if live.poll() is None:
                live.kill()
            live.wait(timeout=5)

    def test_bounded_line_queue_unblocks_on_callback_exception_during_burst(self):
        raw_py = "import sys; print('\\n'.join(f'L{i}' for i in range(3000)), flush=True)"
        b64 = base64.b64encode(raw_py.encode("utf-8")).decode("ascii")
        cmd = (
            f'$src = Get-Content -LiteralPath "{FALLBACK_SCRIPT}" -Raw; '
            "$fnEnd = $src.IndexOf('$target = Resolve-CodexTarget'); "
            "$script:PSCommandPath = ''; "
            "Invoke-Expression $src.Substring(0, $fnEnd); "
            "$count = 0; $threw = $false; "
            f"$py = '{sys.executable}'; "
            f"$code = 'import base64; exec(base64.b64decode(\"{b64}\").decode())'; "
            "$cb = [System.Action[string]]{ param($ln) $script:count++; if ($script:count -ge 5) { throw [System.InvalidOperationException]::new('burst abort') } }; "
            "$sw = [System.Diagnostics.Stopwatch]::StartNew(); "
            "try { [CodexProcessRunner]::Run($py, [string[]]@('-u', '-c', $code), [byte[]]@(), $false, $cb) } "
            "catch { $threw = $true }; "
            "$sw.Stop(); "
            'Write-Output "THREW=$threw;MS=$([int]$sw.ElapsedMilliseconds);CNT=$($script:count)"'
        )
        self.assertIn("BlockingCollection<string>(1024)", FALLBACK_SCRIPT.read_text(encoding="utf-8"))
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("THREW=True;", proc.stdout)
        ms_idx = proc.stdout.index("MS=") + 3
        ms_val = int(proc.stdout[ms_idx:proc.stdout.index(";", ms_idx)])
        self.assertLess(ms_val, 10000)

    def test_out_of_credits_stdout_triggers_home_fallback(self):
        proc = self._run_fallback("out_of_credits")
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertIn(f"CODEX_APPROVED from {self.home2}", proc.stdout.decode("utf-8", "replace"))
        calls = self._read_calls()
        self.assertEqual([c["codex_home"] for c in calls], [str(self.home1), str(self.home2)])


if __name__ == "__main__":
    unittest.main()
