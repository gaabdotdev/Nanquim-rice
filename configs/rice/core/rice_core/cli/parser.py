"""Construção do analisador de argumentos."""

from __future__ import annotations

import argparse

from rice_core import __version__


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(__import__("sys").stderr)
        self.exit(2, f"{self.prog}: erro: {message}\n")


def extract_global(argv: list[str]) -> tuple[dict, list[str]]:
    """Aceita opções globais em qualquer posição."""
    options = {"json": False, "yes": False, "dry_run": False, "verbose": False, "timeout": 15.0}
    rest: list[str] = []
    index = 0
    literal = False
    while index < len(argv):
        arg = argv[index]
        if literal:
            rest.append(arg)
        elif arg == "--":
            literal = True
            rest.append(arg)
        elif arg == "--json":
            options["json"] = True
        elif arg in {"--yes", "-y"}:
            options["yes"] = True
        elif arg == "--dry-run":
            options["dry_run"] = True
        elif arg in {"--verbose", "-v"}:
            options["verbose"] = True
        elif arg == "--timeout":
            if index + 1 >= len(argv):
                raise ValueError("--timeout exige um valor em segundos")
            index += 1
            options["timeout"] = _timeout(argv[index])
        elif arg.startswith("--timeout="):
            options["timeout"] = _timeout(arg.split("=", 1)[1])
        else:
            rest.append(arg)
        index += 1
    return options, rest


def _timeout(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise ValueError(f"timeout inválido: {value}") from exc
    if number <= 0 or number > 3600:
        raise ValueError("timeout deve estar entre 0 e 3600 segundos")
    return number


def build_parser(modules) -> Parser:
    parser = Parser(
        prog="rice",
        description="RICE Core: administração do ambiente Debian + Hyprland pelo terminal.",
        epilog=(
            "Opções globais aceitas em qualquer posição: --json, --yes, --dry-run, --verbose, --timeout SEGUNDOS.\n\n"
            "Comandos da plataforma: daemon, api, state, jobs, workflow, observability, dev mock, "
            "operations, palette, completion bash|zsh|fish, events list, events subscribe.\n"
            "Use rice COMANDO --help para ver as opções de cada comando."
        ),
    )
    parser.add_argument("--version", action="version", version=f"rice {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMANDO")

    sub.add_parser("status", help="mostra o estado geral do RICE")

    doctor = sub.add_parser("doctor", help="diagnóstico unificado")
    doctor.add_argument("--module", help="limita o diagnóstico a um módulo")
    doctor.add_argument("--output", help="salva o relatório JSON neste arquivo")
    doctor.add_argument("--only-problems", action="store_true", help="omite itens OK na saída textual")

    for name, help_text in (("install", "instala as configurações do repositório"), ("update", "atualiza as configurações instaladas")):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("module", nargs="?", help="módulo a instalar; sem valor, todos")
        command.add_argument("--dry-run", action="store_true", help="mostra o plano sem alterar arquivos")
        command.add_argument("--replace-conflicts", action="store_true", help="substitui arquivos em conflito depois de fazer backup; exige confirmação")
        command.add_argument("--install-packages", action="store_true", help="instala pacotes obrigatórios ausentes com sudo apt-get, após confirmação")
        command.add_argument("--with-terminal", action="store_true", help="executa também o instalador do módulo de terminal")

    backup = sub.add_parser("backup", help="salva os arquivos de configuração gerenciados ou declarados")
    backup.add_argument("--label", help="identificação do backup")
    backup.add_argument("--list", action="store_true", help="lista backups")
    backup.add_argument("--verify", metavar="ID", help="verifica a integridade de um backup")

    restore = sub.add_parser("restore", help="restaura o conteúdo anterior ao deployment ou um backup específico")
    restore.add_argument("backup_id", nargs="?", help="identificador listado por rice backup --list")
    restore.add_argument("--module", help="limita a restauração a um módulo")
    restore.add_argument("--list", action="store_true")
    restore.add_argument("--dry-run", action="store_true")
    restore.add_argument("--force", action="store_true", help="restaura mesmo arquivos modificados externamente, salvando-os antes")

    modules_parser = sub.add_parser("modules", help="lista os módulos e seu estado")
    modules_parser.add_argument("modules_action", nargs="?", choices=["list", "status"], default="list")

    config = sub.add_parser("config", help="valida, compara, instala e restaura configurações")
    config_sub = config.add_subparsers(dest="config_action", required=True)
    config_sub.add_parser("validate", help="valida manifestos e a configuração do Hyprland")
    deploy = config_sub.add_parser("deploy", help="aplica as configurações")
    deploy.add_argument("module", nargs="?")
    deploy.add_argument("--dry-run", action="store_true")
    deploy.add_argument("--replace-conflicts", action="store_true")
    diff = config_sub.add_parser("diff", help="compara repositório e destinos")
    diff.add_argument("module", nargs="?")
    config_restore = config_sub.add_parser("restore", help="restaura o conteúdo anterior")
    config_restore.add_argument("module", nargs="?")
    config_restore.add_argument("--force", action="store_true")
    config_restore.set_defaults(backup_id=None, list=False)

    deployment = sub.add_parser("deployment", help="integridade e remoção controlada do deployment")
    deployment_sub = deployment.add_subparsers(dest="deployment_action", required=True)
    verify = deployment_sub.add_parser("verify", help="verifica integridade, links quebrados e alterações externas")
    verify.add_argument("module", nargs="?")
    deployment_sub.add_parser("status", help="mostra o manifesto de deployment")
    uninstall = deployment_sub.add_parser("uninstall", help="remove arquivos gerenciados e restaura os anteriores")
    uninstall.add_argument("module", nargs="?")
    uninstall.add_argument("--force", action="store_true")
    uninstall.add_argument("--dry-run", action="store_true")
    uninstall.set_defaults(backup_id=None, list=False)

    events = sub.add_parser(
        "events",
        help="consulta e acompanha eventos",
        epilog="Eventos da plataforma: rice events list [--name PREFIXO] [--since SEQUÊNCIA] [--limit N]; "
               "rice events subscribe [--name PREFIXO] [--since SEQUÊNCIA] [--duration SEGUNDOS].",
    )
    events.add_argument("events_action", nargs="?", choices=["status", "watch", "follow"])
    events.add_argument("--follow", action="store_true")
    events.add_argument("--limit", type=int, default=20)
    events.add_argument("--name", help="filtra pelo prefixo do nome do evento")
    events.add_argument("--duration", type=float, help="encerra rice events watch após este número de segundos")

    logs = sub.add_parser("logs", help="mostra o log do RICE")
    logs.add_argument("--follow", action="store_true")
    logs.add_argument("--lines", type=int, default=50)

    lock = sub.add_parser("lock", help="bloqueia a sessão")
    lock.add_argument("--dry-run", action="store_true")

    registered = set()
    for module in modules:
        entry = module.load_entrypoint()
        if entry is None or not hasattr(entry, "register"):
            continue
        try:
            entry.register(sub)
        except Exception as exc:
            module.errors.append(f"falha ao registrar comandos: {exc}")
            continue
        registered.update(module.cli_names)
    return parser
