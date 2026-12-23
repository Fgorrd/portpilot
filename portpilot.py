#!/usr/bin/env python3
"""PortPilot - find which process is using a port and optionally free it.

No third-party dependencies.
"""
from __future__ import annotations

import argparse
import os
import platform
import re
import subprocess
import sys
from dataclasses import dataclass

VERSION = "0.1.0"


@dataclass
class PortEntry:
    proto: str
    local: str
    port: int
    pid: int
    state: str = ""
    process: str = ""


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=False)
    out = p.stdout or b""
    err = p.stderr or b""
    data = out + b"\n" + err
    for enc in ("utf-8", "cp866", "cp1251", "mbcs", "latin-1"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


def _is_windows() -> bool:
    return os.name == "nt"


def parse_port(value: str) -> int:
    value = value.strip()
    if not value.isdigit():
        raise ValueError("Порт должен быть числом")
    port = int(value)
    if not (1 <= port <= 65535):
        raise ValueError("Порт должен быть в диапазоне 1-65535")
    return port


def get_process_name_windows(pid: int) -> str:
    if pid <= 0:
        return ""
    out = _run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"])
    for line in out.splitlines():
        line = line.strip()
        if not line or line.lower().startswith("info:"):
            continue
        # "name.exe","1234",...
        m = re.match(r'^"([^"]+)","(\d+)"', line)
        if m and int(m.group(2)) == pid:
            return m.group(1)
    return ""


def list_ports_windows(listen_only: bool = True) -> list[PortEntry]:
    out = _run(["netstat", "-ano", "-p", "tcp"])
    entries: list[PortEntry] = []
    seen = set()
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("TCP"):
            continue
        parts = line.split()
        # TCP 0.0.0.0:3000 0.0.0.0:0 LISTENING 1234
        if len(parts) < 5:
            continue
        proto, local, _remote, state, pid_s = parts[:5]
        if listen_only and state.upper() != "LISTENING":
            continue
        try:
            pid = int(pid_s)
        except ValueError:
            continue
        # extract port (IPv4/IPv6)
        if ":" not in local:
            continue
        port_s = local.rsplit(":", 1)[-1]
        if not port_s.isdigit():
            continue
        port = int(port_s)
        key = (proto.upper(), local.lower(), port, pid, state.upper())
        if key in seen:
            continue
        seen.add(key)
        entries.append(PortEntry(proto=proto.upper(), local=local, port=port, pid=pid, state=state.upper(), process=get_process_name_windows(pid)))
    entries.sort(key=lambda e: (e.port, e.pid))
    return entries


def find_by_port_windows(port: int) -> list[PortEntry]:
    return [e for e in list_ports_windows(listen_only=False) if e.port == port]


def _parse_lsof(output: str) -> list[PortEntry]:
    entries = []
    seen = set()
    for line in output.splitlines()[1:]:  # skip header
        parts = line.split()
        if len(parts) < 9:
            continue
        cmd = parts[0]
        pid_s = parts[1]
        # NAME is usually last
        name = parts[-2] if "(LISTEN)" in parts[-1] else parts[-1]
        state = "LISTEN" if "(LISTEN)" in line else ""
        try:
            pid = int(pid_s)
        except ValueError:
            continue
        m = re.search(r":(\d+)(?:\s|$|\()", name)
        if not m:
            # try last token
            m = re.search(r":(\d+)", line)
        if not m:
            continue
        port = int(m.group(1))
        key = ("TCP", name, port, pid, state)
        if key in seen:
            continue
        seen.add(key)
        entries.append(PortEntry(proto="TCP", local=name, port=port, pid=pid, state=state, process=cmd))
    entries.sort(key=lambda e: (e.port, e.pid))
    return entries


def list_ports_unix(listen_only: bool = True) -> list[PortEntry]:
    # Try lsof first
    cmd = ["lsof", "-nP", "-iTCP"]
    if listen_only:
        cmd.append("-sTCP:LISTEN")
    out = _run(cmd)
    if "COMMAND" in out:
        entries = _parse_lsof(out)
        if listen_only:
            entries = [e for e in entries if e.state == "LISTEN" or True]
        return entries

    # Fallback: ss
    out = _run(["ss", "-ltnp"] if listen_only else ["ss", "-tnp"])
    entries = []
    seen = set()
    for line in out.splitlines():
        if not line.upper().startswith("LISTEN") and listen_only:
            # ss -ltnp prints LISTEN lines
            pass
        if "LISTEN" not in line.upper() and listen_only:
            continue
        # ... LISTEN 0 4096 0.0.0.0:3000 0.0.0.0:* users:(("node",pid=123,fd=23))
        mport = re.search(r"\s(\S+):(\d+)\s", line)
        mpid = re.search(r'pid=(\d+)', line)
        mname = re.search(r'"([^"]+)"', line)
        if not mport or not mpid:
            continue
        local = mport.group(1) + ":" + mport.group(2)
        port = int(mport.group(2))
        pid = int(mpid.group(1))
        name = mname.group(1) if mname else ""
        key = ("TCP", local, port, pid, "LISTEN")
        if key in seen:
            continue
        seen.add(key)
        entries.append(PortEntry(proto="TCP", local=local, port=port, pid=pid, state="LISTEN", process=name))
    entries.sort(key=lambda e: (e.port, e.pid))
    return entries


def find_by_port_unix(port: int) -> list[PortEntry]:
    # try lsof for specific port
    out = _run(["lsof", "-nP", f"-iTCP:{port}"])
    if "COMMAND" in out:
        entries = [e for e in _parse_lsof(out) if e.port == port]
        if entries:
            return entries
    # fallback ss
    entries = list_ports_unix(listen_only=False)
    return [e for e in entries if e.port == port]


def list_ports(listen_only: bool = True) -> list[PortEntry]:
    return list_ports_windows(listen_only) if _is_windows() else list_ports_unix(listen_only)


def find_by_port(port: int) -> list[PortEntry]:
    entries = find_by_port_windows(port) if _is_windows() else find_by_port_unix(port)
    # prefer LISTENING entries first
    entries.sort(key=lambda e: (0 if "LISTEN" in e.state else 1, e.pid))
    return entries


def kill_pid(pid: int, force: bool = True) -> tuple[bool, str]:
    if pid <= 0:
        return False, "Некорректный PID"
    try:
        if _is_windows():
            cmd = ["taskkill", "/PID", str(pid)]
            if force:
                cmd.append("/F")
            p = subprocess.run(cmd, capture_output=True, text=False)
            out = (p.stdout or b"") + (p.stderr or b"")
            msg = out.decode("cp866", errors="replace").strip() or out.decode("utf-8", errors="replace").strip()
            return p.returncode == 0, msg or ("OK" if p.returncode == 0 else "Ошибка")
        else:
            # try graceful first? user asked explicit kill; use SIGTERM then SIGKILL if force
            os.kill(pid, 15)
            return True, "Отправлен SIGTERM"
    except ProcessLookupError:
        return False, "Процесс уже не найден"
    except PermissionError:
        return False, "Нет прав для завершения процесса (попробуйте от администратора / sudo)"
    except Exception as e:
        return False, str(e)


def print_entries(entries: list[PortEntry], title: str = "Результат"):
    print()
    print(f"  {title}")
    print("  " + "-" * 78)
    if not entries:
        print("  Ничего не найдено.")
        return
    print(f"  {'PORT':<8} {'STATE':<12} {'PID':<8} {'PROCESS':<20} LOCAL")
    print("  " + "-" * 78)
    for e in entries:
        proc = (e.process or "?")[:20]
        local = e.local[:28]
        state = (e.state or "-")[:12]
        print(f"  {e.port:<8} {state:<12} {e.pid:<8} {proc:<20} {local}")
    print()

def menu():
    while True:
        print()
        print("  PortPilot — кто занял порт?")
        print("  ===========================")
        print()
        print("  [1] Показать занятые порты (LISTEN)")
        print("  [2] Найти процесс по порту")
        print("  [3] Освободить порт (завершить процесс)")
        print("  [0] Выход")
        print()
        choice = input("  Выбор: ").strip()

        if choice == "0":
            print("  Пока!")
            return

        if choice == "1":
            try:
                entries = list_ports(listen_only=True)
            except Exception as e:
                print(f"  Ошибка: {e}")
                continue
            print_entries(entries[:60], "Занятые порты (LISTEN)")
            input("  Enter — назад в меню...")
            continue

        if choice in {"2", "3"}:
            raw = input("  Введите порт (например 3000): ").strip()
            try:
                port = parse_port(raw)
            except Exception as e:
                print(f"  Ошибка: {e}")
                continue
            try:
                entries = find_by_port(port)
            except Exception as e:
                print(f"  Ошибка при поиске: {e}")
                continue

            print_entries(entries, f"Порт {port}")
            if not entries:
                input("  Enter — назад в меню...")
                continue

            if choice == "2":
                input("  Enter — назад в меню...")
                continue

            # choice 3: kill
            # prefer LISTEN process(es)
            targets = [e for e in entries if "LISTEN" in e.state.upper()] or entries
            # unique PIDs
            pids = []
            for e in targets:
                if e.pid not in pids:
                    pids.append(e.pid)

            print("  Будет предложено завершить процесс(ы):")
            for e in targets:
                if e.pid in pids:
                    print(f"   - PID {e.pid} ({e.process or '?'})")
            # de-duplicate print
            print()
            confirm = input("  Подтвердить завершение? (y/N): ").strip().lower()
            if confirm not in {"y", "yes", "д", "да"}:
                print("  Отменено.")
                continue

            ok_any = False
            for pid in pids:
                ok, msg = kill_pid(pid, force=True)
                status = "OK" if ok else "ОШИБКА"
                print(f"  [{status}] PID {pid}: {msg}")
                ok_any = ok_any or ok
            if ok_any:
                print("  Готово. Проверьте порт ещё раз при необходимости.")
            input("  Enter — назад в меню...")
            continue

        print("  Неизвестный пункт меню.")


def parse_args():
    p = argparse.ArgumentParser(prog="portpilot", description="Узнать, кто занял порт, и при необходимости завершить процесс.")
    p.add_argument("port", nargs="?", help="Порт для проверки (например 3000)")
    p.add_argument("--port", dest="port_opt", type=int, help="Порт для проверки")
    p.add_argument("--list", action="store_true", help="Показать занятые LISTEN-порты")
    p.add_argument("--kill", action="store_true", help="Завершить процесс(ы), занявшие порт (с подтверждением)")
    p.add_argument("--force", action="store_true", help="Не спрашивать подтверждение при --kill (осторожно)")
    p.add_argument("--menu", action="store_true", help="Открыть интерактивное меню")
    p.add_argument("--version", action="version", version=f"portpilot {VERSION}")
    return p.parse_args()


def main():
    args = parse_args()
    port_val = args.port_opt
    if args.port and args.port.isdigit():
        port_val = int(args.port)
    elif args.port and port_val is None:
        # maybe user passed non-digit
        try:
            port_val = parse_port(args.port)
        except Exception:
            print(f"Ошибка: некорректный порт: {args.port}", file=sys.stderr)
            sys.exit(2)

    if args.menu or (not args.list and port_val is None):
        menu()
        return

    if args.list:
        entries = list_ports(listen_only=True)
        print_entries(entries[:100], "Занятые порты (LISTEN)")
        if port_val is None:
            return

    if port_val is None:
        print("Укажите порт или используйте --list / --menu", file=sys.stderr)
        sys.exit(2)

    entries = find_by_port(port_val)
    print_entries(entries, f"Порт {port_val}")
    if not entries:
        return

    if args.kill:
        targets = [e for e in entries if "LISTEN" in e.state.upper()] or entries
        pids = []
        for e in targets:
            if e.pid not in pids:
                pids.append(e.pid)
        if not args.force:
            print("  Процессы для завершения:")
            for pid in pids:
                names = [e.process for e in targets if e.pid == pid and e.process]
                name = names[0] if names else "?"
                print(f"   - PID {pid} ({name})")
            confirm = input("  Подтвердить завершение? (y/N): ").strip().lower()
            if confirm not in {"y", "yes", "д", "да"}:
                print("  Отменено.")
                return
        for pid in pids:
            ok, msg = kill_pid(pid, force=True)
            status = "OK" if ok else "ОШИБКА"
            print(f"  [{status}] PID {pid}: {msg}")


if __name__ == "__main__":
    main()
