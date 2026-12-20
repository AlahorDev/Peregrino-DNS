# Histórico de versões

As notas de cada versão nova também aparecem no programa, quando ele reabre depois
de atualizar (`RELEASE_NOTES` no `src/peregrino_dns.py`).

## Próxima versão

- Projeto reorganizado: código em `src/`, testes automáticos em `tests/` e documentação em `docs/`.
- O GitHub passa a rodar os testes antes de gerar a Release.
- Nenhuma mudança no funcionamento do programa.

## v2.8

Novidades:
- O teste de internet busca sozinho o servidor Speedtest mais próximo da sua cidade e operadora,
  com reserva automática na Cloudflare.
- O nome do servidor escolhido aparece ao vivo na janela do teste de internet.
- Animações e consultas pausam quando o programa vai para a bandeja, liberando memória.

Correções:
- Corrigido o "Não está respondendo" ao fechar a janela para a bandeja.
- Atualizado o endereço oficial do projeto para AlahorDev/Peregrino-DNS.

## v2.3 a v2.7

Publicadas em 19/12/2026. As notas detalhadas dessas versões não foram registradas;
o histórico de mudanças de cada uma está nos commits do repositório no GitHub.
