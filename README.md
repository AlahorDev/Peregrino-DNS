# 🦅 Peregrino DNS

**Descubra o DNS mais rápido e troque com um clique.**
Programa para Windows, feito no Brasil.

## O que ele faz

- ⚡ **Testar DNS**: mede cada servidor em três partes (sites populares, nomes novos que ele ainda não conhece e endereços .com) e dá uma nota pela média, como os medidores profissionais. A lista se organiza ao vivo, com o mais rápido no topo.
- 🏆 **Aplicar o mais rápido**: monta sozinho a melhor dupla, com o primário mais rápido e um secundário de outra empresa.
- 👨‍👩‍👧 **Filtros de proteção**: escolha entre *Sem filtro*, *Segurança* (bloqueia vírus e golpes), *Sem anúncios* ou *Família* (bloqueia sites adultos +18). No modo Família, o primário e o secundário são os dois de família, para não deixar brecha.
- 🔒 **DNS criptografado** (Windows 11): liga o DNS por HTTPS do próprio Windows, e a operadora deixa de ver os sites que você acessa. O programa confere se o endereço criptografado responde antes de ligar.
- ↩️ **Restaurar o DNS original**: na primeira troca, o Peregrino guarda como estava a sua placa de rede, e você pode voltar exatamente para ela depois (ou para o automático da operadora).
- 🛡️ **Só DNS seguro**: Cloudflare, Google, Quad9, OpenDNS, AdGuard, CleanBrowsing, Comodo, Control D e outros serviços públicos conhecidos. Cada servidor passa por um teste que confere se ele não "inventa" respostas.
- 📶 **Teste de internet**: download, upload e ping, com o falcão como ponteiro do velocímetro.
- 🖱️ **Botão direito na lista**: aplicar, usar como primário ou secundário, testar só aquele servidor e copiar o endereço.
- 🪟 **Bandeja do Windows**: o programa fica perto do relógio, e dá para trocar de DNS sem abrir a janela.
- 🌐 IPv6, DNS personalizado e limpar o cache DNS.

## Usar

Baixe o `Peregrino DNS.exe` e abra. O Windows pede permissão de administrador, que é necessária para trocar o DNS.

Requisitos: Windows 10 ou 11, com o Microsoft Edge WebView2 (que já vem no Windows 11).

## Rodar pelo código

Precisa do Python 3.10 ou mais novo.

```bash
pip install -r requirements.txt
python src/peregrino_dns.py
```

Ou dê dois cliques em `Abrir (modo desenvolvedor).bat` na raiz do projeto.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest -q tests
```

Os testes só leem arquivos (não mexem no DNS). Mais detalhes em [docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md).

## Gerar o .exe

Dê dois cliques em `build-tools\COMPILAR.bat` (ou execute pelo terminal a partir da raiz). O executável será gerado na raiz do projeto em `dist\Peregrino DNS.exe`.

## Gerar o instalador

Dê dois cliques em `build-tools\GERAR_INSTALADOR.bat`. Ele instala as dependências, gera o `.exe` e monta o instalador usando `build-tools\instalador.iss` com o [Inno Setup](https://jrsoftware.org/isinfo.php) (que ele mesmo instala via `winget` se faltar). O instalador sai na raiz do projeto em `instalador\Peregrino-DNS-Instalador-2.9.exe`.

O instalador coloca o programa em Arquivos de Programas, cria os atalhos no Menu Iniciar e na área de trabalho, tem a opção de abrir junto com o Windows e aparece em "Adicionar ou remover programas" para desinstalar.

## Organização

```
src/peregrino_dns.py             rede, testes, troca de DNS, teste de internet e bandeja
src/icone.ico                    ícone do programa
src/ui/index.html                estrutura da tela
src/ui/estilo.css                visual
src/ui/js/ceu.js                 painel do céu com o falcão animado
src/ui/js/app.js                 lista, botões, testes e sons
src/ui/imagens/                  falcão, fundo, ícones
src/ui/sons/                     sons de aplicar, limpar cache e concluído
build-tools/COMPILAR.bat         gera apenas o .exe
build-tools/GERAR_INSTALADOR.bat gera o .exe e o instalador
build-tools/instalador.iss       script do Inno Setup
build-tools/version_info.txt     metadados de versão e autoria do .exe
.github/workflows/release.yml    no GitHub: testa, gera o .exe, o instalador e a Release
tests/                           testes automáticos
docs/                            desenvolvimento e histórico de versões
Abrir (modo desenvolvedor).bat   atalho para rodar direto pelo Python
requirements.txt                 dependências do programa
requirements-dev.txt             ferramentas de desenvolvimento (pytest)
LICENSE                          licença MIT
```

Na pasta do usuário (`%USERPROFILE%`) o programa guarda:

- `peregrino_dns_servidores.json`: os servidores que você adicionou;
- `peregrino_dns_original.json`: o DNS que a placa tinha antes da primeira troca;
- `peregrino_dns_config.json`: o filtro escolhido e se a criptografia está ligada.

## Bibliotecas usadas

O Peregrino DNS utiliza projetos de código aberto incríveis, cada um sob sua respectiva licença:

- **[pywebview](https://pywebview.flowrl.com/)** — janela nativa com Edge WebView2 (Licença **BSD-3-Clause**)
- **[pystray](https://github.com/moses-palmer/pystray)** — ícone e menu na bandeja do Windows (Licença **LGPL-3.0**)
- **[Pillow](https://python-pillow.org/)** — manipulação de imagens para o ícone da bandeja (Licença **MIT-CMU**)
- **[PyInstaller](https://pyinstaller.org/)** — empacotamento do código Python em `.exe` (Licença **GPL-2.0-or-later** com exceção de bootloader para distribuir executáveis)
- **[Inno Setup](https://jrsoftware.org/isinfo.php)** — geração do instalador para Windows (Licença própria de uso livre)

## Créditos

- **Peregrino DNS** — Versão 2.9
- Criado por **Alahor Lab**, com ajuda de ferramentas de IA.
- Feito no Brasil 🇧🇷
- Canal no YouTube: [Alahor Lab](https://youtube.com/@AlahorLab) (`youtube.com/@AlahorLab`)
- Licença: [MIT](LICENSE) — Copyright (c) 2026 Alahor Lab
