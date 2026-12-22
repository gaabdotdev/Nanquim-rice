# Módulo security

Auditoria somente leitura de firewall, portas, SSH, serviços e permissões.

```bash
rice security status
rice security audit
rice security firewall
rice security ports
rice security ssh
rice security services
rice security permissions
```

O módulo não altera regras de firewall, configuração de SSH nem serviços. As mudanças sugeridas aparecem como recomendações.

O conteúdo de chaves privadas não é exibido. A identificação de uma chave privada lê apenas o cabeçalho do arquivo para classificá-lo.

A leitura das regras do nftables e de `/proc/net/ip_tables_names` exige privilégios. Sem eles, o resultado informa que a leitura está indisponível.
