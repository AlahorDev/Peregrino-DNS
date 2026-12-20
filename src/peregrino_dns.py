#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Peregrino DNS v2.9 - testador e trocador de DNS para Windows.

Autor: Alahor Lab — https://youtube.com/@AlahorLab
Copyright (c) 2026 Alahor Lab — Licença MIT

A parte de rede e Windows fica neste arquivo (Python).
A tela fica em ui/index.html e roda com pywebview (motor do Edge, ja vem no Windows 11).
Na primeira vez o programa instala o pywebview sozinho.
"""

import ctypes
import gc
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

VERSION = "v2.9"
GITHUB_REPO = "AlahorDev/Peregrino-DNS"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"

# Notas de atualização mostradas quando o programa reabre após atualizar
RELEASE_NOTES = {
    "novidades": [
        "Raio-X do DNS: audita em 1 clique a velocidade, criptografia (DoH), sequestro de DNS e proteção ativa da sua conexão.",
        "Modos rápidos em 1 clique (na tela e na bandeja): Modo Jogo, Modo Blindado e Modo Família.",
        "Piloto automático inteligente: monitora o DNS em segundo plano e troca sozinho para o mais rápido se falhar ou ficar lento.",
        "Suporte a 6 idiomas (Português, Inglês, Espanhol, Francês, Alemão e Italiano) com detecção automática e seletor na barra lateral.",
        "Catálogo oficial expandido para 39 servidores DNS confiáveis (incluindo DNS4EU, Control D, CIRA Canadian Shield, UltraDNS e DNS.SB) com ampla cobertura de IPv6 e DoH.",
        "Interface reorganizada: barra lateral mais limpa, ações da lista ao lado dos servidores, botão rápido 'Aplicar' na linha, contraste melhorado e painel de DNS personalizado recolhível.",
    ],
    "correcoes": [
        "Removida entrada duplicada no catálogo seguro de servidores DNS.",
        "Ações da lista desabilitadas automaticamente quando nenhum servidor está selecionado.",
    ],
}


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
    "Quad9 (sem filtro)": ("2620:fe::10", "2620:fe::fe:10"),
    "Quad9 (com ECS)": ("2620:fe::11", "2620:fe::fe:11"),
    "OpenDNS": ("2620:119:35::35", "2620:119:53::53"),
    "OpenDNS FamilyShield": ("2620:119:35::123", "2620:119:53::123"),
    "OpenDNS (sem filtro)": ("2620:0:ccc::2", "2620:0:ccd::2"),
    "AdGuard (bloqueia anuncios)": ("2a10:50c0::ad1:ff", "2a10:50c0::ad2:ff"),
    "AdGuard (familia)": ("2a10:50c0::bad1:ff", "2a10:50c0::bad2:ff"),
    "AdGuard (sem filtro)": ("2a10:50c0::1:ff", "2a10:50c0::2:ff"),
    "CleanBrowsing (familia)": ("2a0d:2a00:1::", "2a0d:2a00:2::"),
    "CleanBrowsing (adulto)": ("2a0d:2a00:1::1", "2a0d:2a00:2::1"),
    "CleanBrowsing (seguranca)": ("2a0d:2a00:1::2", "2a0d:2a00:2::2"),
    "Control D": ("2606:1a40::", "2606:1a40:1::"),
    "Control D (bloqueia malware)": ("2606:1a40::1", "2606:1a40:1::1"),
    "Control D (sem anuncios)": ("2606:1a40::2", "2606:1a40:1::2"),
    "Control D (familia)": ("2606:1a40::4", "2606:1a40:1::4"),
    "DNS4EU (seguranca)": ("2a13:1001::86:54:11:1", "2a13:1001::86:54:11:201"),
    "DNS4EU (sem anuncios)": ("2a13:1001::86:54:11:13", "2a13:1001::86:54:11:213"),
    "DNS4EU (familia)": ("2a13:1001::86:54:11:12", "2a13:1001::86:54:11:212"),
    "DNS4EU (familia + sem anuncios)": ("2a13:1001::86:54:11:11", "2a13:1001::86:54:11:211"),
    "DNS4EU (sem filtro)": ("2a13:1001::86:54:11:100", "2a13:1001::86:54:11:200"),
    "CIRA Canadian Shield": ("2620:10a:80bb::10", "2620:10a:80bc::10"),
    "CIRA Canadian Shield (seguranca)": ("2620:10a:80bb::20", "2620:10a:80bc::20"),
    "CIRA Canadian Shield (familia)": ("2620:10a:80bb::30", "2620:10a:80bc::30"),
    "UltraDNS (seguranca)": ("2610:a1:1018::2", "2610:a1:1019::2"),
    "UltraDNS (familia)": ("2610:a1:1018::3", "2610:a1:1019::3"),
    "DNS.SB": ("2a09::", "2a11::"),
    "Quad101 (TWNIC)": ("2001:de4::101", "2001:de4::102"),
    "DNS.WATCH": ("2001:1608:10:25::1c04:b12f", "2001:1608:10:25::9249:d69b"),
    "Hurricane Electric": ("2001:470:20::2", ""),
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
    ("CleanBrowsing (familia)", "185.228.168.168", "185.228.169.168"),
    ("Comodo Secure", "8.26.56.26", "8.20.247.20"),
    ("Control D", "76.76.2.0", "76.76.10.0"),
]

# Tipo de proteção de cada servidor (pelo DNS primário):
#   livre     = sem filtro nenhum
#   seguranca = bloqueia vírus, golpes e sites falsos
#   anuncios  = bloqueia anúncios e rastreadores (e também golpes)
#   familia   = bloqueia conteúdo adulto (+18), e também golpes
CATEGORY = {
    "8.8.8.8": "livre", "1.1.1.1": "livre", "1.1.1.2": "seguranca", "1.1.1.3": "familia",
    "9.9.9.9": "seguranca", "208.67.222.222": "seguranca", "208.67.222.123": "familia",
    "94.140.14.14": "anuncios", "94.140.14.15": "familia", "185.228.168.9": "seguranca",
    "185.228.168.168": "familia", "185.228.168.10": "familia", "8.26.56.26": "seguranca",
    "76.76.2.0": "livre", "76.76.2.1": "seguranca", "76.76.2.2": "anuncios", "76.76.2.4": "familia",
    "9.9.9.10": "livre", "9.9.9.11": "seguranca",
    "94.140.14.140": "livre", "208.67.222.2": "livre", "64.6.64.6": "livre", "84.200.69.80": "livre",
    "76.76.19.19": "anuncios", "149.112.121.10": "livre", "149.112.121.20": "seguranca",
    "149.112.121.30": "familia", "101.101.101.101": "livre",
    "95.85.95.85": "livre", "74.82.42.42": "livre", "195.46.39.39": "seguranca",
    "86.54.11.1": "seguranca", "86.54.11.13": "anuncios", "86.54.11.12": "familia",
    "86.54.11.11": "familia", "86.54.11.100": "livre",
    "156.154.70.2": "seguranca", "156.154.70.3": "familia", "185.222.222.222": "livre",
}
CATEGORY_NAMES = {"livre": "Sem filtro", "seguranca": "Segurança",
                  "anuncios": "Sem anúncios", "familia": "Família"}

# Endereço criptografado (DNS por HTTPS) de cada servidor que oferece isso
_DOH = {
    "https://dns.google/dns-query": ["8.8.8.8", "8.8.4.4", "2001:4860:4860::8888", "2001:4860:4860::8844"],
    "https://cloudflare-dns.com/dns-query": ["1.1.1.1", "1.0.0.1", "2606:4700:4700::1111", "2606:4700:4700::1001"],
    "https://security.cloudflare-dns.com/dns-query": ["1.1.1.2", "1.0.0.2", "2606:4700:4700::1112", "2606:4700:4700::1002"],
    "https://family.cloudflare-dns.com/dns-query": ["1.1.1.3", "1.0.0.3", "2606:4700:4700::1113", "2606:4700:4700::1003"],
    "https://dns.quad9.net/dns-query": ["9.9.9.9", "149.112.112.112", "2620:fe::fe", "2620:fe::9"],
    "https://dns10.quad9.net/dns-query": ["9.9.9.10", "149.112.112.10", "2620:fe::10", "2620:fe::fe:10"],
    "https://dns11.quad9.net/dns-query": ["9.9.9.11", "149.112.112.11", "2620:fe::11", "2620:fe::fe:11"],
    "https://doh.opendns.com/dns-query": ["208.67.222.222", "208.67.220.220", "2620:119:35::35", "2620:119:53::53"],
    "https://doh.familyshield.opendns.com/dns-query": ["208.67.222.123", "208.67.220.123", "2620:119:35::123", "2620:119:53::123"],
    "https://dns.adguard-dns.com/dns-query": ["94.140.14.14", "94.140.15.15", "2a10:50c0::ad1:ff", "2a10:50c0::ad2:ff"],
    "https://family.adguard-dns.com/dns-query": ["94.140.14.15", "94.140.15.16", "2a10:50c0::bad1:ff", "2a10:50c0::bad2:ff"],
    "https://unfiltered.adguard-dns.com/dns-query": ["94.140.14.140", "94.140.14.141", "2a10:50c0::1:ff", "2a10:50c0::2:ff"],
    "https://doh.cleanbrowsing.org/doh/security-filter/": ["185.228.168.9", "185.228.169.9", "2a0d:2a00:1::2", "2a0d:2a00:2::2"],
    "https://doh.cleanbrowsing.org/doh/family-filter/": ["185.228.168.168", "185.228.169.168", "2a0d:2a00:1::", "2a0d:2a00:2::"],
    "https://doh.cleanbrowsing.org/doh/adult-filter/": ["185.228.168.10", "185.228.169.11", "2a0d:2a00:1::1", "2a0d:2a00:2::1"],
    "https://freedns.controld.com/p0": ["76.76.2.0", "76.76.10.0", "2606:1a40::", "2606:1a40:1::"],
    "https://freedns.controld.com/p1": ["76.76.2.1", "76.76.10.1", "2606:1a40::1", "2606:1a40:1::1"],
    "https://freedns.controld.com/p2": ["76.76.2.2", "76.76.10.2", "2606:1a40::2", "2606:1a40:1::2"],
    "https://freedns.controld.com/family": ["76.76.2.4", "76.76.10.4", "2606:1a40::4", "2606:1a40:1::4"],
    "https://protective.joindns4.eu/dns-query": ["86.54.11.1", "86.54.11.201", "2a13:1001::86:54:11:1", "2a13:1001::86:54:11:201"],
    "https://noads.joindns4.eu/dns-query": ["86.54.11.13", "86.54.11.213", "2a13:1001::86:54:11:13", "2a13:1001::86:54:11:213"],
    "https://child.joindns4.eu/dns-query": ["86.54.11.12", "86.54.11.212", "2a13:1001::86:54:11:12", "2a13:1001::86:54:11:212"],
    "https://child-noads.joindns4.eu/dns-query": ["86.54.11.11", "86.54.11.211", "2a13:1001::86:54:11:11", "2a13:1001::86:54:11:211"],
    "https://unfiltered.joindns4.eu/dns-query": ["86.54.11.100", "86.54.11.200", "2a13:1001::86:54:11:100", "2a13:1001::86:54:11:200"],
    "https://private.canadianshield.cira.ca/dns-query": ["149.112.121.10", "149.112.122.10", "2620:10a:80bb::10", "2620:10a:80bc::10"],
    "https://protected.canadianshield.cira.ca/dns-query": ["149.112.121.20", "149.112.122.20", "2620:10a:80bb::20", "2620:10a:80bc::20"],
    "https://family.canadianshield.cira.ca/dns-query": ["149.112.121.30", "149.112.122.30", "2620:10a:80bb::30", "2620:10a:80bc::30"],
    "https://doh.dns.sb/dns-query": ["185.222.222.222", "45.11.45.11", "2a09::", "2a11::"],
    "https://dns.twnic.tw/dns-query": ["101.101.101.101", "101.102.103.104", "2001:de4::101", "2001:de4::102"],
}
DOH_TEMPLATES = {ip: tpl for tpl, ips in _DOH.items() for ip in ips}

# Teste em três partes (parecido com os medidores profissionais):
#   sites guardados = sites populares que o servidor já tem na memória
#   nomes novos     = nomes que ninguém pediu ainda (o servidor tem que ir buscar)
#   .com            = o servidor consultando a central dos endereços .com
CACHED_DOMAINS = ["google.com", "youtube.com", "facebook.com", "wikipedia.org", "microsoft.com", "whatsapp.com"]
UNCACHED_BASES = ["google.com", "microsoft.com", "wikipedia.org", "amazon.com", "cloudflare.com"]
ROUNDS = 2        # quantas vezes consulta cada site guardado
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


def _rand_label():
    return "pg%010x" % random.getrandbits(40)


def test_server_detail(ip):
    """Mede o servidor em três partes e devolve um resumo.
    A nota final é a média das três partes, piorada se ele deixou consultas sem resposta."""
    for d in CACHED_DOMAINS:                      # aquece: deixa os sites populares na memória dele
        dns_query_ms(ip, d, timeout=1.2)
    parts = {"cached": [], "uncached": [], "dotcom": []}
    plan = [("cached", d) for _ in range(ROUNDS) for d in CACHED_DOMAINS]
    plan += [("uncached", f"{_rand_label()}.{b}") for b in random.sample(UNCACHED_BASES, 4)]
    plan += [("dotcom", f"{_rand_label()}.com") for _ in range(3)]
    fails = 0
    for kind, name in plan:
        t = dns_query_ms(ip, name)
        if t is None:
            fails += 1
        else:
            parts[kind].append(t)
    total = len(plan)
    if not parts["cached"] and not parts["uncached"]:
        return dict(avg=None, best=None, fails=fails, total=total, cached=None, uncached=None, dotcom=None)
    mean = {k: (sum(v) / len(v) if v else TIMEOUT * 1000) for k, v in parts.items()}
    score = (mean["cached"] + mean["uncached"] + mean["dotcom"]) / 3
    score *= 1 + 1.5 * fails / total
    best = min(t for v in parts.values() for t in v)
    return dict(avg=score, best=best, fails=fails, total=total,
                cached=mean["cached"] if parts["cached"] else None,
                uncached=mean["uncached"] if parts["uncached"] else None,
                dotcom=mean["dotcom"] if parts["dotcom"] else None)


def test_server(ip):
    """Testa um servidor e retorna (nota_ms, melhor_ms, falhas, total)."""
    r = test_server_detail(ip)
    return r["avg"], r["best"], r["fails"], r["total"]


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
    # o comando vai "embrulhado" (base64), assim aspas e barras nunca se perdem no caminho
    import base64
    full = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'; " + script
    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
           "-EncodedCommand", base64.b64encode(full.encode("utf-16-le")).decode("ascii")]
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


def set_dns(adapter, addresses, encrypt=False):
    code, err, _ = set_dns_full(adapter, addresses, encrypt)
    return code, "", err


def reset_dns(adapter):
    names = ",".join(ps_quote(a) for a in _targets(adapter))
    pre = _doh_script(names, []) if doh_supported() else ""
    return powershell(
        pre + f"foreach($n in @({names})){{Set-DnsClientServerAddress -InterfaceAlias $n "
        f"-ResetServerAddresses -ErrorAction Stop}}; Clear-DnsClientCache")


def flush_dns():
    return powershell("Clear-DnsClientCache")


# ---------- DNS original (para poder voltar depois) ----------
BACKUP_FILE = os.path.join(os.path.expanduser("~"), "peregrino_dns_original.json")
_REG_TCP4 = r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
_REG_TCP6 = r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters\Interfaces"
_REG_DOH = r"HKLM:\SYSTEM\CurrentControlSet\Services\Dnscache\InterfaceSpecificParameters"


def _split_ns(text):
    return [x for x in re.split(r"[\s,;]+", str(text or "")) if x and valid_ip(x)]


def read_dns_config(names):
    """Lê como cada placa está configurada agora: automático (vazio) ou endereços fixos,
    e quais endereços estão com criptografia ligada."""
    if not names:
        return {}
    lst = ",".join(ps_quote(n) for n in names)
    script = (
        "$r=@{}; foreach($n in @(" + lst + ")){ $a=Get-NetAdapter -Name $n -ErrorAction SilentlyContinue; "
        "if(-not $a){continue}; $g=$a.InterfaceGuid; "
        f"$v4=(Get-ItemProperty -Path \"{_REG_TCP4}\\$g\" -Name NameServer -ErrorAction SilentlyContinue).NameServer; "
        f"$v6=(Get-ItemProperty -Path \"{_REG_TCP6}\\$g\" -Name NameServer -ErrorAction SilentlyContinue).NameServer; "
        "$doh=@(); foreach($f in 'Doh','Doh6'){ "
        f"$k=\"{_REG_DOH}\\$g\\DohInterfaceSettings\\$f\"; "
        "if(Test-Path $k){ Get-ChildItem $k | ForEach-Object { "
        "$v=(Get-ItemProperty -Path $_.PSPath -Name DohFlags -ErrorAction SilentlyContinue).DohFlags; "
        "if($v -ne $null){ $doh+=[pscustomobject]@{fam=$f; ip=$_.PSChildName; flags=[int64]$v} } } } }; "
        "$r[$n]=[pscustomobject]@{guid=\"$g\"; v4=\"$v4\"; v6=\"$v6\"; doh=@($doh)} }; "
        "$r | ConvertTo-Json -Depth 5 -Compress")
    code, out, _ = powershell(script)
    if code != 0 or not out.strip():
        return {}
    try:
        data = json.loads(out)
    except ValueError:
        return {}
    res = {}
    for name, d in (data or {}).items():
        doh = d.get("doh") or []
        if isinstance(doh, dict):
            doh = [doh]
        res[name] = dict(guid=d.get("guid", ""), v4=_split_ns(d.get("v4")), v6=_split_ns(d.get("v6")),
                         doh=[dict(fam=x.get("fam"), ip=x.get("ip"), flags=int(x.get("flags") or 0))
                              for x in doh if x.get("ip") and x.get("fam") in ("Doh", "Doh6")])
    return res


def load_backup():
    try:
        with open(BACKUP_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def ensure_backup(adapter):
    """Na primeira troca de cada placa, guarda como ela estava antes (só uma vez)."""
    data = load_backup()
    missing = [n for n in _targets(adapter) if n not in data]
    if not missing:
        return
    now = read_dns_config(missing)
    if not now:
        return
    stamp = time.strftime("%d/%m/%Y %H:%M")
    for n, cfg in now.items():
        cfg["saved"] = stamp
        data[n] = cfg
    try:
        with open(BACKUP_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def describe_backup(cfg):
    addrs = (cfg.get("v4") or []) + (cfg.get("v6") or [])
    return ", ".join(addrs) if addrs else "automático (da operadora / roteador)"


def _doh_script(names_ps, enc_ips):
    """Trecho de PowerShell que liga a criptografia só nos endereços de enc_ips
    e desliga nos outros (de cada placa)."""
    ips = ",".join(ps_quote(i) for i in enc_ips) or "''"
    tpls = ",".join(ps_quote(DOH_TEMPLATES[i]) for i in enc_ips) or "''"
    return (
        f"$eip=@({ips}); $etp=@({tpls}); "
        "for($i=0;$i -lt $eip.Count;$i++){ if(-not $eip[$i]){continue}; "
        "if(Get-DnsClientDohServerAddress -ServerAddress $eip[$i] -ErrorAction SilentlyContinue){ "
        "Set-DnsClientDohServerAddress -ServerAddress $eip[$i] -DohTemplate $etp[$i] -AllowFallbackToUdp $False -AutoUpgrade $True -ErrorAction SilentlyContinue | Out-Null } "
        "else { Add-DnsClientDohServerAddress -ServerAddress $eip[$i] -DohTemplate $etp[$i] -AllowFallbackToUdp $False -AutoUpgrade $True -ErrorAction SilentlyContinue | Out-Null } }; "
        f"foreach($n in @({names_ps})){{ $g=(Get-NetAdapter -Name $n -ErrorAction SilentlyContinue).InterfaceGuid; if(-not $g){{continue}}; "
        f"$base=\"{_REG_DOH}\\$g\\DohInterfaceSettings\"; "
        "foreach($f in 'Doh','Doh6'){ if(Test-Path \"$base\\$f\"){ Remove-Item -Path \"$base\\$f\\*\" -Recurse -Force -ErrorAction SilentlyContinue } }; "
        "foreach($ip in $eip){ if(-not $ip){continue}; $f= if($ip.Contains(':')){'Doh6'}else{'Doh'}; "
        "$k=\"$base\\$f\\$ip\"; New-Item -Path $k -Force | Out-Null; "
        "New-ItemProperty -Path $k -Name DohFlags -PropertyType QWord -Value 1 -Force | Out-Null } }; ")


def doh_supported():
    """A criptografia do próprio Windows só existe no Windows 11 (build 22000 ou mais novo)."""
    if not IS_WINDOWS:
        return False
    try:
        return sys.getwindowsversion().build >= 22000
    except Exception:
        return False


_doh_ok_cache = {}


def doh_works(template, timeout=5):
    """Confere se o endereço criptografado responde de verdade antes de ligar.
    Assim a internet nunca fica sem DNS por causa da criptografia."""
    if template in _doh_ok_cache:
        return _doh_ok_cache[template]
    ok = False
    try:
        _, packet = build_query("google.com")
        packet = b"\x00\x00" + packet[2:]               # no DNS por HTTPS o número da consulta é 0
        req = urllib.request.Request(template, data=packet, method="POST", headers={
            "Content-Type": "application/dns-message", "Accept": "application/dns-message",
            "User-Agent": "Peregrino-DNS"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(4096)
        ok = len(data) >= 12 and (data[3] & 0x0F) == 0 and struct.unpack(">H", data[6:8])[0] > 0
    except Exception:
        ok = False
    _doh_ok_cache[template] = ok
    return ok


def encryptable(addrs):
    """Dos endereços, quais têm criptografia e estão respondendo."""
    out = []
    for a in addrs:
        tpl = DOH_TEMPLATES.get(a)
        if tpl and doh_works(tpl):
            out.append(a)
    return out


def set_dns_full(adapter, addresses, encrypt=False):
    """Troca o DNS e liga (ou desliga) a criptografia. Devolve (code, err, ips_criptografados)."""
    addresses = [a for a in addresses if a]
    enc = encryptable(addresses) if (encrypt and doh_supported()) else []
    names = ",".join(ps_quote(a) for a in _targets(adapter))
    addrs = ",".join(ps_quote(a) for a in addresses)
    pre = _doh_script(names, enc) if doh_supported() else ""
    code, _, err = powershell(
        pre + f"foreach($n in @({names})){{Set-DnsClientServerAddress -InterfaceAlias $n "
        f"-ServerAddresses ({addrs}) -ErrorAction Stop}}; Clear-DnsClientCache")
    return code, err, enc


def _doh_clear_ps(q):
    """PowerShell: apaga a criptografia que estiver ligada na placa q (já entre aspas)."""
    return (f"$g=(Get-NetAdapter -Name {q} -ErrorAction SilentlyContinue).InterfaceGuid; "
            f"$base=\"{_REG_DOH}\\$g\\DohInterfaceSettings\"; "
            "if($g){ foreach($f in 'Doh','Doh6'){ if(Test-Path \"$base\\$f\"){ "
            "Remove-Item -Path \"$base\\$f\\*\" -Recurse -Force -ErrorAction SilentlyContinue } } }")


def restore_original(adapter):
    """Volta cada placa para como estava antes da primeira troca feita pelo Peregrino."""
    data = load_backup()
    blocks, done, missing = [], [], []
    for n in _targets(adapter):
        cfg = data.get(n)
        if not cfg:
            missing.append(n)
            continue
        q = ps_quote(n)
        addrs = [a for a in (cfg.get("v4") or []) + (cfg.get("v6") or []) if valid_ip(str(a))]
        cmds = [f"Set-DnsClientServerAddress -InterfaceAlias {q} -ResetServerAddresses -ErrorAction Stop"]
        if addrs:
            cmds.append(f"Set-DnsClientServerAddress -InterfaceAlias {q} -ServerAddresses "
                        f"({','.join(ps_quote(a) for a in addrs)}) -ErrorAction Stop")
        if doh_supported():
            cmds.append(_doh_clear_ps(q))
            for d in cfg.get("doh") or []:
                ip, fam = str(d.get("ip") or ""), d.get("fam")
                if fam in ("Doh", "Doh6") and valid_ip(ip):
                    cmds.append(
                        f"if($g){{ $k=\"$base\\{fam}\\{ip}\"; New-Item -Path $k -Force | Out-Null; "
                        f"New-ItemProperty -Path $k -Name DohFlags -PropertyType QWord "
                        f"-Value {int(d.get('flags') or 0)} -Force | Out-Null }}")
        blocks.append("; ".join(cmds))
        done.append(n)
    if not blocks:
        return 1, "ainda não tenho o DNS original guardado dessa placa", done, missing
    code, _, err = powershell("; ".join(blocks) + "; Clear-DnsClientCache")
    return code, err, done, missing


def current_info(adapter):
    """DNS atual da placa e quais endereços estão criptografados."""
    if adapter == ALL_ADAPTERS:
        adapters = list_adapters()
        if not adapters:
            return dict(addrs=[], enc=[])
        adapter = adapters[0]
    q = ps_quote(adapter)
    script = (f"$a=@((Get-DnsClientServerAddress -InterfaceAlias {q} -ErrorAction SilentlyContinue).ServerAddresses); "
              "$enc=@(); ")
    if doh_supported():
        script += (f"$g=(Get-NetAdapter -Name {q} -ErrorAction SilentlyContinue).InterfaceGuid; "
                   f"$base=\"{_REG_DOH}\\$g\\DohInterfaceSettings\"; "
                   "foreach($ip in $a){ $f= if($ip.Contains(':')){'Doh6'}else{'Doh'}; "
                   "$v=(Get-ItemProperty -Path \"$base\\$f\\$ip\" -Name DohFlags -ErrorAction SilentlyContinue).DohFlags; "
                   "if($v -ge 1){ $enc+=$ip } }; ")
    script += "[pscustomobject]@{addrs=$a; enc=$enc} | ConvertTo-Json -Compress"
    code, out, _ = powershell(script)
    try:
        d = json.loads(out) if code == 0 and out.strip() else {}
    except ValueError:
        d = {}
    norm = lambda v: [v] if isinstance(v, str) else [x for x in (v or []) if isinstance(x, str)]
    return dict(addrs=norm(d.get("addrs")), enc=norm(d.get("enc")))


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def clean_env_for_child():
    """O .exe (PyInstaller onefile) deixa marcas no ambiente. Se um programa aberto por ele
    (o instalador da atualização, ou uma nova cópia como administrador) abrir o mesmo .exe,
    a cópia nova herda as marcas, acha que é "filha" da antiga e, como a antiga já fechou,
    mostra "Security validation failure: invalid originating onefile parent process".
    Esta variável manda a cópia nova ignorar as marcas e começar do zero."""
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if IS_WINDOWS:
        try:
            ctypes.windll.kernel32.SetEnvironmentVariableW("PYINSTALLER_RESET_ENVIRONMENT", "1")
        except Exception:
            pass


def relaunch_as_admin():
    clean_env_for_child()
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
    ("CleanBrowsing (adulto)", "185.228.168.10", "185.228.169.11"),
    ("Control D (bloqueia malware)", "76.76.2.1", "76.76.10.1"),
    ("Control D (sem anuncios)", "76.76.2.2", "76.76.10.2"),
    ("Control D (familia)", "76.76.2.4", "76.76.10.4"),
    ("DNS4EU (seguranca)", "86.54.11.1", "86.54.11.201"),
    ("DNS4EU (sem anuncios)", "86.54.11.13", "86.54.11.213"),
    ("DNS4EU (familia)", "86.54.11.12", "86.54.11.212"),
    ("DNS4EU (familia + sem anuncios)", "86.54.11.11", "86.54.11.211"),
    ("DNS4EU (sem filtro)", "86.54.11.100", "86.54.11.200"),
    ("UltraDNS", "64.6.64.6", "64.6.65.6"),
    ("UltraDNS (seguranca)", "156.154.70.2", "156.154.71.2"),
    ("UltraDNS (familia)", "156.154.70.3", "156.154.71.3"),
    ("DNS.SB", "185.222.222.222", "45.11.45.11"),
    ("DNS.WATCH", "84.200.69.80", "84.200.70.40"),
    ("Alternate DNS", "76.76.19.19", "76.223.122.150"),
    ("CIRA Canadian Shield", "149.112.121.10", "149.112.122.10"),
    ("CIRA Canadian Shield (seguranca)", "149.112.121.20", "149.112.122.20"),
    ("CIRA Canadian Shield (familia)", "149.112.121.30", "149.112.122.30"),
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
#  Teste de velocidade da internet (Speedtest mais próximo + reserva Cloudflare)
# --------------------------------------------------------------------------- #
import http.client
import ssl
import statistics
import urllib.parse

SPEED_HOST = "speed.cloudflare.com"
SPEED_PORT = 443
SPEED_TLS = True

CF_SERVER = {
    "label": "Cloudflare",
    "host": SPEED_HOST,
    "port": SPEED_PORT,
    "tls": SPEED_TLS,
    "ping_path": "/__down?bytes=0",
    "down_path": "/__down?bytes=50000000",
    "up_path": "/__up",
    "is_cf": True,
}

HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Peregrino-DNS", "Accept-Encoding": "identity"}


def _conn(srv=None, timeout=10):
    s = srv or CF_SERVER
    if s["tls"]:
        return http.client.HTTPSConnection(s["host"], s["port"], timeout=timeout,
                                           context=ssl.create_default_context())
    return http.client.HTTPConnection(s["host"], s["port"], timeout=timeout)


def _probe_speed_server(srv):
    """Confere se o servidor Speedtest responde rápido e aceita download; devolve ms ou None."""
    c = _conn(srv, timeout=3)
    try:
        t0 = time.perf_counter()
        c.request("GET", srv["ping_path"], headers=HDRS)
        r = c.getresponse()
        r.read()
        ms = (time.perf_counter() - t0) * 1000
        if r.status != 200:
            return None
        # segunda medição já com conexão aberta (latência real)
        t1 = time.perf_counter()
        c.request("GET", srv["ping_path"], headers=HDRS)
        r2 = c.getresponse()
        r2.read()
        ms = (time.perf_counter() - t1) * 1000
        return ms if r2.status == 200 else None
    except Exception:
        return None
    finally:
        try:
            c.close()
        except Exception:
            pass


def pick_speed_server():
    """Escolhe o servidor Speedtest mais próximo do usuário; se falhar, cai para a Cloudflare."""
    try:
        req = urllib.request.Request(
            "https://www.speedtest.net/api/js/servers?engine=js&limit=8",
            headers=HDRS,
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            items = json.loads(resp.read().decode("utf-8", errors="replace"))
        cands = []
        for it in (items or [])[:6]:
            u = urllib.parse.urlsplit(it.get("url") or "")
            if not u.hostname:
                continue
            tls = (u.scheme == "https")
            port = u.port or (443 if tls else 80)
            path = u.path or "/speedtest/upload.php"
            base = path.rsplit("/", 1)[0]
            sponsor = (it.get("sponsor") or "").strip()
            city = (it.get("name") or "").strip()
            label = f"{sponsor} · {city}" if (sponsor and city) else (sponsor or city or u.hostname)
            cands.append({
                "label": label,
                "host": u.hostname,
                "port": port,
                "tls": tls,
                "ping_path": f"{base}/latency.txt",
                "down_path": f"{base}/random4000x4000.jpg",
                "up_path": path,
                "is_cf": False,
            })
        if cands:
            with ThreadPoolExecutor(max_workers=len(cands)) as ex:
                pings = list(ex.map(_probe_speed_server, cands))
            ok = sorted([(ms, s) for ms, s in zip(pings, cands) if ms is not None], key=lambda x: x[0])
            if ok:
                return ok[0][1]
    except Exception:
        pass
    return CF_SERVER


def measure_ping(n=10, report=None, srv=None):
    s = srv or CF_SERVER
    c = _conn(s)
    times = []
    try:
        c.request("GET", s["ping_path"], headers=HDRS); c.getresponse().read()   # abre a conexão
        for _ in range(n):
            t = time.perf_counter()
            c.request("GET", s["ping_path"], headers=HDRS); c.getresponse().read()
            ms = (time.perf_counter() - t) * 1000
            times.append(ms)
            if report:
                jit = statistics.mean(abs(a - b) for a, b in zip(times, times[1:])) if len(times) > 1 else 0
                report(ms, jit)
            time.sleep(0.08)
    finally:
        c.close()
    jitter = statistics.mean(abs(a - b) for a, b in zip(times, times[1:])) if len(times) > 1 else 0
    return statistics.median(times), jitter


def _run_transfer(kind, seconds, workers, report, srv=None):
    """Baixa ou envia dados por alguns segundos e informa a velocidade (Mbps) a cada 0,25 s."""
    s = srv or CF_SERVER
    total = [0]
    lock = threading.Lock()
    stop = time.perf_counter() + seconds
    chunk = b"0" * 65536

    def worker():
        while time.perf_counter() < stop:
            c = _conn(s, timeout=15)
            try:
                if kind == "down":
                    sep = "&" if "?" in s["down_path"] else "?"
                    path = s["down_path"] if s.get("is_cf") else f"{s['down_path']}{sep}r={random.random()}"
                    c.request("GET", path, headers=HDRS)
                    r = c.getresponse()
                    if r.status != 200:
                        r.read()
                        time.sleep(.2)
                        continue
                    while time.perf_counter() < stop:
                        b = r.read(65536)
                        if not b:
                            break
                        with lock:
                            total[0] += len(b)
                else:
                    size = 20_000_000 if s.get("is_cf") else 8_000_000
                    c.putrequest("POST", s["up_path"])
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


UPDATE_FLAG = os.path.join(os.path.expanduser("~"), ".peregrino_dns_atualizado")


def just_updated():
    """Se o programa acabou de ser atualizado, devolve a versão (e apaga a marca)."""
    try:
        with open(UPDATE_FLAG, encoding="utf-8") as f:
            ver = f.read().strip()
        os.remove(UPDATE_FLAG)
    except OSError:
        return ""
    return VERSION if not _is_newer_version(ver, VERSION) else ""


SETTINGS_FILE = os.path.join(os.path.expanduser("~"), "peregrino_dns_config.json")
SETTINGS_DEFAULT = {"filter": "todos", "encrypt": False, "autopilot": False, "lang": ""}
SUPPORTED_LANGS = ("pt-BR", "en", "es", "fr", "de", "it")


def load_settings():
    cfg = dict(SETTINGS_DEFAULT)
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            if data.get("filter") in ("todos", *CATEGORY_NAMES):
                cfg["filter"] = data["filter"]
            cfg["encrypt"] = bool(data.get("encrypt", False))
            cfg["autopilot"] = bool(data.get("autopilot", False))
            if data.get("lang") in SUPPORTED_LANGS:
                cfg["lang"] = data["lang"]
    except (OSError, ValueError):
        pass
    return cfg


def save_settings(cfg):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def server_dict(name, primary, secondary, custom, trusted):
    return dict(name=name, primary=primary, secondary=secondary, custom=custom, trusted=trusted,
                cat=CATEGORY.get(primary, "outro"), doh=primary in DOH_TEMPLATES)


def load_servers():
    servers = [server_dict(n, p, s, False, True) for n, p, s in DEFAULT_SERVERS]
    try:
        with open(CUSTOM_FILE, encoding="utf-8") as f:
            for s in json.load(f):
                if s.get("primary") and all(x["primary"] != s["primary"] for x in servers):
                    # só mantém os seguros: os da busca antiga (servidores aleatórios) saem da lista
                    if not s.get("trusted", False):
                        continue
                    servers.append(server_dict(s["name"], s["primary"], s.get("secondary", ""), True, True))
    except (OSError, ValueError, KeyError):
        pass
    return servers


class Api:
    def __init__(self):
        self._window = None
        self._servers = load_servers()
        self._lock = threading.Lock()
        self._testing = False
        self._settings = load_settings()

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
                    ipv6=list(IPV6.keys()), settings=self._settings,
                    categories=CATEGORY_NAMES, doh_supported=doh_supported(),
                    updated=just_updated(), release_notes=RELEASE_NOTES)

    def save_setting(self, key, value):
        if key == "filter" and value in ("todos", *CATEGORY_NAMES):
            self._settings["filter"] = value
        elif key == "encrypt":
            self._settings["encrypt"] = bool(value)
        elif key == "autopilot":
            self._settings["autopilot"] = bool(value)
        elif key == "lang" and value in SUPPORTED_LANGS:
            self._settings["lang"] = value
        else:
            return False
        save_settings(self._settings)
        return True

    def current_info(self, adapter):
        if not IS_WINDOWS or not adapter:
            return dict(addrs=[], enc=[])
        return current_info(adapter)

    def original_info(self, adapter):
        """Mostra para a tela qual era o DNS de antes, se já foi guardado."""
        data = load_backup()
        items = [dict(adapter=n, text=describe_backup(data[n]), saved=data[n].get("saved", ""))
                 for n in (_targets(adapter) if IS_WINDOWS and adapter else []) if n in data]
        return dict(exists=bool(items), items=items)

    def restore(self, adapter):
        if not IS_WINDOWS:
            return dict(ok=False, error="Só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        code, err, done, missing = restore_original(adapter)
        return dict(ok=code == 0 and bool(done), error=err, done=done, missing=missing)

    def set_encryption(self, adapter, on):
        """Liga ou desliga a criptografia no DNS que já está aplicado agora."""
        self.save_setting("encrypt", on)
        if not IS_WINDOWS or not doh_supported():
            return dict(ok=False, unsupported=True)
        if not is_admin():
            return dict(ok=False, need_admin=True)
        cfg = read_dns_config(_targets(adapter))
        fixed = {n: c["v4"] + c["v6"] for n, c in cfg.items() if c.get("v4") or c.get("v6")}
        if not fixed:
            return dict(ok=True, applied=False, enc=[])     # está no automático: vale na próxima troca
        ensure_backup(adapter)
        enc, errs = [], []
        for n, addrs in fixed.items():
            code, err, e = set_dns_full(n, addrs, on)
            enc += [x for x in e if x not in enc]
            if code != 0:
                errs.append(err or "erro")
        return dict(ok=not errs, error="; ".join(errs), applied=True, enc=enc)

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
                r = test_server_detail(ip)
                r["ip"] = ip
                self._push("onResult", r)
            try:
                with ThreadPoolExecutor(max_workers=8) as ex:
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
                srv = server_dict(name, p, s, True, True)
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
        srv = server_dict(name, primary, secondary, True, True)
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

    def apply(self, adapter, name, primary, secondary, use_v6, encrypt=None):
        if not IS_WINDOWS:
            return dict(ok=False, error="A troca de DNS só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        if encrypt is None:
            encrypt = self._settings.get("encrypt", False)
        addrs = [primary, secondary]
        if use_v6 and name in IPV6:
            addrs += list(IPV6[name])
        addrs = [a for a in addrs if a]
        ensure_backup(adapter)                    # guarda o DNS de antes (só na primeira vez)
        code, err, enc = set_dns_full(adapter, addrs, bool(encrypt))
        return dict(ok=code == 0, error=err, addrs=addrs, enc=enc,
                    encrypt_wanted=bool(encrypt), doh_supported=doh_supported())

    def reset(self, adapter):
        if not IS_WINDOWS:
            return dict(ok=False, error="Só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        ensure_backup(adapter)
        code, _, err = reset_dns(adapter)
        return dict(ok=code == 0, error=err)

    def flush(self):
        if not IS_WINDOWS:
            return dict(ok=False, error="Só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        code, _, err = flush_dns()
        return dict(ok=code == 0, error=err)

    def run_xray(self, adapter):
        """Raio-X do DNS: verifica velocidade, criptografia (DoH), sequestro e bloqueios."""
        info = current_info(adapter) if (IS_WINDOWS and adapter) else dict(addrs=[], enc=[])
        addrs = info.get("addrs") or []
        enc = info.get("enc") or []
        v4 = [a for a in addrs if ":" not in a]
        primary = v4[0] if v4 else (addrs[0] if addrs else "")
        srv = next((s for s in self._servers if s["primary"] == primary), None) if primary else None
        dns_label = srv["name"] if srv else (primary or "Automático (operadora/roteador)")
        cat = srv["cat"] if srv else CATEGORY.get(primary, "outro")

        # 1. Velocidade do DNS atual
        ms = None
        if v4:
            ms = dns_query_ms(v4[0], "google.com", timeout=2.0)
        else:
            t0 = time.perf_counter()
            try:
                socket.getaddrinfo("google.com", 80)
                ms = (time.perf_counter() - t0) * 1000
            except OSError:
                ms = None
        if ms is None:
            speed = dict(state="err", title="Velocidade do DNS",
                         detail="Não respondeu ao teste. Verifique sua conexão.")
        elif ms < 40:
            speed = dict(state="ok", title=f"Velocidade ótima ({ms:.0f} ms)",
                         detail=f"Usando {dns_label}. Resposta bem rápida.")
        elif ms < 90:
            speed = dict(state="warn", title=f"Velocidade razoável ({ms:.0f} ms)",
                         detail=f"Usando {dns_label}. Você pode testar outros servidores para ganhar agilidade.")
        else:
            speed = dict(state="err", title=f"Velocidade lenta ({ms:.0f} ms)",
                         detail=f"Usando {dns_label}. Vale rodar “Testar DNS” e trocar por um mais rápido.")

        # 2. Criptografia (DoH)
        if enc:
            doh = dict(state="ok", title="DNS criptografado (DoH ativo)",
                       detail="Suas consultas estão protegidas: a operadora não vê os sites que você acessa.")
        elif doh_supported():
            doh = dict(state="warn", title="Sem criptografia (DoH desligado)",
                       detail="Ligue “Criptografar” no topo e aplique um servidor compatível (ex.: Cloudflare, Google, Quad9, AdGuard).")
        else:
            doh = dict(state="warn", title="Criptografia indisponível neste Windows",
                       detail="O DNS criptografado nativo do sistema existe a partir do Windows 11.")

        # 3. Sequestro de DNS (endereços inexistentes)
        if v4:
            honest = is_honest(v4[0])
        else:
            try:
                socket.getaddrinfo(f"{_rand_label()}.invalid", 80)
                honest = False
            except OSError:
                honest = True
        if honest:
            hijack = dict(state="ok", title="Sem sequestro de DNS",
                          detail="Endereços que não existem são rejeitados corretamente (sem redirecionamento).")
        else:
            hijack = dict(state="err", title="Possível sequestro de DNS",
                          detail="Seu DNS devolveu um endereço para um site inexistente. Troque para um servidor confiável.")

        # 4. Proteção / bloqueios na prática
        ad_blocked = False
        if v4:
            q = dns_query_full(v4[0], "doubleclick.net", timeout=1.8)
            if q:
                rcode, ancount = q
                ad_blocked = (rcode == 3) or (rcode == 0 and ancount == 0)
        cat_desc = {
            "livre": ("Sem filtro (foco em velocidade)", "ok",
                      "Resolve tudo o mais rápido possível, sem bloquear anúncios nem conteúdo."),
            "seguranca": ("Proteção contra golpes e vírus", "ok",
                          "Bloqueia sites maliciosos, phishing e malware conhecidos."),
            "anuncios": ("Bloqueio de anúncios e rastreadores", "ok",
                         "Bloqueia anúncios, rastreadores e sites maliciosos." +
                         (" Confirmado no teste prático." if ad_blocked else "")),
            "familia": ("Proteção Família (+18 bloqueado)", "ok",
                        "Bloqueia sites adultos (+18), golpes e vírus."),
        }
        if cat in cat_desc:
            pt, ps, pd = cat_desc[cat]
            prot = dict(state=ps, title=pt, detail=pd)
        elif ad_blocked:
            prot = dict(state="ok", title="Bloqueio de anúncios detectado",
                        detail="O DNS atual bloqueou um domínio de rastreamento no teste prático.")
        else:
            prot = dict(state="warn", title="Sem proteção extra identificada",
                        detail="Use o Modo Blindado ou Modo Família se quiser bloquear golpes, anúncios ou conteúdo +18.")

        checks = [speed, doh, hijack, prot]
        score = sum(1 for c in checks if c["state"] == "ok")
        return dict(ok=True, dns=dns_label, primary=primary, ms=ms, score=score, total=len(checks), checks=checks)

    def apply_mode(self, adapter, mode, use_v6=False):
        """Aplica um modo pronto em 1 clique: jogo, blindado ou familia."""
        modes = {
            "jogo": dict(cat="livre", enc=False, flush=True, label="Modo Jogo"),
            "blindado": dict(cat="seguranca", enc=True, flush=False, label="Modo Blindado"),
            "familia": dict(cat="familia", enc=True, flush=False, label="Modo Família"),
        }
        cfg = modes.get(mode)
        if not cfg:
            return dict(ok=False, error="Modo desconhecido.")
        if not IS_WINDOWS:
            return dict(ok=False, error="A troca de DNS só funciona no Windows.")
        if not is_admin():
            return dict(ok=False, need_admin=True)
        pool = [s for s in self._servers if s.get("trusted") and s.get("cat") == cfg["cat"]]
        if not pool:
            return dict(ok=False, error="Nenhum servidor confiável encontrado para este modo.")
        with ThreadPoolExecutor(max_workers=8) as ex:
            times = list(ex.map(lambda s: test_server(s["primary"])[0], pool))
        ok = sorted([(m, s) for m, s in zip(times, pool) if m is not None], key=lambda x: x[0])
        if not ok:
            return dict(ok=False, error="Nenhum servidor respondeu. Verifique sua internet.")
        ms, best = ok[0]
        sec = best["secondary"]
        if not sec:
            prov = lambda srv: srv["name"].split(" (")[0].split(" ")[0].lower()
            other = next((x[1] for x in ok[1:] if prov(x[1]) != prov(best)), None)
            sec = other["primary"] if other else ""
        want_enc = cfg["enc"] and doh_supported()
        self.save_setting("filter", cfg["cat"])
        if cfg["enc"]:
            self.save_setting("encrypt", want_enc)
        res = self.apply(adapter or ALL_ADAPTERS, best["name"], best["primary"], sec, bool(use_v6), want_enc)
        if res.get("ok") and cfg["flush"]:
            flush_dns()
        res.update(mode=mode, label=cfg["label"], server=best["name"], primary=best["primary"],
                   ms=ms, cat=cfg["cat"], flushed=cfg["flush"])
        return res

    def set_autopilot(self, on):
        self.save_setting("autopilot", bool(on))
        return dict(ok=True, autopilot=self._settings["autopilot"])

    def speedtest(self):
        if getattr(self, "_speed_running", False):
            return False
        self._speed_running = True

        def run():
            res = {}
            try:
                self._push("onSpeed", dict(phase="find"))
                srv = pick_speed_server()
                self._push("onSpeed", dict(phase="server", server=srv["label"]))
                self._push("onSpeed", dict(phase="ping"))
                try:
                    ping, jitter = measure_ping(
                        report=lambda ms, jit: self._push("onSpeed", dict(phase="ping", ping=ms, jitter=jit)),
                        srv=srv,
                    )
                except Exception:
                    srv = CF_SERVER
                    self._push("onSpeed", dict(phase="server", server=srv["label"]))
                    ping, jitter = measure_ping(
                        report=lambda ms, jit: self._push("onSpeed", dict(phase="ping", ping=ms, jitter=jit)),
                        srv=srv,
                    )
                res.update(ping=ping, jitter=jitter, server=srv["label"])
                self._push("onSpeed", dict(phase="ping", done=True, ping=ping, jitter=jitter))
                for kind, key, workers in (("down", "download", 4), ("up", "upload", 3)):
                    rep = lambda m, p, k=key: self._push("onSpeed", dict(phase=k, mbps=m, progress=p))
                    val = _run_transfer(kind, 8 if kind == "down" else 7, workers, rep, srv=srv)
                    if val <= 0.05 and not srv.get("is_cf"):
                        srv = CF_SERVER
                        self._push("onSpeed", dict(phase="server", server=srv["label"] + " (reserva)"))
                        val = _run_transfer(kind, 8 if kind == "down" else 7, workers, rep, srv=srv)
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
                    # marca para, ao reabrir, mostrar "Atualizado com sucesso"
                    try:
                        with open(UPDATE_FLAG, "w", encoding="utf-8") as f:
                            f.write(tag)
                    except OSError:
                        pass
                    time.sleep(1.2)
                    # instala automaticamente com barra de progresso; fecha o antigo e reabre o novo sozinho
                    clean_env_for_child()
                    ret = ctypes.windll.shell32.ShellExecuteW(
                        None, "open", dest, "/SILENT /NORESTART /SP- /CLOSEAPPLICATIONS /FORCECLOSEAPPLICATIONS",
                        None, 1)
                    if ret <= 32:
                        raise OSError("não consegui abrir o instalador")
                    time.sleep(0.5)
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
        bad_streak = 0
        last_check = 0.0
        while not getattr(api, "_quitting", False):
            try:
                update_dns()
                now = time.time()
                if (api._settings.get("autopilot") and IS_WINDOWS and is_admin()
                        and not state["busy"] and not api._testing and now - last_check >= 60):
                    last_check = now
                    cur = [x for x in current_dns(ALL_ADAPTERS) if ":" not in x]
                    if cur:
                        ms = quick_ping(cur[0])
                        if ms is None or ms > 150:
                            bad_streak += 1
                        else:
                            bad_streak = 0
                        if bad_streak >= 2:
                            bad_streak = 0
                            flt = api._settings.get("filter", "todos")
                            pool = [s for s in api._servers if s.get("trusted") and s["primary"] != cur[0] and
                                    (s.get("cat") == flt if flt != "todos" else s.get("cat") != "familia")]
                            with ThreadPoolExecutor(max_workers=6) as ex:
                                times = list(ex.map(lambda s: quick_ping(s["primary"]), pool))
                            ok = sorted([(m, s) for m, s in zip(times, pool) if m is not None], key=lambda x: x[0])
                            if ok and (ms is None or ok[0][0] < ms * 0.7):
                                best_ms, best = ok[0]
                                res = api.apply(ALL_ADAPTERS, best["name"], best["primary"],
                                                best["secondary"], False, api._settings.get("encrypt", False))
                                if res.get("ok"):
                                    motivo = "não respondeu" if ms is None else f"ficou lento ({ms:.0f} ms)"
                                    msg = f"Piloto automático: DNS anterior {motivo}. Troquei para {best['name']} ({best_ms:.0f} ms)."
                                    notify(msg)
                                    api._push("onAutoSwitch", dict(msg=msg, server=best["name"], ms=best_ms))
                                    update_dns()
                                    refresh_ui()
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
        ensure_backup(ALL_ADAPTERS)
        code, err, enc = set_dns_full(ALL_ADAPTERS, [primary, secondary], api._settings.get("encrypt", False))
        if code == 0:
            notify(f"DNS trocado para {name} ({primary}, {secondary})" + (" · criptografado" if enc else ""))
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
                flt = api._settings.get("filter", "todos")
                # em "todos" o automático não escolhe DNS de família (bloquearia sites sem a pessoa pedir)
                servers = [s for s in api._servers if s.get("trusted") and
                           (s.get("cat") == flt if flt != "todos" else s.get("cat") != "familia")]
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

    def in_background(fn):
        """Roda a ação fora do menu, assim a bandeja não fica travada esperando o PowerShell."""
        def act(icon, item):
            if can_change():
                threading.Thread(target=fn, daemon=True).start()
        return act

    def do_reset():
        ensure_backup(ALL_ADAPTERS)
        code, _, err = reset_dns(ALL_ADAPTERS)
        notify("DNS voltou para o automático." if code == 0 else "Erro: " + (err or "")[:120])
        update_dns(); refresh_ui()

    def do_restore():
        code, err, done, missing = restore_original(ALL_ADAPTERS)
        if done and code == 0:
            notify("DNS original restaurado.")
        else:
            notify("Ainda não tenho o DNS original guardado." if not done else "Erro: " + (err or "")[:120])
        update_dns(); refresh_ui()

    def do_flush():
        code, _, err = flush_dns()
        notify("Cache DNS limpo." if code == 0 else "Erro: " + (err or "")[:120])

    reset, restore, flush = in_background(do_reset), in_background(do_restore), in_background(do_flush)

    def show(icon, item):
        if api._window:
            api._window.show()
            try:
                api._window.restore()
            except Exception:
                pass
            threading.Thread(target=api._push, args=("setPaused", False), daemon=True).start()

    def run_mode_tray(mode_key):
        def act(icon, item):
            if state["busy"] or not can_change():
                return
            state["busy"] = True
            names = {"jogo": "Modo Jogo", "blindado": "Modo Blindado", "familia": "Modo Família"}
            notify(f"Ativando {names.get(mode_key, mode_key)}…")

            def run():
                try:
                    r = api.apply_mode(ALL_ADAPTERS, mode_key, False)
                    if r.get("ok"):
                        extra = " · cache limpo" if r.get("flushed") else ""
                        enc_txt = " · criptografado" if r.get("enc") else ""
                        notify(f"{r['label']}: {r['server']} ({r['ms']:.0f} ms){extra}{enc_txt}")
                    else:
                        notify("Não consegui ativar: " + (r.get("error") or "erro")[:120])
                    update_dns()
                    refresh_ui()
                finally:
                    state["busy"] = False
            threading.Thread(target=run, daemon=True).start()
        return act

    def toggle_autopilot_tray(icon, item):
        on = not api._settings.get("autopilot", False)
        api.set_autopilot(on)
        notify("Piloto automático ligado: vou vigiar seu DNS." if on else "Piloto automático desligado.")
        api._push("onAutoPilot", dict(autopilot=on))

    def servers_menu():
        return [Item(s["name"] + ("" if s.get("trusted") else "  (não verificado)"), apply_server(s))
                for s in api._servers[:30]]

    modes_menu = Menu(
        Item("Modo Jogo (máxima velocidade)", run_mode_tray("jogo")),
        Item("Modo Blindado (segurança + DoH)", run_mode_tray("blindado")),
        Item("Modo Família (bloqueia +18)", run_mode_tray("familia")),
    )

    menu = Menu(
        Item("Abrir Peregrino DNS", show, default=True),
        Item(lambda item: "DNS atual: " + state["dns"], None, enabled=False),
        Menu.SEPARATOR,
        Item("Modos rápidos", modes_menu),
        Item("Piloto automático", toggle_autopilot_tray,
             checked=lambda item: bool(api._settings.get("autopilot", False))),
        Menu.SEPARATOR,
        Item("Aplicar o mais rápido", fastest),
        Item("Trocar DNS", Menu(servers_menu)),
        Item("Restaurar DNS original", restore),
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
                        threading.Thread(target=api._push, args=("setPaused", False), daemon=True).start()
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

    def trim_memory():
        try:
            gc.collect()
            if IS_WINDOWS:
                k32 = ctypes.windll.kernel32
                k32.GetCurrentProcess.restype = ctypes.c_void_p
                k32.SetProcessWorkingSetSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
                k32.SetProcessWorkingSetSize(k32.GetCurrentProcess(), ctypes.c_size_t(-1), ctypes.c_size_t(-1))
        except Exception:
            pass

    def on_closing():
        if tray is None or api._quitting:
            return True
        window.hide()
        threading.Thread(target=api._push, args=("setPaused", True), daemon=True).start()
        threading.Thread(target=trim_memory, daemon=True).start()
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
