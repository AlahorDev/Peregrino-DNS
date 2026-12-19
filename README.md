# 🦅 Peregrino DNS

**Descubra o DNS mais rápido e troque com um clique.**
Programa para Windows, feito no Brasil.

## O que ele faz

- ⚡ **Testar DNS**: mede o tempo de resposta dos principais servidores DNS, e a lista se organiza ao vivo, com o mais rápido no topo.
- 🏆 **Aplicar o mais rápido**: monta sozinho a melhor dupla, com o primário mais rápido e um secundário de outra empresa.
- 🛡️ **Só DNS seguro**: Cloudflare, Google, Quad9, OpenDNS, AdGuard, CleanBrowsing, Comodo, Control D e outros serviços públicos conhecidos. Cada servidor passa por um teste que confere se ele não "inventa" respostas.
- 📶 **Teste de internet**: download, upload e ping, com o falcão como ponteiro do velocímetro.
- 🖱️ **Botão direito na lista**: aplicar, usar como primário ou secundário, testar só aquele servidor e copiar o endereço.
- 🪟 **Bandeja do Windows**: o programa fica perto do relógio, e dá para trocar de DNS sem abrir a janela.
- 🌐 IPv6, DNS personalizado, limpar o cache DNS e voltar ao automático (DHCP).

## Usar

Baixe o `Peregrino DNS.exe` e abra. O Windows pede permissão de administrador, que é necessária para trocar o DNS.

Requisitos: Windows 10 ou 11, com o Microsoft Edge WebView2 (que já vem no Windows 11).

## Rodar pelo código

Precisa do Python 3.10 ou mais novo.

```bash
pip install -r requirements.txt
python peregrino_dns.py
```

Ou dê dois cliques em `Abrir (modo desenvolvedor).bat` na raiz do projeto.

## Gerar o .exe

Na pasta `build-tools`, dê dois cliques em `build-tools\COMPILAR.bat` (ou execute pelo terminal a partir da raiz). O executável será gerado na raiz do projeto em `dist\Peregrino DNS.exe`.

## Gerar o instalador

Na pasta `build-tools`, dê dois cliques em `build-tools\GERAR_INSTALADOR.bat`. Ele instala as dependências, gera o `.exe` e monta o instalador usando `build-tools\instalador.iss` com o [Inno Setup](https://jrsoftware.org/isinfo.php) (que ele mesmo instala via `winget` se faltar). O instalador sai na raiz do projeto em `instalador\Peregrino-DNS-Instalador-2.0.exe`.

O instalador coloca o programa em Arquivos de Programas, cria os atalhos no Menu Iniciar e na área de trabalho, tem a opção de abrir junto com o Windows e aparece em "Adicionar ou remover programas" para desinstalar.

## Organização

```
peregrino_dns.py               rede, testes, troca de DNS, teste de internet e bandeja
icone.ico                      ícone do programa
Abrir (modo desenvolvedor).bat atalho para rodar direto pelo Python
requirements.txt               dependências Python
ui/index.html                  estrutura da tela
ui/estilo.css                  visual
ui/js/ceu.js                   painel do céu com o falcão animado
ui/js/app.js                   lista, botões, testes e sons
ui/imagens/                    falcão, fundo, ícones
ui/sons/                       sons de aplicar, limpar cache e concluído
build-tools/COMPILAR.bat       gera apenas o .exe
build-tools/GERAR_INSTALADOR.bat gera o .exe e o instalador
build-tools/instalador.iss     script do Inno Setup
build-tools/version_info.txt   metadados de versão e autoria do .exe
LICENSE                        licença MIT
```

A lista de servidores que você adiciona fica salva em `%USERPROFILE%\peregrino_dns_servidores.json`.

## Bibliotecas usadas

O Peregrino DNS utiliza projetos de código aberto incríveis, cada um sob sua respectiva licença:

- **[pywebview](https://pywebview.flowrl.com/)** — janela nativa com Edge WebView2 (Licença **BSD-3-Clause**)
- **[pystray](https://github.com/moses-palmer/pystray)** — ícone e menu na bandeja do Windows (Licença **LGPL-3.0**)
- **[Pillow](https://python-pillow.org/)** — manipulação de imagens para o ícone da bandeja (Licença **MIT-CMU**)
- **[PyInstaller](https://pyinstaller.org/)** — empacotamento do código Python em `.exe` (Licença **GPL-2.0-or-later** com exceção de bootloader para distribuir executáveis)
- **[Inno Setup](https://jrsoftware.org/isinfo.php)** — geração do instalador para Windows (Licença própria de uso livre)

## Créditos

- **Peregrino DNS** — Versão 2.0
- Criado por **Alahor Lab**, com ajuda de ferramentas de IA.
- Feito no Brasil 🇧🇷
- Canal no YouTube: [Alahor Lab](https://youtube.com/@AlahorLab) (`youtube.com/@AlahorLab`)
- Licença: [MIT](LICENSE) — Copyright (c) 2026 Alahor Lab
