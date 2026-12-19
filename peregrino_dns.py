#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Peregrino DNS v2.1 - testador e trocador de DNS para Windows.

Autor: Alahor Lab — https://youtube.com/@AlahorLab
Copyright (c) 2026 Alahor Lab — Licença MIT

A parte de rede e Windows fica neste arquivo (Python).
A tela fica em ui/index.html e roda com pywebview (motor do Edge, ja vem no Windows 11).
Na primeira vez o programa instala o pywebview sozinho.
"""

import ctypes
import json
import os
import random
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import hashlib
import re
import urllib.error
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor

VERSION = "v2.1"
GITHUB_REPO = "edmilson2016/Peregrino-DNS"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"


def _ver_tuple(text):
    parts = []
    for chunk in str(text or "").strip().lstrip("vV").split("."):
        num = ""
        for ch in chunk:
            if ch.isdigit():
                num += ch
            else:
                break
        if num:
            parts.append(int(num))
    return tuple(parts) or (0,)


def _is_newer_version(latest, current=VERSION):
    a, b = _ver_tuple(latest), _ver_tuple(current)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def check_github_update():
    """Consulta a última Release no GitHub sem travar o programa (sem limite de API)."""
    try:
        req = urllib.request.Request(
            RELEASES_URL,
            method="HEAD",
            headers={"User-Agent": "Peregrino-DNS"},
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            final_url = (resp.geturl() or RELEASES_URL).strip()
        if "/releases/tag/" in final_url:
            tag = final_url.split("/releases/tag/", 1)[1].split("?", 1)[0].split("#", 1)[0].strip("/")
            if tag and _is_newer_version(tag, VERSION):
                return dict(ok=True, available=True, version=tag, url=final_url)
            return dict(ok=True, available=False, version=tag or VERSION, url=final_url)
        return dict(ok=True, available=False, version=VERSION, url=RELEASES_URL)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return dict(ok=True, available=False, version=VERSION, url=RELEASES_URL)
        return dict(ok=False, available=False, error=f"HTTP {e.code}")
    except Exception:
        return dict(ok=False, available=False, error="sem conexão")



IS_WINDOWS = os.name == "nt"
CUSTOM_FILE = os.path.join(os.path.expanduser("~"), "peregrino_dns_servidores.json")
_OLD_FILE = os.path.join(os.path.expanduser("~"), "dns_tester_personalizados.json")
if not os.path.exists(CUSTOM_FILE) and os.path.exists(_OLD_FILE):   # traz a lista da versão antiga
    try:
        import shutil
        shutil.copyfile(_OLD_FILE, CUSTOM_FILE)
    except OSError:
        pass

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


def dns_query_full(server, domain, timeout=TIMEOUT):
    """Retorna (rcode, quantidade_de_respostas) ou None se não respondeu."""
    tid, packet = build_query(domain)
    fam = socket.AF_INET6 if ":" in server else socket.AF_INET
    with socket.socket(fam, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        try:
            s.sendto(packet, (server, 53))
            while True:
                data, _ = s.recvfrom(2048)
                if len(data) >= 12 and struct.unpack(">H", data[:2])[0] == tid:
                    break
        except (socket.timeout, OSError):
            return None
    return data[3] & 0x0F, struct.unpack(">H", data[6:8])[0]


def is_honest(ip):
    """Confere se o servidor não mente:
    - um site que existe (google.com) tem que voltar com endereço;
    - um endereço que não existe tem que voltar como "não existe".
      DNS que inventa resposta aí costuma redirecionar para propaganda ou site falso."""
    ok = dns_query_full(ip, "google.com", timeout=1.5)
    if not ok or ok[0] != 0 or ok[1] == 0:
        return False
    fake = "peregrino-%08x.invalid-check-%d.com" % (random.getrandbits(32), random.randint(100, 999))
    r = dns_query_full(ip, fake, timeout=1.5)
    return bool(r) and r[0] == 3 and r[1] == 0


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

# Catálogo de DNS públicos de empresas e entidades conhecidas.
# O "Buscar novos DNS" só usa esta lista: nada de servidor aleatório da internet.
SAFE_CATALOG = [
    ("Quad9 (sem filtro)", "9.9.9.10", "149.112.112.10"),
    ("Quad9 (com ECS)", "9.9.9.11", "149.112.112.11"),
    ("AdGuard (sem filtro)", "94.140.14.140", "94.140.14.141"),
    ("OpenDNS (sem filtro)", "208.67.222.2", "208.67.220.2"),
    ("CleanBrowsing (familia)", "185.228.168.168", "185.228.169.168"),
    ("CleanBrowsing (adulto)", "185.228.168.10", "185.228.169.11"),
    ("Control D (bloqueia malware)", "76.76.2.1", "76.76.10.1"),
    ("UltraDNS", "64.6.64.6", "64.6.65.6"),
    ("DNS.WATCH", "84.200.69.80", "84.200.70.40"),
    ("Alternate DNS", "76.76.19.19", "76.223.122.150"),
    ("CIRA Canadian Shield", "149.112.121.10", "149.112.122.10"),
    ("Quad101 (TWNIC)", "101.101.101.101", "101.102.103.104"),
    ("Gcore", "95.85.95.85", "2.56.220.2"),
    ("Hurricane Electric", "74.82.42.42", ""),
    ("SafeDNS", "195.46.39.39", "195.46.39.40"),
]


def quick_ping(ip):
    return dns_query_ms(ip, "google.com", timeout=1.2)


def search_new_dns(known_ips):
    """Testa o catálogo seguro e devolve, do mais rápido para o mais lento,
    os servidores que respondem certo e ainda não estão na lista."""
    cands = [c for c in SAFE_CATALOG if c[1] not in known_ips]
    with ThreadPoolExecutor(max_workers=8) as ex:
        honest = list(ex.map(lambda c: is_honest(c[1]), cands))
    cands = [c for c, h in zip(cands, honest) if h]
    with ThreadPoolExecutor(max_workers=8) as ex:
        ms = list(ex.map(lambda c: quick_ping(c[1]), cands))
    ok = sorted([(m, c) for m, c in zip(ms, cands) if m is not None], key=lambda x: x[0])
    return [c for _, c in ok]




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
    servers = [dict(name=n, primary=p, secondary=s, custom=False, trusted=True) for n, p, s in DEFAULT_SERVERS]
    try:
        with open(CUSTOM_FILE, encoding="utf-8") as f:
            for s in json.load(f):
                if s.get("primary") and all(x["primary"] != s["primary"] for x in servers):
                    # só mantém os seguros: os da busca antiga (servidores aleatórios) saem da lista
                    if not s.get("trusted", False):
                        continue
                    servers.append(dict(name=s["name"], primary=s["primary"],
                                        secondary=s.get("secondary", ""), custom=True, trusted=True))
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
        data = [dict(name=s["name"], primary=s["primary"], secondary=s["secondary"],
                     trusted=bool(s.get("trusted")))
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
                srv = dict(name=name, primary=p, secondary=s, custom=True, trusted=True)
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
        srv = dict(name=name, primary=primary, secondary=secondary, custom=True, trusted=True)
        with self._lock:
            self._servers.append(srv)
            self._save()
        return dict(ok=True, server=srv)

    def set_trusted(self, primary, value):
        with self._lock:
            for s in self._servers:
                if s["primary"] == primary:
                    s["trusted"] = bool(value)
            self._save()
        return True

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
            quit_app(self)

    def open_url(self, url):
        url = (url or "").strip()
        if url.startswith(("https://", "http://")):
            webbrowser.open(url)
            return True
        return False

    def check_update(self):
        def run():
            res = check_github_update()
            if res.get("available"):
                self._push("onUpdate", res)
        threading.Thread(target=run, daemon=True).start()
        return True

    def check_update_now(self):
        return check_github_update()

    def install_update(self, version, fallback_url=""):
        if getattr(self, "_updating", False):
            return False
        self._updating = True

        def run():
            try:
                tag = str(version or "").strip()
                # só aceita versões no formato v2.2 / v2.2.1 (nada de caminhos estranhos)
                if not re.fullmatch(r"v?\d+(\.\d+){0,3}", tag):
                    raise ValueError("versão inválida")
                ver_num = tag.lstrip("vV")
                name = f"Peregrino-DNS-Instalador-{ver_num}.exe"
                base = f"https://github.com/{GITHUB_REPO}/releases/download/{tag}/"
                # 1) impressão digital oficial (SHA-256) publicada junto com o instalador
                req = urllib.request.Request(base + name + ".sha256", headers={"User-Agent": "Peregrino-DNS"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    m = re.search(r"\b([0-9a-fA-F]{64})\b", r.read(4096).decode("utf-8", "replace"))
                if not m:
                    raise ValueError("não achei a impressão digital (SHA-256) da atualização")
                expected = m.group(1).lower()
                dest = os.path.join(tempfile.gettempdir(), name)
                sha = hashlib.sha256()
                req = urllib.request.Request(base + name, headers={"User-Agent": "Peregrino-DNS"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    total = int(resp.headers.get("Content-Length") or 0)
                    done_bytes, last_pct = 0, -1
                    with open(dest, "wb") as f:
                        while True:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            f.write(chunk)
                            sha.update(chunk)
                            done_bytes += len(chunk)
                            if total > 0:
                                pct = min(100, int(done_bytes * 100 / total))
                                if pct != last_pct and (pct - last_pct >= 2 or pct == 100):
                                    last_pct = pct
                                    self._push("onUpdateProgress", dict(pct=pct))
                # 2) só roda se o arquivo baixado for exatamente o publicado
                if sha.hexdigest().lower() != expected:
                    try:
                        os.remove(dest)
                    except OSError:
                        pass
                    raise ValueError("o arquivo baixado não confere com o oficial; a atualização foi cancelada por segurança")
                self._push("onUpdateProgress", dict(pct=100, done=True))
                if IS_WINDOWS:
                    ctypes.windll.shell32.ShellExecuteW(None, "open", dest, None, None, 1)
                    time.sleep(0.8)
                    quit_app(self)
            except Exception as e:
                self._updating = False
                self._push("onUpdateProgress", dict(error=str(e)))
        threading.Thread(target=run, daemon=True).start()
        return True


# --------------------------------------------------------------------------- #
def ensure_webview():
    try:
        import webview  # noqa: F401
    except ImportError:
        if getattr(sys, "frozen", False):
            raise
        flags = 0x08000000 if IS_WINDOWS else 0
        subprocess.run([sys.executable, "-m", "pip", "install", "pywebview"], creationflags=flags)
    import webview
    return webview


# --------------------------------------------------------------------------- #
#  Ícone na bandeja do Windows (perto do relógio)
# --------------------------------------------------------------------------- #
def quit_app(api):
    api._quitting = True
    tray = getattr(api, "_tray", None)
    if tray:
        try:
            tray.stop()
        except Exception:
            pass
    if api._window:
        api._window.destroy()


def ensure_tray_libs():
    try:
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        if getattr(sys, "frozen", False):
            raise
        flags = 0x08000000 if IS_WINDOWS else 0
        subprocess.run([sys.executable, "-m", "pip", "install", "pystray", "pillow"], creationflags=flags)
    import pystray
    from PIL import Image
    return pystray, Image


def start_tray(api):
    """Cria o ícone da bandeja. Se não der (sem a biblioteca), o programa segue normal."""
    try:
        pystray, Image = ensure_tray_libs()
    except Exception:
        return None
    Item, Menu = pystray.MenuItem, pystray.Menu
    state = {"dns": "—", "busy": False}
    # ícone branco (bem visível na bandeja escura do Windows); se faltar, usa o brasão
    tray_png = os.path.join(base_dir(), "ui", "imagens", "bandeja.png")
    img = Image.open(tray_png if os.path.exists(tray_png) else os.path.join(base_dir(), "ui", "imagens", "icone.png"))

    def notify(msg):
        try:
            icon.notify(msg, "Peregrino DNS")
        except Exception:
            pass

    def refresh_ui():
        if api._window:
            try:
                api._window.evaluate_js("window.refreshCurrent && refreshCurrent()")
            except Exception:
                pass

    def update_dns():
        d = current_dns(ALL_ADAPTERS) if IS_WINDOWS else []
        v4 = [x for x in d if ":" not in x]
        state["dns"] = ", ".join(v4 or d) or "automático"

    def dns_loop():
        while not getattr(api, "_quitting", False):
            try:
                update_dns()
            except Exception:
                pass
            time.sleep(10)

    def can_change():
        if not IS_WINDOWS:
            return False
        if not is_admin():
            notify("Para trocar o DNS, abra o Peregrino como administrador.")
            return False
        return True

    def apply(name, primary, secondary):
        if not secondary:          # sem secundário: usa Cloudflare ou Google de reserva
            secondary = "8.8.8.8" if primary == "1.1.1.1" else "1.1.1.1"
        code, _, err = set_dns(ALL_ADAPTERS, [primary, secondary])
        if code == 0:
            notify(f"DNS trocado para {name} ({primary}, {secondary})")
        else:
            notify("Não consegui trocar o DNS: " + (err or "erro")[:120])
        update_dns()
        refresh_ui()

    def apply_server(srv):
        def act(icon, item):
            if can_change():
                threading.Thread(target=apply, args=(srv["name"], srv["primary"], srv["secondary"]),
                                 daemon=True).start()
        return act

    def fastest(icon, item):
        if state["busy"] or not can_change():
            return
        state["busy"] = True
        notify("Testando os DNS… em alguns segundos eu aplico o mais rápido.")

        def run():
            try:
                servers = [s for s in api._servers if s.get("trusted")]
                with ThreadPoolExecutor(max_workers=6) as ex:
                    res = list(ex.map(lambda s: test_server(s["primary"])[0], servers))
                ok = sorted([(ms, s) for ms, s in zip(res, servers) if ms is not None], key=lambda x: x[0])
                if not ok:
                    notify("Nenhum servidor respondeu. Verifique sua internet.")
                    return
                # primário: o mais rápido; secundário: o mais rápido de OUTRA empresa
                prov = lambda srv: srv["name"].split(" (")[0].split(" ")[0].lower()
                ms, best = ok[0]
                other = next((x for x in ok[1:] if prov(x[1]) != prov(best)), None)
                sec = other[1]["primary"] if other else best["secondary"]
                label = best["name"] + (f" + {other[1]['name']}" if other else "")
                apply(label, best["primary"], sec)
            finally:
                state["busy"] = False
        threading.Thread(target=run, daemon=True).start()

    def reset(icon, item):
        if can_change():
            code, _, err = reset_dns(ALL_ADAPTERS)
            notify("DNS voltou para o automático." if code == 0 else "Erro: " + (err or "")[:120])
            update_dns(); refresh_ui()

    def flush(icon, item):
        if can_change():
            code, _, err = flush_dns()
            notify("Cache DNS limpo." if code == 0 else "Erro: " + (err or "")[:120])

    def show(icon, item):
        if api._window:
            api._window.show()
            try:
                api._window.restore()
            except Exception:
                pass

    def servers_menu():
        return [Item(s["name"] + ("" if s.get("trusted") else "  (não verificado)"), apply_server(s))
                for s in api._servers[:30]]

    menu = Menu(
        Item("Abrir Peregrino DNS", show, default=True),
        Item(lambda item: "DNS atual: " + state["dns"], None, enabled=False),
        Menu.SEPARATOR,
        Item("Aplicar o mais rápido", fastest),
        Item("Trocar DNS", Menu(servers_menu)),
        Item("Voltar ao automático", reset),
        Item("Limpar cache DNS", flush),
        Menu.SEPARATOR,
        Item("Sair", lambda icon, item: quit_app(api)),
    )
    icon = pystray.Icon("peregrino_dns", img, "Peregrino DNS", menu)
    api._tray = icon
    api._tray_notify = notify
    threading.Thread(target=icon.run, daemon=True).start()
    threading.Thread(target=dns_loop, daemon=True).start()
    return icon


# --------------------------------------------------------------------------- #
#  Atalho na área de trabalho e ícone na barra de tarefas
# --------------------------------------------------------------------------- #
APP_ID = "Peregrino.DNS"


def app_dir():
    return os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))


def ensure_desktop_shortcut():
    """Cria (na primeira vez) e mantém atualizado o atalho "Peregrino DNS" na área de trabalho.
    O atalho abre já como administrador, com o ícone do brasão."""
    if not IS_WINDOWS or getattr(sys, "frozen", False):
        return          # na versão instalada, quem cria os atalhos é o instalador
    flag = os.path.join(os.path.expanduser("~"), ".peregrino_dns_atalho")
    first = not os.path.exists(flag)
    ico = os.path.join(app_dir(), "icone.ico")
    if getattr(sys, "frozen", False):
        target, args = sys.executable, ""
        ico = sys.executable          # o .exe já tem o ícone dentro
    else:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        target = pyw if os.path.exists(pyw) else sys.executable
        args = '"' + os.path.abspath(__file__) + '"'
    q = ps_quote
    code, out, _ = powershell(
        "$d=[Environment]::GetFolderPath('Desktop'); $p=Join-Path $d 'Peregrino DNS.lnk'; "
        f"if((Test-Path $p) -or ${str(first).lower()}){{ "
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($p); "
        f"$s.TargetPath={q(target)}; $s.Arguments={q(args)}; $s.WorkingDirectory={q(app_dir())}; "
        f"$s.IconLocation={q(ico + ',0')}; $s.Description='Peregrino DNS'; $s.Save(); "
        # marca 'Executar como administrador' no atalho
        "$b=[IO.File]::ReadAllBytes($p); $b[0x15]=$b[0x15] -bor 0x20; [IO.File]::WriteAllBytes($p,$b); 'ok' }")
    if first:
        try:
            open(flag, "w").write("atalho criado")
        except OSError:
            pass


def set_taskbar_identity():
    if IS_WINDOWS:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass


def set_window_icon(title):
    """Coloca o brasão na janela e na barra de tarefas."""
    if not IS_WINDOWS:
        return
    try:
        u = ctypes.windll.user32
        ico = os.path.join(base_dir(), "icone.ico")
        hwnd = 0
        for _ in range(50):
            hwnd = u.FindWindowW(None, title)
            if hwnd:
                break
            time.sleep(.1)
        if not hwnd:
            return
        IMAGE_ICON, LR_LOADFROMFILE, WM_SETICON = 1, 0x10, 0x80
        big = u.LoadImageW(None, ico, IMAGE_ICON, 256, 256, LR_LOADFROMFILE)
        small = u.LoadImageW(None, ico, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        if big:
            u.SendMessageW(hwnd, WM_SETICON, 1, big)
        if small:
            u.SendMessageW(hwnd, WM_SETICON, 0, small)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
#  Uma janela só: se o Peregrino já está aberto, a nova cópia só traz ele para a frente
# --------------------------------------------------------------------------- #
INSTANCE_PORT = 47653


def already_running():
    """Tenta 'pegar' a porta local. Se outra cópia já pegou, pede para ela aparecer e devolve True."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if IS_WINDOWS:
            srv.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
        srv.bind(("127.0.0.1", INSTANCE_PORT))
        srv.listen(2)
        return srv
    except OSError:
        srv.close()
        try:
            with socket.create_connection(("127.0.0.1", INSTANCE_PORT), timeout=2) as c:
                c.sendall(b"mostrar")
        except OSError:
            pass
        return True


def listen_for_show(srv, api):
    def loop():
        while not getattr(api, "_quitting", False):
            try:
                conn, _ = srv.accept()
                with conn:
                    if conn.recv(16).startswith(b"mostrar") and api._window:
                        api._window.show()
                        try:
                            api._window.restore()
                        except Exception:
                            pass
                        if IS_WINDOWS:
                            try:
                                hwnd = ctypes.windll.user32.FindWindowW(None, api._title)
                                if hwnd:
                                    ctypes.windll.user32.ShowWindow(hwnd, 9)
                                    ctypes.windll.user32.SetForegroundWindow(hwnd)
                            except Exception:
                                pass
            except OSError:
                break
    threading.Thread(target=loop, daemon=True).start()


def main():
    single = already_running()
    if single is True:
        return                      # já estava aberto: só trouxemos a janela para a frente
    set_taskbar_identity()
    threading.Thread(target=ensure_desktop_shortcut, daemon=True).start()
    webview = ensure_webview()
    api = Api()
    title = "Peregrino DNS" + ("  (Administrador)" if IS_WINDOWS and is_admin() else "")
    window = webview.create_window(
        title, os.path.join(base_dir(), "ui", "index.html"), js_api=api,
        width=1360, height=820, min_size=(1100, 700), background_color="#0a0e15")
    api._window = window
    api._quitting = False
    api._title = title
    listen_for_show(single, api)

    # fechar a janela só esconde: o Peregrino continua na bandeja
    tray = start_tray(api)
    warned = {"v": False}

    def on_closing():
        if tray is None or api._quitting:
            return True
        window.hide()
        if not warned["v"]:
            warned["v"] = True
            try:
                api._tray_notify("O Peregrino continua aqui na bandeja. Clique com o botão direito para trocar o DNS ou sair.")
            except Exception:
                pass
        return False
    try:
        window.events.closing += on_closing
    except Exception:
        pass
    try:
        window.events.shown += lambda: threading.Thread(target=set_window_icon, args=(title,), daemon=True).start()
    except Exception:
        pass

    icon = os.path.join(base_dir(), "icone.ico")
    try:
        webview.start(icon=icon if os.path.exists(icon) else None)
    except TypeError:
        webview.start()


if __name__ == "__main__":
    main()
