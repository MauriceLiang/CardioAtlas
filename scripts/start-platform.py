#!/usr/bin/env python3
"""初始化正式数据，并启动 CardioAtlas 的 FastAPI 与 Vite。"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
API_URL = "http://127.0.0.1:8001"
WEB_URL = "http://127.0.0.1:5174"
API_READY_TIMEOUT = 90
WEB_READY_TIMEOUT = 30
SHUTDOWN_TIMEOUT = 10


class StartupError(RuntimeError):
    """用户可操作的启动错误。"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="校验并导入正式数据后，一键启动 CardioAtlas 前后端。"
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="启动后不自动打开浏览器（也可设置 CARDIOATLAS_OPEN_BROWSER=false）",
    )
    return parser.parse_args()


def read_env_file(path: Path) -> dict[str, str]:
    """读取简单 dotenv 配置；不会执行 .env 中的 shell 代码。"""
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, raw_value = line.partition("=")
        if not separator or not key.strip():
            continue
        key = key.strip()
        raw_value = raw_value.strip()
        try:
            if raw_value.startswith(("'", '"')):
                parts = shlex.split(raw_value, comments=True, posix=True)
                values[key] = parts[0] if parts else ""
            else:
                # dotenv treats an unquoted hash as a comment when it follows whitespace.
                values[key] = raw_value.split(" #", 1)[0].rstrip()
        except ValueError as exc:
            raise StartupError(f".env 第 {line_number} 行格式无效：{exc}") from exc
    return values


def prepare_environment() -> dict[str, str] | None:
    if not ENV_FILE.exists():
        shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
        ENV_FILE.chmod(0o600)
        print(f"已创建本机配置：{ENV_FILE}")
        print("请在 .env 中填写本机 Neo4j 的 NEO4J_PASSWORD，然后重新运行启动命令。")
        return None

    child_env = os.environ.copy()
    for key, value in read_env_file(ENV_FILE).items():
        child_env.setdefault(key, value)

    password = child_env.get("NEO4J_PASSWORD", "").strip()
    if not password or password == "replace-this-with-a-strong-local-password":
        raise StartupError("请在仓库根目录 .env 中填写本机 Neo4j 的 NEO4J_PASSWORD。")

    uri = child_env.get("NEO4J_URI", "").strip() or "bolt://127.0.0.1:7687"
    try:
        parsed_uri = urlsplit(uri)
        uri_port = parsed_uri.port
    except ValueError as exc:
        raise StartupError("NEO4J_URI 格式无效；请使用本机 bolt:// 地址。") from exc
    if (
        parsed_uri.scheme not in {"bolt", "neo4j"}
        or parsed_uri.hostname not in {"127.0.0.1", "localhost", "::1"}
        or uri_port is None
    ):
        raise StartupError(
            "平台启动器连接本机 Neo4j；请将 NEO4J_URI 设置为 bolt://127.0.0.1:端口 "
            "或 bolt://localhost:端口。"
        )
    child_env["NEO4J_URI"] = uri
    child_env["NEO4J_USERNAME"] = child_env.get("NEO4J_USERNAME", "").strip() or "neo4j"
    child_env["NEO4J_DATABASE"] = child_env.get("NEO4J_DATABASE", "").strip() or "neo4j"
    child_env["PYTHONUNBUFFERED"] = "1"
    return child_env


def check_toolchain() -> None:
    if sys.version_info < (3, 11):
        raise StartupError("需要 Python 3.11 或更新版本运行此启动脚本。")

    for tool in ("uv", "node", "npm"):
        if shutil.which(tool) is None:
            raise StartupError(f"找不到 {tool}，请先安装项目要求的本机工具。")

    node = subprocess.run(
        ["node", "--version"], capture_output=True, text=True, check=False
    ).stdout.strip().lstrip("v")
    if not node or node.split(".", 1)[0] != "24":
        raise StartupError(f"需要 Node.js 24；当前版本为 {node or '未知'}。请检查 frontend/.nvmrc。")

    npm = subprocess.run(
        ["npm", "--version"], capture_output=True, text=True, check=False
    ).stdout.strip()
    if not npm or npm.split(".", 1)[0] != "11":
        raise StartupError(f"需要 npm 11；当前版本为 {npm or '未知'}。")


def port_is_in_use(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def check_ports() -> None:
    for port in (8001, 5174):
        if port_is_in_use(port):
            raise StartupError(
                f"端口 {port} 已被占用；请先检查占用进程。启动器不会终止其他程序。"
            )


def install_dependencies() -> None:
    print("正在同步后端依赖……", flush=True)
    subprocess.run(["uv", "sync", "--locked"], cwd=BACKEND_DIR, check=True)

    vite = FRONTEND_DIR / "node_modules" / "vite" / "bin" / "vite.js"
    if not vite.is_file():
        print("正在安装前端依赖……", flush=True)
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=FRONTEND_DIR, check=True)


def initialize_project_data(child_env: dict[str, str]) -> None:
    """Validate and idempotently load the complete checked-in dataset before serving."""
    steps = (
        ("验证语料来源链", "validate_corpus"),
        ("验证正式内容及引用", "validate_content"),
        ("验证三维资产", "verify_asset"),
        ("预检图谱种子", "seed_graph", "--dry-run"),
        ("迁移 Neo4j 数据结构", "migrate"),
        ("导入正式图谱数据", "seed_graph"),
        ("核验图谱完整性", "assert_consistency"),
        ("构建医学知识检索索引", "build_index"),
    )
    for step in steps:
        label, module, *arguments = step
        command = ["uv", "run", "--locked", "python", "-m", f"scripts.{module}", *arguments]
        print(f"启动前正在{label}……", flush=True)
        try:
            subprocess.run(command, cwd=BACKEND_DIR, env=child_env, check=True)
        except subprocess.CalledProcessError as exc:
            raise StartupError(
                f"{label}失败（退出码 {exc.returncode}）。请检查本机 Neo4j 是否运行，"
                "以及仓库根目录 .env 中的 Neo4j 配置。"
            ) from exc


def start_process(
    name: str,
    command: list[str],
    cwd: Path,
    env: dict[str, str],
    log_path: Path,
) -> subprocess.Popen[bytes]:
    print(f"正在启动 {name}……", flush=True)
    with log_path.open("wb") as log_file:
        return subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=(os.name == "posix"),
            creationflags=(
                subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
            ),
        )


def get_json(url: str) -> dict | None:
    try:
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=1) as response:
            payload = json.load(response)
        return payload if isinstance(payload, dict) else None
    except (OSError, urllib.error.URLError, ValueError):
        return None


def api_is_ready() -> bool:
    payload = get_json(f"{API_URL}/api/v1/health")
    if payload is None:
        return False
    data = payload.get("data")
    services = data.get("services") if isinstance(data, dict) else None
    if not isinstance(services, dict):
        return False
    return (
        services.get("content") == "loaded"
        and services.get("graph") == "ok"
        and services.get("retrieval") == "ready"
    )


def http_is_ready(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            return 200 <= response.status < 400
    except (OSError, urllib.error.URLError):
        return False


def wait_for_services(
    processes: list[tuple[str, subprocess.Popen[bytes], Path]],
) -> None:
    by_name = {name: (process, log_path) for name, process, log_path in processes}
    checks = {
        "FastAPI": (API_READY_TIMEOUT, api_is_ready),
        "Vite": (WEB_READY_TIMEOUT, lambda: http_is_ready(f"{WEB_URL}/")),
    }
    deadlines = {name: time.monotonic() + timeout for name, (timeout, _) in checks.items()}
    pending = set(checks)

    while pending:
        for name in tuple(pending):
            process, log_path = by_name[name]
            if process.poll() is not None:
                raise StartupError(
                    f"{name} 在启动完成前退出（退出码 {process.returncode}）；日志：{log_path}"
                )
            if checks[name][1]():
                print(f"{name} 健康检查通过。", flush=True)
                pending.remove(name)
                continue
            if time.monotonic() >= deadlines[name]:
                raise StartupError(f"等待 {name} 就绪超时；日志：{log_path}")
        if pending:
            time.sleep(0.5)


def _signal_process(process: subprocess.Popen[bytes], signum: int) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(process.pid, signum)
        elif signum == signal.SIGINT and hasattr(signal, "CTRL_BREAK_EVENT"):
            process.send_signal(signal.CTRL_BREAK_EVENT)
        elif signum == signal.SIGKILL:
            process.kill()
        else:
            process.terminate()
    except ProcessLookupError:
        pass


def stop_processes(processes: list[tuple[str, subprocess.Popen[bytes], Path]]) -> None:
    running = [(name, process) for name, process, _path in processes if process.poll() is None]
    for _name, process in reversed(running):
        _signal_process(process, signal.SIGINT)

    deadline = time.monotonic() + SHUTDOWN_TIMEOUT
    for name, process in running:
        try:
            process.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            print(f"{name} 未及时退出，正在强制停止。", flush=True)
            _signal_process(process, signal.SIGTERM)
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    _signal_process(process, signal.SIGKILL)
                else:
                    process.kill()
                process.wait()


def print_log_tails(processes: list[tuple[str, subprocess.Popen[bytes], Path]]) -> None:
    for name, _process, log_path in processes:
        if not log_path.exists():
            continue
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        if lines:
            print(f"\n--- {name} 日志末尾 ---", file=sys.stderr)
            print("\n".join(lines[-30:]), file=sys.stderr)


def main() -> int:
    args = parse_args()
    processes: list[tuple[str, subprocess.Popen[bytes], Path]] = []

    def terminate(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, terminate)
    try:
        check_toolchain()
        child_env = prepare_environment()
        if child_env is None:
            return 0
        check_ports()
        install_dependencies()
        initialize_project_data(child_env)
        print("正式资料已完整校验并导入，正在启动平台……", flush=True)

        log_dir = Path(tempfile.mkdtemp(prefix="cardioatlas-platform-"))
        backend_log = log_dir / "backend.log"
        frontend_log = log_dir / "frontend.log"
        print(f"日志目录：{log_dir}", flush=True)

        backend = start_process(
            "FastAPI",
            [
                "uv",
                "run",
                "--locked",
                "python",
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8001",
            ],
            BACKEND_DIR,
            child_env,
            backend_log,
        )
        processes.append(("FastAPI", backend, backend_log))

        frontend_env = child_env.copy()
        for key in tuple(frontend_env):
            if key.endswith(("_API_KEY", "_TOKEN", "_SECRET", "_PASSWORD")):
                frontend_env.pop(key, None)

        frontend = start_process(
            "Vite",
            [
                "node",
                "./node_modules/vite/bin/vite.js",
                "--host",
                "127.0.0.1",
                "--port",
                "5174",
                "--strictPort",
            ],
            FRONTEND_DIR,
            frontend_env,
            frontend_log,
        )
        processes.append(("Vite", frontend, frontend_log))
        wait_for_services(processes)

        print("CardioAtlas 前后端已启动。", flush=True)
        print(f"网页：{WEB_URL}/", flush=True)
        print(f"API 健康检查：{API_URL}/api/v1/health", flush=True)
        print(f"API 文档：{API_URL}/api/v1/openapi.json", flush=True)
        print(f"日志目录：{log_dir}", flush=True)
        print("按 Ctrl+C 同时停止前后端；Neo4j 保持运行。", flush=True)

        open_browser = (
            not args.no_browser
            and child_env.get("CARDIOATLAS_OPEN_BROWSER", "true").lower() == "true"
        )
        if open_browser:
            try:
                webbrowser.open(f"{WEB_URL}/")
            except OSError:
                print("无法自动打开浏览器，请手动访问网页地址。", flush=True)

        while True:
            for name, process, log_path in processes:
                if process.poll() is not None:
                    raise StartupError(
                        f"{name} 进程已退出（退出码 {process.returncode}）；日志：{log_path}"
                    )
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n正在停止前后端……", flush=True)
        return 0
    except (OSError, StartupError, subprocess.CalledProcessError) as exc:
        print(f"启动失败：{exc}", file=sys.stderr, flush=True)
        if processes:
            print_log_tails(processes)
        return 1
    finally:
        if processes:
            stop_processes(processes)


if __name__ == "__main__":
    raise SystemExit(main())
