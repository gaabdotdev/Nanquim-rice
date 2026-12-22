# Prontidão para release — RICE Platform v0.2.0

Data: 20 de dezembro de 2026.

## Decisão

**READY WITH DOCUMENTED LIMITATIONS**

A fundação da plataforma está implementada e a suíte completa terminou com `OK`. Permanecem limitações e verificações não executadas, listadas abaixo. Nenhum commit de release foi criado. HEAD permanece `4dfdba7`.

A decisão considera o ambiente em que os testes foram executados: Debian 13, Python 3.13.5, SQLite 3.46.1 e Node.js 22.15.0, com diretórios XDG isolados. Ela não afirma funcionamento em todos os ambientes.

## Critérios

| Critério | Evidência | Classificação |
|---|---|---|
| Nenhum defeito CRITICAL conhecido | Nenhum teste falhou; os defeitos encontrados durante o desenvolvimento e descritos nos documentos foram corrigidos antes da execução final | PASS |
| Nenhum defeito HIGH conhecido sem solução ou justificativa | As limitações conhecidas estão registradas neste documento e não impediram os fluxos testados | PASS |
| Contratos públicos validados | 14 testes de contrato aprovados; `generate.py --check` com código 0 | PASS |
| Fluxos principais integrados | Fluxos A, B, C, D e E aprovados, com os escopos descritos em [INTEGRATION-MATRIX.md](INTEGRATION-MATRIX.md) | PASS |
| Testes aplicáveis aprovados | 267 testes, 266 aprovados, 1 ignorado | PASS |
| Falhas externas documentadas | IPC do Hyprland indisponível no ambiente de teste; barramento do systemd de usuário indisponível no ambiente isolado | PASS |
| Recuperação demonstrada | Fluxo E restaurou o arquivo alterado; reinício após SIGKILL; banco corrompido colocado em quarentena; jobs interrompidos marcados como `FAILED` | PASS |
| Compatibilidade com a v0.1 demonstrada | Testes da v0.1 incluídos na suíte; comparação entre execução local e daemon aprovada | PASS |

## Componentes

| Componente | Classificação | Observação |
|---|---|---|
| Application Backend | PASS | 187 operações registradas e executadas pelos handlers existentes |
| Daemon | PASS | Inicialização, encerramento e reinício testados |
| systemd de usuário | NOT_TESTED | Unidades verificadas estaticamente; ativação por socket não executada; unidades não instaladas |
| API JSON-RPC | PASS | Socket Unix, versionamento e erros estruturados testados |
| State Engine | PASS | Snapshots, cache e indicação de dados desatualizados testados |
| Event Engine | PASS | Publicação, assinatura, deduplicação, replay e backpressure testados |
| Eventos reais de mídia via MPRIS | NOT_TESTED | O fluxo integrado de evento de música usou o modo simulado |
| Job Engine | PASS | Estados, progresso, cancelamento, timeout, persistência e recuperação testados |
| Capabilities | PASS | Permissões, confirmação e auditoria testadas |
| Providers | PASS | Seleção e isolamento de falha testados |
| Persistence | PASS | Migrações, integridade, backup e retenção testados |
| Observability | PASS | Logs, métricas e tracing local testados |
| Workflow Engine | PASS | Execução, dependências, falha, cancelamento e compensação testados, com as limitações abaixo |
| UI Sandbox | PASS | Fixtures, eventos simulados e isolamento testados |
| SDK Python | PASS | Exemplos e erros testados |
| SDK TypeScript | PASS | Exemplos executados e verificação de tipos com código 0 |
| CLI | PASS | Compatibilidade, ajuda, JSON e completions verificados |
| IPC do Hyprland no teste somente leitura | NOT_AVAILABLE | Teste ignorado |
| Interface gráfica | NOT_APPLICABLE | Fora do escopo |

## Limitações conhecidas

1. O timeout declarado de cada operação não limita a execução síncrona.
2. O timeout individual de uma etapa de workflow é aceito e não é aplicado.
3. `rpc.cancel` não cancela requisições síncronas. O cancelamento de operações assíncronas usa `jobs.cancel`.
4. `rice workflow execute` envia `confirmed: true` para as etapas.
5. O job de `system-audit` terminou como `SUCCEEDED` enquanto o resultado do workflow era `COMPLETED_WITH_ERRORS`, após a etapa `doctor` terminar com código 1 e `on_failure: continue`.
6. `development-start` não prepara o Mise, não cria sessão do Kitty e não inicia aplicativos. `homelab-check` não possui etapa separada de descoberta de hosts.
7. `FrameReader` está definido e não é usado pelo servidor nem pelos clientes.
8. Cinco arquivos da plataforma ficaram abaixo da referência de 80% de cobertura: `rice_core.cli.main`, `rice_core.cli.platform_commands`, `rice_core.rpc.client`, `rice_core.rpc.framing` e `rice_core.sandbox.mock`.
9. A suíte emitiu avisos `ResourceWarning` de subprocessos, pipes, arquivos de `/proc` e conexões SQLite. Os testes passaram.
10. A recusa de conexões de outro UID e a recusa de execução como root não foram exercitadas com outro UID.
11. As capacidades não isolam processos com o mesmo UID.
12. O fluxo E executou backup e restauração com `--local`.
13. O teste de comparação da restauração exclui os diretórios de estado da plataforma e do modo simulado.
14. As unidades systemd apontam para `%h/Documentos/gitHub/RICE/rice-daemon`.

## Severidade das limitações

Nenhuma limitação listada foi classificada como CRITICAL. As limitações 5 e 9 afetam a interpretação do estado e a limpeza de recursos, e permanecem documentadas para correção posterior. Elas não causaram falha na suíte.

## Uso antes de instalar unidades

O CLI inicia o daemon sob demanda. Não é necessário habilitar as unidades systemd para usar a plataforma.

```bash
./rice daemon status
./rice network status --json
./rice dev mock start
```

Para voltar à execução no processo do CLI:

```bash
RICE_BACKEND=local rice network status
```
