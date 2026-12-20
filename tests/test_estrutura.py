# -*- coding: utf-8 -*-
"""Conferências da estrutura do Peregrino DNS.

Não abrem o programa, não mexem no DNS e não usam a internet: só leem arquivos.
Rodar:  python -m pytest -q tests
"""

import importlib.util
import os
import py_compile
import re
import shutil

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "src")
UI = os.path.join(SRC, "ui")
PRINCIPAL = os.path.join(SRC, "peregrino_dns.py")


def ler(*partes):
    with open(os.path.join(RAIZ, *partes), "r", encoding="utf-8") as f:
        return f.read()


def versao():
    m = re.search(r'^VERSION\s*=\s*"v(\d+)\.(\d+)"', ler("src", "peregrino_dns.py"), re.M)
    assert m, 'VERSION precisa estar no formato VERSION = "vX.Y"'
    return m.group(1), m.group(2)


# --------------------------------------------------------------------------- #
# Arquivos e código
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("rel", [
    "src/peregrino_dns.py", "src/icone.ico", "src/ui/index.html", "src/ui/estilo.css",
    "src/ui/js/app.js", "src/ui/js/ceu.js", "requirements.txt", "LICENSE", "README.md",
    "build-tools/COMPILAR.bat", "build-tools/GERAR_INSTALADOR.bat", "build-tools/instalador.iss",
    "build-tools/version_info.txt", ".github/workflows/release.yml",
])
def test_arquivo_existe(rel):
    assert os.path.isfile(os.path.join(RAIZ, rel)), f"faltando: {rel}"


def test_codigo_python_compila(tmp_path):
    py_compile.compile(PRINCIPAL, cfile=str(tmp_path / "x.pyc"), doraise=True)


def test_formato_antigo_nao_voltou():
    """O código fica só em src\\ (evita duas cópias diferentes do programa)."""
    for rel in ("peregrino_dns.py", "icone.ico", "ui"):
        assert not os.path.exists(os.path.join(RAIZ, rel)), f"{rel} deveria estar em src\\"


# --------------------------------------------------------------------------- #
# Tela: tudo o que ela carrega existe
# --------------------------------------------------------------------------- #
def referencias_da_tela():
    refs = set()
    html = ler("src", "ui", "index.html")
    refs.update(re.findall(r'(?:src|href)="([^"#:]+\.(?:css|js|png|jpg|svg|ico|mp3|webp))"', html))
    for js in ("app.js", "ceu.js"):
        txt = ler("src", "ui", "js", js)
        refs.update(re.findall(r"""['"`]((?:imagens|sons)/[^'"`$]+)['"`]""", txt))
    css = ler("src", "ui", "estilo.css")
    refs.update(u for u in re.findall(r"""url\(\s*['"]?([^'")#]+)['"]?\s*\)""", css) if ":" not in u)
    return sorted(refs)


def test_tela_tem_referencias():
    assert len(referencias_da_tela()) >= 8


@pytest.mark.parametrize("ref", referencias_da_tela())
def test_arquivo_da_tela_existe(ref):
    assert not ref.startswith(("/", "..")), f"caminho deve ficar dentro de ui\\: {ref}"
    assert os.path.isfile(os.path.join(UI, ref)), f"a tela usa {ref}, mas o arquivo não existe"


@pytest.mark.parametrize("nome", ["bandeja.png", "icone.png"])
def test_imagens_usadas_pelo_python(nome):
    assert nome in ler("src", "peregrino_dns.py")
    assert os.path.isfile(os.path.join(UI, "imagens", nome))


def test_python_acha_a_tela_ao_lado_dele():
    """base_dir() é a pasta do .py (ou do .exe); a tela e o ícone ficam ali."""
    txt = ler("src", "peregrino_dns.py")
    assert 'os.path.join(base_dir(), "ui", "index.html")' in txt
    assert 'os.path.join(base_dir(), "icone.ico")' in txt


# --------------------------------------------------------------------------- #
# Versão: todos os arquivos dizem a mesma coisa
# --------------------------------------------------------------------------- #
def test_versao_do_instalador():
    maj, minor = versao()
    assert re.search(rf'#define AppVersion "{maj}\.{minor}"', ler("build-tools", "instalador.iss"))


def test_versao_das_propriedades_do_exe():
    maj, minor = versao()
    vi = ler("build-tools", "version_info.txt")
    assert f"filevers=({maj}, {minor}, 0, 0)" in vi
    assert f"prodvers=({maj}, {minor}, 0, 0)" in vi
    assert f"u'FileVersion', u'{maj}.{minor}.0.0'" in vi
    assert f"u'ProductVersion', u'{maj}.{minor}'" in vi


def test_versao_do_readme():
    maj, minor = versao()
    readme = ler("README.md")
    versoes = re.findall(r"Versão (\d+\.\d+)", readme)
    instaladores = re.findall(r"Instalador-(\d+\.\d+)\.exe", readme)
    assert versoes and instaladores, "o README precisa citar 'Versão X.Y' e 'Instalador-X.Y.exe'"
    for achada in versoes + instaladores:
        assert achada == f"{maj}.{minor}", f"README cita {achada}, mas a versão é {maj}.{minor}"


# --------------------------------------------------------------------------- #
# Compilação: o mesmo comando do PyInstaller nos 3 lugares, com caminhos que existem
# --------------------------------------------------------------------------- #
def comando_pyinstaller(texto):
    m = re.search(r"python -m PyInstaller [^\r\n>]*?\.py\"?", texto)
    assert m, "comando do PyInstaller não encontrado"
    return m.group(0).strip()


def test_pyinstaller_igual_nos_tres_lugares():
    cmds = {
        "COMPILAR.bat": comando_pyinstaller(ler("build-tools", "COMPILAR.bat")),
        "GERAR_INSTALADOR.bat": comando_pyinstaller(ler("build-tools", "GERAR_INSTALADOR.bat")),
        "release.yml": comando_pyinstaller(ler(".github", "workflows", "release.yml")),
    }
    assert len(set(cmds.values())) == 1, f"comandos diferentes: {cmds}"


def test_pyinstaller_usa_caminhos_que_existem():
    cmd = comando_pyinstaller(ler("build-tools", "COMPILAR.bat"))
    assert '--add-data "src\\ui;ui"' in cmd           # dentro do .exe a pasta continua "ui"
    assert '--add-data "src\\icone.ico;."' in cmd
    for rel in re.findall(r'"(src\\[^";]+|build-tools\\[^";]+)', cmd):
        assert os.path.exists(os.path.join(RAIZ, rel.replace("\\", os.sep))), f"não existe: {rel}"


def test_instalador_aponta_para_arquivos_certos():
    iss = ler("build-tools", "instalador.iss")
    icone = re.search(r"^SetupIconFile=(.+)$", iss, re.M).group(1).strip()
    assert os.path.isfile(os.path.normpath(os.path.join(RAIZ, "build-tools", icone.replace("\\", os.sep))))
    assert "..\\dist\\{#AppExe}" in iss
    assert "OutputDir=..\\instalador" in iss                  # o GitHub procura em instalador\
    assert "OutputBaseFilename=Peregrino-DNS-Instalador-{#AppVersion}" in iss
    assert "instalador\\Peregrino-DNS-Instalador-" in ler(".github", "workflows", "release.yml")


def test_workflow_le_a_versao_em_src():
    yml = ler(".github", "workflows", "release.yml")
    assert 'Select-String -Path "src\\peregrino_dns.py"' in yml
    assert "instalador/*.sha256" in yml


@pytest.mark.skipif(os.environ.get("CI") == "true", reason="no GitHub as quebras de linha dependem do checkout")
@pytest.mark.parametrize("rel", ["build-tools/COMPILAR.bat", "build-tools/GERAR_INSTALADOR.bat",
                                 "Abrir (modo desenvolvedor).bat", "PUBLICAR_NO_GITHUB.bat"])
def test_bat_usa_crlf(rel):
    caminho = os.path.join(RAIZ, rel)
    if not os.path.isfile(caminho):
        pytest.skip(f"{rel} não existe aqui")
    with open(caminho, "rb") as f:
        dados = f.read()
    assert b"\n" not in dados.replace(b"\r\n", b""), f"{rel} tem quebra de linha LF (o cmd.exe pode falhar)"


# --------------------------------------------------------------------------- #
# Ferramenta de versão (só existe na pasta de desenvolvimento)
# --------------------------------------------------------------------------- #
def test_subir_versao_muda_so_a_versao(tmp_path):
    ferramenta = os.path.join(RAIZ, "build-tools", "subir_versao.py")
    if not os.path.isfile(ferramenta):
        pytest.skip("subir_versao.py fica só na pasta de desenvolvimento")
    spec = importlib.util.spec_from_file_location("subir_versao", ferramenta)
    sv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sv)

    for rel in ("src/peregrino_dns.py", "build-tools/instalador.iss", "build-tools/version_info.txt", "README.md"):
        destino = tmp_path / rel
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(os.path.join(RAIZ, rel), destino)

    atual = sv.ler_versao(str(tmp_path))
    nova = (atual[0] + 7, atual[1] + 3)               # um número que não aparece em mais nada
    sv.aplicar(nova, str(tmp_path))
    assert sv.ler_versao(str(tmp_path)) == nova

    antes = ler("src", "peregrino_dns.py").splitlines()
    depois = (tmp_path / "src" / "peregrino_dns.py").read_text(encoding="utf-8").splitlines()
    mudou = [d for a, d in zip(antes, depois) if a != d]
    assert len(antes) == len(depois)
    assert mudou and all(f"v{nova[0]}.{nova[1]}" in linha for linha in mudou)

    num = f"{nova[0]}.{nova[1]}"
    assert f'#define AppVersion "{num}"' in (tmp_path / "build-tools" / "instalador.iss").read_text(encoding="utf-8")
    vi = (tmp_path / "build-tools" / "version_info.txt").read_text(encoding="utf-8")
    assert f"filevers=({nova[0]}, {nova[1]}, 0, 0)" in vi and f"u'ProductVersion', u'{num}'" in vi
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert f"Versão {num}" in readme and f"Instalador-{num}.exe" in readme
