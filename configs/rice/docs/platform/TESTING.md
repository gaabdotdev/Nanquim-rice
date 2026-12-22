# Testes da plataforma

## Execução

```bash
cd ~/Documentos/gitHub/RICE
python3 -m unittest discover -s tests -t . -v
python3 shared/contracts/generate.py --check
```

Por grupo:

```bash
python3 -m unittest discover -s tests/unit -t . -v
python3 -m unittest discover -s tests/contract -t . -v
python3 -m unittest discover -s tests/integration -t . -v
python3 -m unittest discover -s tests/security -t . -v
python3 -m unittest discover -s tests/reliability -t . -v
python3 -m unittest discover -s tests/performance -t . -v
```

## Testes da plataforma

| Arquivo | Conteúdo |
|---|---|
| `tests/unit/test_platform_application.py` | Registro, validação, permissões, confirmação, CLI e completion |
| `tests/unit/test_platform_engines.py` | Estado, eventos, jobs, SQLite, providers, workflows e observabilidade |
| `tests/contract/test_contracts.py` | Contratos, schemas, versões e respostas |
| `tests/integration/test_platform_flows.py` | Fluxos A a E, SDKs, modo simulado e falhas |
| `tests/security/test_platform_security.py` | Socket, permissões, payloads, injeção, limites e auditoria |
| `tests/reliability/test_platform_reliability.py` | Encerramento, reinício, jobs interrompidos, providers, banco corrompido e replay |
| `tests/performance/test_platform_performance.py` | Medições de desempenho |
| `tests/platform_support.py` | Ambiente isolado e inicialização dos daemons de teste |

Os testes da plataforma criam diretórios temporários para HOME e para os diretórios XDG. Os testes da v0.1 continuam na suíte.

Os testes de contrato validam os documentos com um verificador próprio de um subconjunto de JSON Schema, em `tests/platform_support.py`. O pacote `jsonschema` não está instalado.

## Cobertura

O pacote Python `coverage` não está instalado. A cobertura de instruções foi medida com o módulo `trace` da biblioteca padrão. Os resultados estão em [TEST-RESULTS.md](TEST-RESULTS.md).

## TypeScript

A verificação de tipos do SDK está descrita em [SDK.md](SDK.md).
