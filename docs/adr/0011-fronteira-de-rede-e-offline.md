# ADR-0011 — Fronteira de rede e funcionamento offline

- **Status:** Aprovada (15/12/2026), incluindo o `--host` configurável. Implementação na A14. Implementada (15/12/2026): `--host`, limite de 64 KiB, cabeçalhos, recusa de POST de outra origem (acréscimo ao desenho) e recusa de depuração exposta.
- **Relacionados:** A01 P-13 e sondagem P15; `CLAUDE.md` §5; plano A03 e A14

## Contexto

O lançador faz bind em `127.0.0.1` no modo local e em `0.0.0.0` no modo `--rede`, que abre todas as interfaces (`iniciar_painel.py:55`). Não há login nem debug. Todos os assets são locais: os gráficos são em SVG próprio, sem CDN (P15 da A01).

O `CLAUDE.md` determina:

- não expor o servidor além da rede de campo;
- não ativar debug em rede;
- não confiar na rede local como fronteira segura;
- não introduzir login sem autorização;
- funcionar offline após a instalação.

No campo, o notebook se conecta à Wi-Fi criada pela ESP e pode ter outras interfaces ativas, como a rede cabeada do laboratório.

## Alternativas

1. **Manter `0.0.0.0` no `--rede`.** É simples, mas expõe o painel em todas as interfaces.
2. **Opção `--host <ip>` para ligar só na interface da rede de campo,** mantendo `--rede` (0.0.0.0) por compatibilidade e mostrando um aviso.
3. **Autenticação ou token.** Vetado sem autorização do responsável.

## Decisão proposta

Adotar a alternativa 2.

### Rede

- **Modo local:** o padrão continua `127.0.0.1`.
- **Opção nova `--host <ip>`:** faz bind só no endereço indicado.
  - O lançador lista os IPs disponíveis, com a função atual `enderecos_rede`, para ajudar a escolher.
  - O valor é validado como um IP de interface local.
- **`--rede`:** mantido com o mesmo comportamento de hoje (0.0.0.0), para não quebrar os lançadores Linux e Windows (R18). Ganha uma mensagem informando que todas as interfaces ficam expostas e recomendando `--host`.
- **Debug:** permanece desativado. `create_app` recusa `debug=True` quando o host não é de loopback.
- **Endurecimento sem login** (A14):
  - limite de tamanho do corpo das requisições (`MAX_CONTENT_LENGTH`);
  - cabeçalhos básicos (`X-Content-Type-Options`, `Content-Security-Policy` restrita a `'self'`);
  - nenhuma rota de escrita aceita GET.
- **Aviso permanente:** o modelo de ameaça (ausência de login) continua documentado no README.

### Offline

- Nenhuma dependência de rede em tempo de execução: sem CDN, sem fontes externas e sem serviços externos.
- A instalação (`pip install`) é a única etapa que precisa de internet.
- A A14 testa com a rede desativada, ou em ambiente isolado verificável. O critério é: dashboard, assets, mock e CSVs funcionando.
- Um teste automatizado varre templates e assets em busca de URLs `http(s)://` (exceto namespaces XML) e falha se encontrar alguma.

## Justificativa

- Reduz a superfície exposta sem login e sem quebrar os lançadores atuais.
- O funcionamento offline já existe e é protegido por teste.

## Consequências

- O README documenta o `--host` e recomenda seu uso em campo.
- Os scripts `.sh` e `.cmd` repassam argumentos (`"$@"` e `%*`), então o `--host` funciona sem alterá-los.

## Riscos

- **Operador escolher o IP errado.** Mitigação: o lançador mostra os IPs e testa o bind, com mensagem clara.
- **DHCP mudar o IP.** Mitigação: documentar, e a ESP como servidor DHCP da rede de campo tende a manter o endereço. Essa é uma pendência de hardware.

## Testes necessários

- `--host` inválido → erro claro.
- `debug=True` com host não loopback → recusado.
- Varredura de URLs externas em `web/`.
- `MAX_CONTENT_LENGTH` → 413.
- Teste offline na A14 (procedimento documentado).
- Lançadores atuais sem regressão (teste de fumaça).
