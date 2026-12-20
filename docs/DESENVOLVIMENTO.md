# Desenvolvimento do Peregrino DNS

## Estrutura

```
src/
  peregrino_dns.py        rede, testes de DNS, troca de DNS, teste de internet, bandeja e atualização
  icone.ico               ícone do programa
  ui/                     a tela (pywebview + Edge WebView2)
    index.html            estrutura da tela
    estilo.css            visual
    js/app.js             lista, botões, testes, filtros, pódio e sons
    js/ceu.js             céu com o falcão animado
    imagens/              falcão, fundo, logo, ícones da bandeja
    sons/                 aplicar, limpar cache e concluído
build-tools/
  COMPILAR.bat            gera só o .exe (dist\Peregrino DNS.exe)
  GERAR_INSTALADOR.bat    gera o .exe e o instalador (instalador\)
  instalador.iss          receita do instalador (Inno Setup 6)
  version_info.txt        versão e autoria nas propriedades do .exe
.github/workflows/
  release.yml             no GitHub: testa, gera o .exe, o instalador e a Release
tests/
  test_estrutura.py       conferências automáticas (arquivos, caminhos, versões)
docs/                     esta documentação e o histórico de versões
```

A tela e o ícone ficam sempre **ao lado** do `peregrino_dns.py` (`base_dir()`).
Dentro do `.exe` o PyInstaller coloca `ui\` e `icone.ico` na raiz do pacote, então o
mesmo código funciona pelo Python e pelo `.exe`.

## Rodar pelo código

Precisa do Python 3.10 ou mais novo.

```
pip install -r requirements.txt
python src\peregrino_dns.py
```

Ou dê dois cliques em `Abrir (modo desenvolvedor).bat`.

## Testes

```
pip install -r requirements-dev.txt
python -m pytest -q tests
```

Os testes só leem arquivos: não abrem o programa, não mexem no DNS e não usam a internet.
Eles conferem, entre outras coisas:

- se todo arquivo que a tela usa (imagens, sons, scripts) existe;
- se a versão é a mesma no programa, no instalador, nas propriedades do `.exe` e no README;
- se o comando do PyInstaller é igual nos três lugares e aponta para arquivos que existem;
- se os arquivos `.bat` usam quebra de linha do Windows (CRLF).

O GitHub roda os testes antes de gerar uma Release (menos os que dependem da pasta de
desenvolvimento, como as quebras de linha dos `.bat` e a ferramenta de versão). Envios sem
versão nova não geram Release e, por isso, não passam pelos testes no GitHub: rode-os aqui.

## Gerar o .exe e o instalador

Rode a partir de qualquer pasta (os `.bat` vão sozinhos para a raiz do projeto):

- `build-tools\COMPILAR.bat`: gera `dist\Peregrino DNS.exe`.
- `build-tools\GERAR_INSTALADOR.bat`: gera o `.exe` e `instalador\Peregrino-DNS-Instalador-<versão>.exe`
  (instala o Inno Setup pelo `winget` se faltar).

Atenção: os dois fecham o Peregrino DNS que estiver aberto, para poder substituir o `.exe`.
Eles também instalam/atualizam as dependências e o PyInstaller com `pip` (sem versão fixa).
Os detalhes de erro ficam em `compilar_log.txt`.

O build local usa a versão gravada em `build-tools\version_info.txt` e `instalador.iss`;
o GitHub usa sempre a do `VERSION` (os testes garantem que são iguais).

Se mudar o comando do PyInstaller, mude nos três lugares (`COMPILAR.bat`,
`GERAR_INSTALADOR.bat` e `release.yml`); o teste avisa se ficarem diferentes.

## Versão

A versão fica no `VERSION` do `src/peregrino_dns.py` e é copiada para o instalador,
para as propriedades do `.exe` e para o README. Não troque à mão: quem publica
(`PUBLICAR_NO_GITHUB.bat`) sobe a versão, com confirmação, só quando o envio dá certo.

## Arquivos que o programa guarda (na pasta do usuário)

- `peregrino_dns_servidores.json`: servidores adicionados ou achados pela busca;
- `peregrino_dns_original.json`: o DNS que a placa tinha antes da primeira troca;
- `peregrino_dns_config.json`: filtro escolhido e se a criptografia está ligada.
