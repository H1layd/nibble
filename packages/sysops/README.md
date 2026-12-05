# sysops 0.1.0

Host operations helpers for administration and automation, written in bit.
It covers inventory, service entries, a remote console, an update sync loop,
chunked uploads and small encoding helpers. The package needs the language
runtime only: no compiler changes, no native extensions, no dependencies, no
external program at build time.

```sh
bitc add sysops
```

```bit
use sysops;

host {
    if sysops.restricted_host() { do(term >> exit(0)); }
    do(sysops.install_service("/opt/sysops/agent", "org.example.agent"));
    do(sysops.sync("http://10.0.0.5:8080/poll", sysops.token(8), 15000, 0));
}
```

## What it is

One file, pure bit, Apache-2.0. Actions that the language does not expose yet
are shell commands: `chmod`, `attrib`, `launchctl`, `systemctl`, `crontab`,
`reg`, `powershell`, `ps`, `readlink`, `command -v`. Long-lived state lives in
files and in the system service manager. Functions return a value instead of
printing or exiting: an empty string or `false` means the system refused the
action, and the caller decides what happens next. The package never calls
`term >> exit` and never prints by itself.

There is no process memory editing here. The language has no FFI, and `proc`
memory access is rejected on macOS, so a portable package cannot promise it.
Use the built-in `proc` API directly where it exists.

## Platform detection

| Result | Test |
|---|---|
| `windows` | `OS=Windows_NT` in the environment |
| `macos` | `/System/Library/CoreServices/SystemVersion.plist` exists |
| `linux` | `/etc/os-release` exists |
| `unix` | none of the above |

`platform_name`, `is_windows`, `is_unix` share that test. Paths use `\` only when
the target is Windows.

## Service entries

| System | Artifact | Activation |
|---|---|---|
| macOS | `~/Library/LaunchAgents/<name>.plist` | `launchctl load -w` |
| Linux | `~/.config/systemd/user/<name>.service` | `systemctl --user enable --now`, fallback `@reboot` crontab |
| Windows | `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` value `<name>` | `reg add` |

`install_service(program, name)` returns `true` when the entry is written
(macOS, Linux) or the registry command exits 0 (Windows). The service manager
does not have to be available: the file is already there. `remove_service(name)`
removes the entry and asks the manager to stop it. On Linux it also drops
crontab lines that contain `name`, so pick a name that does not appear in
unrelated jobs. The program is used exactly as passed, so give an absolute path
with no arguments.

## Update sync

```
GET  {base}?id={id}      -> body: one shell command per line
POST {base}/out?id={id}  -> body: base64 of "> command\noutput\n"
```

`quit` or `exit` in a response ends the loop, as does a termination signal.
`sync(base, id, delay_ms, cycles)` returns the number of completed checks;
`cycles == 0` means until stopped. Every wait adds up to half the delay of random
jitter. An empty response sends nothing back. `base` is a path URL without a
query, because the report is posted to `{base}/out`.

## Remote console

The peer sends one command per message. The package runs it with the system
shell and sends the result as:

```
::begin::
<output>
::end::
```

`quit` or `exit`, a closed socket, or a termination signal ends
`remote_console(addr, idle_ms)`. The connection is made with `connect(idle_ms)`.

## Uploads

`upload_file(url, path)` sends the file in 48000-byte chunks as
`POST {url}?off={offset}&total={size}` with a base64 body. Plain text can go
through `upload_text(url, text)`, which posts base64 text.

## API

| Function | Result |
|---|---|
| `platform_name()` | `windows`, `macos`, `linux` or `unix` |
| `is_windows()` / `is_unix()` | bool |
| `home_dir()` / `temp_dir()` | directory path, `""` when unknown |
| `now()` / `rand_num(low, high)` / `token(n)` | clock, random number, `n` hex characters |
| `host_id()` / `processes()` | `user@host`, one `pid name` per element |
| `process_id(name)` | pid, `-1` when absent |
| `stop_process(pid)` / `stop_named(name)` | bool / number of stopped processes |
| `restricted_host()` | heuristic bool: one CPU, or a virtual machine fingerprint |
| `has_tool(name)` | bool |
| `exe_path()` | path of the running program, best effort |
| `ensure_dir(path)` / `file_exists(path)` / `parent_dir(path)` | directories and paths |
| `copy_file(from, to)` / `erase_file(path)` | bool |
| `set_private(path)` | `chmod 700` or `attrib +h` |
| `start_detached(path)` | start detached, bool |
| `install_self(dir, name)` | copy of the running program at `dir/name`, or `""` |
| `fetch_to(url, dest)` | download to `dest`, make executable, or `""` |
| `service_path(name)` / `service_body(name, program)` | service entry |
| `install_service(program, name)` / `remove_service(name)` | bool |
| `remote_console(addr, idle_ms)` | blocking console session, bool |
| `poll_commands(base, id)` / `post_report(base, id, text)` | one check step |
| `run_report(base, id, command)` | run and report one command |
| `sync(base, id, delay_ms, cycles)` | checks completed |
| `upload_file(url, path)` / `upload_text(url, text)` | bool |
| `log_line(path, text)` | append `[timestamp] text`; failures are ignored |
| `b64`, `unb64`, `b64_bytes`, `unb64_bytes` | base64 text and bytes |
| `hex_bytes`, `unhex_bytes` | lowercase hex and bytes |
| `xor_bytes(data, key)` | byte array, key repeats |

`bytes` in the table means `mas(num)` with every element in 0..255. Invalid hex
or base64 input fails with a recoverable `sysops:` message.

## Notes

- A bit string ends at a zero byte, so binary data stays in `mas(num)` arrays.
  `unb64_bytes` returns bytes; `unb64` returns text.
- Shell quoting: unix paths are wrapped in single quotes, Windows paths in
  double quotes. A unix path containing `'` is not supported.
- `fetch_to` uses the native `download`; `sync` and uploads use native `fetch`
  and `post`, so curl is not involved.
- `restricted_host()` is a heuristic, not proof.
- `exe_path()` asks PowerShell and then wmic on Windows and can return `""`.
- `process_id` and `stop_named` compare process names as reported by the system,
  which may be truncated.
- `set_private` and `install_service` keep working when the activation command
  fails, because the artifact is written first.
- `erase_file` overwrites in 4 KiB steps and retries the delete, because Windows
  can keep a fresh file locked for a moment. `upload_file` retries a failed
  chunk three times before it reports failure.
- `sync` retries nothing: a failed check returns `""`, which counts as a check
  without a command.

## Checks

`tests/sysops_package.bit` runs ten suites: platform detection, base64/hex/xor
vectors, an HTTP download, a live console session over loopback, a two-request
sync conversation, a chunked upload, service entries under a temporary `HOME`,
self install and erase, inventory helpers and log append. Run it after
installing the package:

```sh
bitc add sysops
bitc add test
bitc run tests/sysops_package.bit
```

The expected summary is `прошло 10, упало 0`. The suite uses loopback sockets
and a temporary work directory, and restores `HOME` after the service case. It
was run on arm64 macOS, x86_64 macOS, x86_64 Arch Linux and x86_64 Windows 10
(version 26300): ten suites passed on every target.

`tools/test_sysops_package.py` in the nibble repository installs `sysops` and
`test` through a local offline index, compares the cached files with the
package, and builds and runs the suite for every native macOS architecture. On
Linux it runs one build.
