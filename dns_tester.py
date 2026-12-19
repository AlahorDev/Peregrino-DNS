#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Peregrino DNS v2.0 - testador e trocador de DNS para Windows.

A parte de rede e Windows fica neste arquivo (Python).
A tela fica em ui/index.html e roda com pywebview (motor do Edge, ja vem no Windows 11).
Na primeira vez o programa instala o pywebview sozinho.
"""

import csv
import ctypes
import io
import json
import os
import random
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

VERSION = "v2.0"



IS_WINDOWS = os.name == "nt"
CUSTOM_FILE = os.path.join(os.path.expanduser("~"), "dns_tester_personalizados.json")

# Nome, DNS primario, DNS secundario
# IPv6 dos principais (usado quando "Usar IPv6" esta marcado)
IPV6 = {
    "Google": ("2001:4860:4860::8888", "2001:4860:4860::8844"),
    "Cloudflare": ("2606:4700:4700::1111", "2606:4700:4700::1001"),
    "Cloudflare (bloqueia malware)": ("2606:4700:4700::1112", "2606:4700:4700::1002"),
    "Cloudflare (familia)": ("2606:4700:4700::1113", "2606:4700:4700::1003"),
    "Quad9": ("2620:fe::fe", "2620:fe::9"),
    "OpenDNS": ("2620:119:35::35", "2620:119:53::53"),
    "AdGuard (bloqueia anuncios)": ("2a10:50c0::ad1:ff", "2a10:50c0::ad2:ff"),
    "AdGuard (familia)": ("2a10:50c0::bad1:ff", "2a10:50c0::bad2:ff"),
}
ALL_ADAPTERS = "Todas as placas de rede"

DEFAULT_SERVERS = [
    ("Google", "8.8.8.8", "8.8.4.4"),
    ("Cloudflare", "1.1.1.1", "1.0.0.1"),
    ("Cloudflare (bloqueia malware)", "1.1.1.2", "1.0.0.2"),
    ("Cloudflare (familia)", "1.1.1.3", "1.0.0.3"),
    ("Quad9", "9.9.9.9", "149.112.112.112"),
    ("OpenDNS", "208.67.222.222", "208.67.220.220"),
    ("OpenDNS FamilyShield", "208.67.222.123", "208.67.220.123"),
    ("AdGuard (bloqueia anuncios)", "94.140.14.14", "94.140.15.15"),
    ("AdGuard (familia)", "94.140.14.15", "94.140.15.16"),
    ("CleanBrowsing (seguranca)", "185.228.168.9", "185.228.169.9"),
    ("Comodo Secure", "8.26.56.26", "8.20.247.20"),
    ("Level3", "4.2.2.1", "4.2.2.2"),
    ("Yandex", "77.88.8.8", "77.88.8.1"),
    ("Control D", "76.76.2.0", "76.76.10.0"),
]

TEST_DOMAINS = ["google.com", "youtube.com", "facebook.com", "wikipedia.org",
                "amazon.com", "microsoft.com", "netflix.com", "whatsapp.com"]
ROUNDS = 3        # quantas vezes consulta cada dominio
TIMEOUT = 2.0     # segundos ate considerar falha


# --------------------------------------------------------------------------- #
#  Consulta DNS "na mao" (sem bibliotecas)
# --------------------------------------------------------------------------- #
def build_query(domain):
    tid = random.randint(0, 0xFFFF)
    header = struct.pack(">HHHHHH", tid, 0x0100, 1, 0, 0, 0)   # recursao desejada
    qname = b"".join(bytes([len(p)]) + p.encode("ascii") for p in domain.split(".")) + b"\x00"
    question = qname + struct.pack(">HH", 1, 1)                 # tipo A, classe IN
    return tid, header + question


def dns_query_ms(server, domain, timeout=TIMEOUT):
    """Retorna o tempo de resposta em ms, ou None se falhar."""
    tid, packet = build_query(domain)
    fam = socket.AF_INET6 if ":" in server else socket.AF_INET
    with socket.socket(fam, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        start = time.perf_counter()
        try:
            s.sendto(packet, (server, 53))
            while True:
                data, _ = s.recvfrom(1024)
                if len(data) >= 12 and struct.unpack(">H", data[:2])[0] == tid:
                    break
        except (socket.timeout, OSError):
            return None
        elapsed = (time.perf_counter() - start) * 1000
    rcode = data[3] & 0x0F
    if rcode not in (0, 3):       # 0 = OK, 3 = dominio inexistente (ainda e resposta valida)
        return None
    return elapsed


def test_server(ip):
    """Testa um servidor e retorna (media_ms, melhor_ms, falhas, total)."""
    times, fails, total = [], 0, 0
    for _ in range(ROUNDS):
        for d in TEST_DOMAINS:
            total += 1
            t = dns_query_ms(ip, d)
            if t is None:
                fails += 1
            else:
                times.append(t)
    if not times:
        return None, None, fails, total
    return sum(times) / len(times), min(times), fails, total


def valid_ip(ip):
    for fam in (socket.AF_INET, socket.AF_INET6):
        try:
            socket.inet_pton(fam, ip)
            return True
        except OSError:
            pass
    return False


# --------------------------------------------------------------------------- #
#  Funcoes do Windows (PowerShell)
# --------------------------------------------------------------------------- #
def powershell(script):
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
           "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script]
    flags = 0x08000000 if IS_WINDOWS else 0   # CREATE_NO_WINDOW
    r = subprocess.run(cmd, capture_output=True, creationflags=flags)
    out = r.stdout.decode("utf-8", errors="replace").strip()
    err = r.stderr.decode("utf-8", errors="replace").strip()
    return r.returncode, out, err


def ps_quote(text):
    return "'" + text.replace("'", "''") + "'"


def list_adapters():
    code, out, _ = powershell(
        "Get-NetAdapter | Where-Object {$_.Status -eq 'Up'} | ForEach-Object {$_.Name}")
    return [l.strip() for l in out.splitlines() if l.strip()] if code == 0 else []


def current_dns(adapter):
    if adapter == ALL_ADAPTERS:
        adapters = list_adapters()
        if not adapters:
            return []
        adapter = adapters[0]
    code, out, _ = powershell(
        f"(Get-DnsClientServerAddress -InterfaceAlias {ps_quote(adapter)}).ServerAddresses")
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    return lines if code == 0 else []


def _targets(adapter):
    return list_adapters() if adapter == ALL_ADAPTERS else [adapter]


def set_dns(adapter, addresses):
    addrs = ",".join(ps_quote(a) for a in addresses if a)
    names = ",".join(ps_quote(a) for a in _targets(adapter))
    return powershell(
        f"foreach($n in @({names})){{Set-DnsClientServerAddress -InterfaceAlias $n "
        f"-ServerAddresses ({addrs}) -ErrorAction Stop}}; Clear-DnsClientCache")


def reset_dns(adapter):
    names = ",".join(ps_quote(a) for a in _targets(adapter))
    return powershell(
        f"foreach($n in @({names})){{Set-DnsClientServerAddress -InterfaceAlias $n "
        f"-ResetServerAddresses -ErrorAction Stop}}; Clear-DnsClientCache")


def flush_dns():
    return powershell("Clear-DnsClientCache")


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    if getattr(sys, "frozen", False):          # rodando como .exe
        args = sys.argv[1:]
    else:
        args = [os.path.abspath(sys.argv[0])] + sys.argv[1:]
    params = " ".join(f'"{a}"' for a in args)
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)



# --------------------------------------------------------------------------- #
#  Busca de DNS novos na internet
# --------------------------------------------------------------------------- #

DNS_LIST_URL = "https://public-dns.info/nameservers.csv"

# usado se a busca na internet falhar
EXTRA_SERVERS = [
    ("Quad9 (sem filtro)", "9.9.9.10", "149.112.112.10"),
    ("DNS.WATCH", "84.200.69.80", "84.200.70.40"),
    ("UltraDNS", "64.6.64.6", "64.6.65.6"),
    ("Alternate DNS", "76.76.19.19", "76.223.122.150"),
    ("Quad101", "101.101.101.101", "101.102.103.104"),
    ("CIRA Shield", "149.112.121.10", "149.112.122.10"),
    ("Gcore", "95.85.95.85", "2.56.220.2"),
    ("Hurricane Electric", "74.82.42.42", ""),
    ("OpenDNS Sandbox", "208.67.222.2", "208.67.220.2"),
]


def quick_ping(ip):
    return dns_query_ms(ip, "google.com", timeout=1.2)


def search_new_dns(known_ips, limit=10):
    """Busca DNS publicos na internet, testa e devolve os mais rapidos que ainda nao estao na lista."""
    found = []
    try:
        req = urllib.request.Request(DNS_LIST_URL, headers={"User-Agent": "Peregrino-DNS"})
        raw = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
        cands = []
        for r in csv.DictReader(io.StringIO(raw)):
            ip = (r.get("ip_address") or "").strip()
            if not ip or ":" in ip or ip in known_ips or not valid_ip(ip):
                continue
            try:
                rel = float(r.get("reliability") or 0)
            except ValueError:
                continue
            if rel < 0.99:
                continue
            org = (r.get("as_org") or r.get("name") or ip).strip().title()[:32]
            city = (r.get("city") or "").strip()
            cc = (r.get("country_code") or "").strip().upper()
            label = f"{org} ({city or cc})" if (city or cc) else org
            cands.append((cc != "BR", random.random(), label, ip))
        cands.sort()
        found = [(label, ip, "") for _, _, label, ip in cands[:80]]
    except Exception:
        found = []
    if not found:
        found = [(n, p, s) for n, p, s in EXTRA_SERVERS if p not in known_ips]

    results = []
    with ThreadPoolExecutor(max_workers=16) as ex:
        for (name, p, s), ms in zip(found, ex.map(lambda x: quick_ping(x[1]), found)):
            if ms is not None:
                results.append((ms, name, p, s))
    results.sort()
    seen, out = set(), []
    for ms, name, p, s in results:
        if name in seen:
            name = f"{name} {p}"
        seen.add(name)
        out.append((name, p, s))
        if len(out) >= limit:
            break
    return out




# --------------------------------------------------------------------------- #
#  Teste de velocidade da internet (servidores da Cloudflare)
# --------------------------------------------------------------------------- #
import http.client
import ssl
import statistics

SPEED_HOST = "speed.cloudflare.com"
SPEED_PORT = 443
SPEED_TLS = True


def _conn(timeout=10):
    if SPEED_TLS:
        return http.client.HTTPSConnection(SPEED_HOST, SPEED_PORT, timeout=timeout,
                                           context=ssl.create_default_context())
    return http.client.HTTPConnection(SPEED_HOST, SPEED_PORT, timeout=timeout)


HDRS = {"User-Agent": "Peregrino-DNS", "Accept-Encoding": "identity"}


def measure_ping(n=10):
    c = _conn()
    times = []
    try:
        c.request("GET", "/__down?bytes=0", headers=HDRS); c.getresponse().read()   # abre a conexão
        for _ in range(n):
            t = time.perf_counter()
            c.request("GET", "/__down?bytes=0", headers=HDRS); c.getresponse().read()
            times.append((time.perf_counter() - t) * 1000)
    finally:
        c.close()
    jitter = statistics.mean(abs(a - b) for a, b in zip(times, times[1:])) if len(times) > 1 else 0
    return min(times), jitter


def _run_transfer(kind, seconds, workers, report):
    """Baixa ou envia dados por alguns segundos e informa a velocidade (Mbps) a cada 0,25 s."""
    total = [0]
    lock = threading.Lock()
    stop = time.perf_counter() + seconds
    chunk = b"0" * 65536

    def worker():
        while time.perf_counter() < stop:
            c = _conn(timeout=15)
            try:
                if kind == "down":
                    c.request("GET", "/__down?bytes=50000000", headers=HDRS)
                    r = c.getresponse()
                    while time.perf_counter() < stop:
                        b = r.read(65536)
                        if not b:
                            break
                        with lock:
                            total[0] += len(b)
                else:
                    size = 20_000_000
                    c.putrequest("POST", "/__up")
                    for k, v in HDRS.items():
                        c.putheader(k, v)
                    c.putheader("Content-Type", "application/octet-stream")
                    c.putheader("Content-Length", str(size))
                    c.endheaders()
                    sent = 0
                    while sent < size and time.perf_counter() < stop:
                        c.send(chunk)
                        sent += len(chunk)
                        with lock:
                            total[0] += len(chunk)
                    if sent >= size:
                        c.getresponse().read()
            except Exception:
                time.sleep(.2)
            finally:
                c.close()

    ths = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
    t0 = time.perf_counter()
    for t in ths:
        t.start()
    samples, last_b, last_t = [], 0, t0
    while time.perf_counter() < stop:
        time.sleep(.25)
        now = time.perf_counter()
        with lock:
            b = total[0]
        mbps = (b - last_b) * 8 / (now - last_t) / 1e6
        last_b, last_t = b, now
        if now - t0 > 1.5:                  # ignora o começo (conexões abrindo)
            samples.append(mbps)
        report(mbps, min(1.0, (now - t0) / seconds))
    for t in ths:
        t.join(timeout=2)
    if not samples:
        return 0.0
    samples.sort()
    top = samples[len(samples) // 4:]       # descarta os 25% mais baixos
    return sum(top) / len(top)


# --------------------------------------------------------------------------- #
#  Ponte entre a tela (JavaScript) e o Python
# --------------------------------------------------------------------------- #
def base_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def load_servers():
    servers = [dict(name=n, primary=p, secondary=s, custom=False) for n, p, s in DEFAULT_SERVERS]
    try:
        with open(CUSTOM_FILE, encoding="utf-8") as f:
            for s in json.load(f):
                if s.get("primary") and all(x["primary"] != s["primary"] for x in servers):
                    servers.append(dict(name=s["name"], primary=s["primary"],
                                        secondary=s.get("secondary", ""), custom=True))
    except (OSError, ValueError, KeyError):
        pass
    return servers


class Api:
    def __init__(self):
        self._window = None
        self._servers = load_servers()
        self._lock = threading.Lock()
        self._testing = False

    # ---------- auxiliares ----------
    def _push(self, fn, data):
        if self._window:
            try:
                self._window.evaluate_js(f"window.app && app.{fn}({json.dumps(data)})")
            except Exception:
                pass

    def _save(self):
        data = [dict(name=s["name"], primary=s["primary"], secondary=s["secondary"])
                for s in self._servers if s["custom"]]
        try:
            with open(CUSTOM_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    # ---------- chamadas da tela ----------
    def init(self):
        return dict(servers=self._servers, admin=bool(IS_WINDOWS and is_admin()),
                    windows=IS_WINDOWS, version=VERSION, all_adapters=ALL_ADAPTERS,
                    ipv6=list(IPV6.keys()))

    def adapters(self):
        if not IS_WINDOWS:
            return []
        return list_adapters()

    def current(self, adapter):
        if not IS_WINDOWS or not adapter:
            return []
        return current_dns(adapter)

    def start_test(self, ips):
        if self._testing:
            return False
        self._testing = True

        def run():
            def job(ip):
                avg, best, fails, total = test_server(ip)
                self._push("onResult", dict(ip=ip, avg=avg, best=best, fails=fails, total=total))
            try:
                with ThreadPoolExecutor(max_workers=6) as ex:
                    list(ex.map(job, ips))
            finally:
                self._testing = False
                self._push("onTestDone", {})
        threading.Thread(target=run, daemon=True).start()
        return True

    def test_ip(self, ip):
        ip = (ip or "").strip()
        if not valid_ip(ip):
            return dict(ok=False, error="inválido")
        avg = test_server(ip)[0]
        return dict(ok=avg is not None, avg=avg)

    def search(self):
        known = {s["primary"] for s in self._servers}
        try:
            found = search_new_dns(known)
        except Exception:
            found = []
        added = []
        with self._lock:
            for name, p, s in found:
                srv = dict(name=name, primary=p, secondary=s, custom=True)
                self._servers.append(srv)
                added.append(srv)
            self._save()
        return added

    def add(self, name, primary, secondary):
        name, primary, secondary = (name or "").strip(), (primary or "").strip(), \
            (secondary or "").strip()
        if not name:
            return dict(ok=False, error="Digite um nome.")
        if not valid_ip(primary):
            return dict(ok=False, error="DNS primário inválido.")
        if secondary and not valid_ip(secondary):
            return dict(ok=False, error="DNS secundário inválido.")
        if any(s["primary"] == primary for s in self._servers):
            return dict(ok=False, error="Esse DNS já está na lista.")
        srv = dict(name=name, primary=primary, secondary=secondary, custom=True)
        with self._lock:
            self._servers.append(srv)
            self._save()
        return dict(ok=True, server=srv)

    def remove(self, primary):
        with self._lock:
            self._servers = [s for s in self._servers if s["primary"] != primary]
            self._save()
        return True

    def apply(self, adapter, name, primary, secondary, use_v6):
        if not IS_WINDOWS:
            return dict(ok=False, error="A troca de DNS só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        addrs = [primary, secondary]
        if use_v6 and name in IPV6:
            addrs += list(IPV6[name])
        code, _, err = set_dns(adapter, addrs)
        return dict(ok=code == 0, error=err, addrs=[a for a in addrs if a])

    def reset(self, adapter):
        if not IS_WINDOWS:
            return dict(ok=False, error="Só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        code, _, err = reset_dns(adapter)
        return dict(ok=code == 0, error=err)

    def flush(self):
        if not IS_WINDOWS:
            return dict(ok=False, error="Só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        code, _, err = flush_dns()
        return dict(ok=code == 0, error=err)

    def speedtest(self):
        if getattr(self, "_speed_running", False):
            return False
        self._speed_running = True

        def run():
            res = {}
            try:
                self._push("onSpeed", dict(phase="ping"))
                ping, jitter = measure_ping()
                res.update(ping=ping, jitter=jitter)
                self._push("onSpeed", dict(phase="ping", done=True, ping=ping, jitter=jitter))
                for kind, key, workers in (("down", "download", 4), ("up", "upload", 3)):
                    rep = lambda m, p, k=key: self._push("onSpeed", dict(phase=k, mbps=m, progress=p))
                    val = _run_transfer(kind, 8 if kind == "down" else 7, workers, rep)
                    res[key] = val
                    self._push("onSpeed", dict(phase=key, done=True, mbps=val))
                self._push("onSpeed", dict(phase="end", **res))
            except Exception as e:
                self._push("onSpeed", dict(phase="error", error=str(e)))
            finally:
                self._speed_running = False
        threading.Thread(target=run, daemon=True).start()
        return True

    def relaunch_admin(self):
        if IS_WINDOWS:
            relaunch_as_admin()
            if self._window:
                self._window.destroy()


# --------------------------------------------------------------------------- #
def ensure_webview():
    try:
        import webview  # noqa: F401
    except ImportError:
        flags = 0x08000000 if IS_WINDOWS else 0
        subprocess.run([sys.executable, "-m", "pip", "install", "pywebview"], creationflags=flags)
    import webview
    return webview


def main():
    webview = ensure_webview()
    api = Api()
    title = "Peregrino DNS" + ("  (Administrador)" if IS_WINDOWS and is_admin() else "")
    window = webview.create_window(
        title, os.path.join(base_dir(), "ui", "index.html"), js_api=api,
        width=1360, height=820, min_size=(1100, 700), background_color="#0a0e15")
    api._window = window
    icon = os.path.join(base_dir(), "icone.ico")
    try:
        webview.start(icon=icon if os.path.exists(icon) else None)
    except TypeError:
        webview.start()


if __name__ == "__main__":
    main()
