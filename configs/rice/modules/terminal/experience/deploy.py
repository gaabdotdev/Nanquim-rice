#!/usr/bin/env python3
"""Deployment da experiência Deep Atlantic do módulo de terminal.

A fonte de verdade permanece em modules/terminal/. Os destinos recebem
links simbólicos para os arquivos do repositório. O Btop grava o próprio
arquivo de configuração, por isso ele é instalado como cópia gerenciada.

Uso:
  deploy.py [--dry-run]
  deploy.py --diff
  deploy.py --verify
  deploy.py --rollback
  deploy.py --uninstall
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
STATE = Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "rice" / "terminal" / "experience"
MANIFEST = STATE / "manifest.json"


def resolve_module() -> Path:
    """Localiza o módulo de terminal que contém as fontes da experiência.

    A cópia instalada em ~/.local/share/rice-terminal contém este script,
    mas não contém todas as configurações. Nesse caso, a origem é obtida
    pelo link implantado ou pelo manifesto, que apontam para o repositório.
    """
    local = Path(__file__).resolve().parents[1]
    if (local / "kitty/deep-atlantic/kitty.conf").is_file():
        return local

    deployed = CONFIG / "kitty/rice/deep-atlantic"
    if deployed.is_symlink():
        target = Path(os.readlink(deployed))
        if not target.is_absolute():
            target = deployed.parent / target
        candidate = target.resolve().parents[1]
        if (candidate / "kitty/deep-atlantic/kitty.conf").is_file():
            return candidate

    if MANIFEST.is_file():
        try:
            files = json.loads(MANIFEST.read_text()).get("files", {})
        except (OSError, ValueError):
            files = {}
        for item in files.values():
            source = Path(item.get("source", ""))
            for candidate in source.parents:
                if (candidate / "kitty/deep-atlantic/kitty.conf").is_file() and (candidate / "experience/deploy.py").is_file():
                    return candidate
    return local


MODULE = resolve_module()
BACKUPS = STATE / "backups"
ORIGINALS = STATE / "original"

BLOCK_BEGIN = "# >>> rice-deep-atlantic >>>"
BLOCK_END = "# <<< rice-deep-atlantic <<<"

# source relative to module, destination, kind
LINKS = [
    ("kitty/deep-atlantic", CONFIG / "kitty/rice/deep-atlantic", "link"),
    ("kitty/sessions/media.conf", CONFIG / "kitty/rice/sessions/media.conf", "link"),
    ("assets/deep-atlantic", CONFIG / "rice-terminal/deep-atlantic", "link"),
    ("config/starship/starship.toml", CONFIG / "starship/starship.toml", "link"),
    ("config/atuin/config.toml", CONFIG / "atuin/config.toml", "link"),
    ("config/atuin/themes/deep-atlantic.toml", CONFIG / "atuin/themes/deep-atlantic.toml", "link"),
    ("config/fzf/config", CONFIG / "fzf/config", "link"),
    ("config/mise/config.toml", CONFIG / "mise/config.toml", "link"),
    ("config/carapace/config.yaml", CONFIG / "carapace/config.yaml", "link"),
    ("config/btop/btop.conf", CONFIG / "btop/btop.conf", "copy"),
    ("config/btop/themes/deep-atlantic.theme", CONFIG / "btop/themes/deep-atlantic.theme", "link"),
    ("config/cava/config", CONFIG / "cava/config", "link"),
    ("config/fastfetch/config.jsonc", CONFIG / "fastfetch/config.jsonc", "link"),
    ("config/bat/config", CONFIG / "bat/config", "link"),
    ("config/eza/theme.yml", CONFIG / "eza/theme.yml", "link"),
    ("config/delta/deep-atlantic.gitconfig", CONFIG / "rice-terminal/git/deep-atlantic.gitconfig", "link"),
    ("config/ssh/config", CONFIG / "rice-terminal/ssh/config", "link"),
    ("config/ssh/hosts.example", CONFIG / "rice-terminal/ssh/hosts.example", "link"),
    ("shell/common/abbreviations.conf", CONFIG / "rice-terminal/abbreviations.conf", "link"),
    ("shell/fish/conf.d/zz-rice-experience.fish", CONFIG / "fish/conf.d/zz-rice-experience.fish", "link"),
    ("shell/fish/completions/rice-carapace.fish", CONFIG / "fish/completions/rice-carapace.fish", "link"),
    ("scripts/pickers/command-palette.sh", CONFIG / "rice-terminal/command-palette.sh", "link"),
    ("scripts/benchmarks/benchmark.sh", CONFIG / "rice-terminal/benchmark.sh", "link"),
]

for function in sorted((MODULE / "shell/fish/functions").glob("*.fish")):
    LINKS.append((f"shell/fish/functions/{function.name}", CONFIG / "fish/functions" / function.name, "link"))

BLOCKS = [
    (
        CONFIG / "kitty/kitty.conf",
        f"{BLOCK_BEGIN}\n# Identidade visual Deep Atlantic do módulo de terminal do RICE.\ninclude rice/deep-atlantic/kitty.conf\n{BLOCK_END}\n",
    ),
    (
        HOME / ".gitconfig",
        f"{BLOCK_BEGIN}\n[include]\n\tpath = {CONFIG / 'rice-terminal/git/deep-atlantic.gitconfig'}\n{BLOCK_END}\n",
    ),
    (
        HOME / ".ssh/config",
        f"{BLOCK_BEGIN}\nInclude {CONFIG / 'rice-terminal/ssh/config'}\n{BLOCK_END}\n",
    ),
]


def digest(path: Path) -> str:
    if path.is_symlink():
        return "link:" + hashlib.sha256(os.readlink(path).encode()).hexdigest()
    if path.is_dir():
        h = hashlib.sha256()
        for child in sorted(p for p in path.rglob("*") if p.is_file()):
            h.update(str(child.relative_to(path)).encode())
            h.update(child.read_bytes())
        return "dir:" + h.hexdigest()
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    return "missing"


def load_manifest() -> dict:
    if MANIFEST.is_file():
        return json.loads(MANIFEST.read_text())
    return {"files": {}, "blocks": {}}


def save_manifest(data: dict) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    os.chmod(STATE, 0o700)
    MANIFEST.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.chmod(MANIFEST, 0o600)


def relative_key(path: Path) -> str:
    try:
        return str(path.relative_to(HOME))
    except ValueError:
        return str(path).lstrip("/")


def save_original(path: Path) -> str:
    """Guarda o estado anterior à primeira alteração feita por este deployment."""
    key = relative_key(path)
    record = ORIGINALS / "entries.json"
    entries = json.loads(record.read_text()) if record.is_file() else {}
    if key in entries:
        return entries[key]
    target = ORIGINALS / "files" / key
    if path.exists() or path.is_symlink():
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            if target.exists() or target.is_symlink():
                target.unlink()
            os.symlink(os.readlink(path), target)
        elif path.is_dir():
            shutil.copytree(path, target, symlinks=True)
        else:
            shutil.copy2(path, target)
        state = "present"
    else:
        state = "absent"
    entries[key] = state
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n")
    return state


def backup(path: Path) -> None:
    if not (path.exists() or path.is_symlink()):
        return
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = BACKUPS / stamp / relative_key(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        os.symlink(os.readlink(path), target)
    elif path.is_dir():
        shutil.copytree(path, target, symlinks=True)
    else:
        shutil.copy2(path, target)


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def restore_original(path: Path, state: str) -> None:
    remove_path(path)
    if state != "present":
        return
    saved = ORIGINALS / "files" / relative_key(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if saved.is_symlink():
        os.symlink(os.readlink(saved), path)
    elif saved.is_dir():
        shutil.copytree(saved, path, symlinks=True)
    elif saved.exists():
        shutil.copy2(saved, path)


def expected_digest(source: Path, kind: str) -> str:
    if kind == "link":
        return "link:" + hashlib.sha256(str(source).encode()).hexdigest()
    return digest(source)


def install(dry_run: bool) -> int:
    manifest = load_manifest()
    changes = 0
    for rel, dest, kind in LINKS:
        source = MODULE / rel
        if not source.exists():
            print(f"ERRO    origem ausente: {source}")
            return 1
        key = str(dest)
        recorded = manifest["files"].get(key)
        current = digest(dest)
        wanted = expected_digest(source, kind)

        if current == wanted:
            print(f"OK      sem alteração: {dest}")
            if recorded is None and not dry_run:
                manifest["files"][key] = {"kind": kind, "source": str(source), "digest": current, "previous": "present"}
            continue

        if recorded and current != "missing" and current != recorded["digest"]:
            print(f"AVISO   preservado porque foi modificado depois da instalação: {dest}")
            continue

        if dest.exists() and dest.is_dir() and not dest.is_symlink() and kind == "link" and rel != "config/carapace":
            # Diretórios existentes só são substituídos quando a origem também é diretório
            # e o destino não contém arquivos do usuário fora do que será ligado.
            pass

        action = "substituir" if current != "missing" else "criar"
        if dry_run:
            print(f"PLANO   {action} {kind}: {dest} -> {source}")
            changes += 1
            continue

        previous = save_original(dest)
        backup(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        remove_path(dest)
        if kind == "link":
            os.symlink(source, dest)
        else:
            shutil.copy2(source, dest)
        manifest["files"][key] = {
            "kind": kind,
            "source": str(source),
            "digest": digest(dest),
            "previous": recorded["previous"] if recorded else previous,
        }
        print(f"OK      instalado: {dest}")
        changes += 1

    for path, block in BLOCKS:
        text = path.read_text() if path.is_file() else ""
        key = str(path)
        recorded = manifest["blocks"].get(key)
        if BLOCK_BEGIN in text:
            start = text.index(BLOCK_BEGIN)
            end = text.index(BLOCK_END, start) + len(BLOCK_END)
            current_block = text[start:end].rstrip("\n") + "\n"
            if current_block == block:
                print(f"OK      bloco presente: {path}")
                continue
            if recorded and hashlib.sha256(current_block.encode()).hexdigest() != recorded["digest"]:
                print(f"AVISO   bloco preservado porque foi modificado: {path}")
                continue
            new_text = text[:start] + block.rstrip("\n") + text[end:]
        else:
            new_text = text
            if new_text and not new_text.endswith("\n"):
                new_text += "\n"
            if new_text:
                new_text += "\n"
            new_text += block
        if dry_run:
            print(f"PLANO   gravar bloco Deep Atlantic em {path}")
            changes += 1
            continue
        previous = save_original(path)
        backup(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = path.stat().st_mode & 0o777 if path.exists() else (0o600 if path == HOME / ".ssh/config" else 0o644)
        path.write_text(new_text)
        os.chmod(path, mode)
        manifest["blocks"][key] = {
            "digest": hashlib.sha256(block.encode()).hexdigest(),
            "previous": recorded["previous"] if recorded else previous,
        }
        print(f"OK      bloco gravado: {path}")
        changes += 1

    control = HOME / ".ssh/rice-control"
    if not dry_run:
        control.mkdir(mode=0o700, exist_ok=True)
        os.chmod(control, 0o700)
        save_manifest(manifest)
    print(f"Alterações {'previstas' if dry_run else 'aplicadas'}: {changes}")
    return 0


def diff() -> int:
    import difflib

    differences = 0
    for rel, dest, kind in LINKS:
        source = MODULE / rel
        if kind == "link" and dest.is_symlink() and Path(os.readlink(dest)) == source:
            continue
        if kind == "copy" and dest.is_file() and source.is_file() and dest.read_bytes() == source.read_bytes():
            continue
        differences += 1
        print(f"DIFERENÇA {dest}")
        if source.is_file() and dest.is_file() and not dest.is_symlink():
            for line in difflib.unified_diff(
                dest.read_text(errors="replace").splitlines(),
                source.read_text(errors="replace").splitlines(),
                fromfile=str(dest),
                tofile=str(source),
                lineterm="",
            ):
                print(line)
        elif dest.is_symlink():
            print(f"  link atual: {os.readlink(dest)}")
            print(f"  link esperado: {source}")
        elif not dest.exists():
            print("  destino ausente")
    for path, block in BLOCKS:
        text = path.read_text() if path.is_file() else ""
        if block.strip() not in text:
            differences += 1
            print(f"DIFERENÇA bloco ausente ou diferente: {path}")
    if differences == 0:
        print("Nenhuma diferença entre o repositório e os destinos gerenciados.")
    return 0 if differences == 0 else 1


def verify() -> int:
    manifest = load_manifest()
    problems = 0
    if not manifest["files"] and not manifest["blocks"]:
        print("Nenhum arquivo da experiência Deep Atlantic está registrado.")
        return 1
    for key, item in manifest["files"].items():
        path = Path(key)
        current = digest(path)
        if current == "missing":
            print(f"AUSENTE    {path}")
            problems += 1
        elif current != item["digest"]:
            print(f"MODIFICADO {path}")
            problems += 1
        elif path.is_symlink() and not path.exists():
            print(f"QUEBRADO   {path}")
            problems += 1
        else:
            print(f"OK         {path}")
    for key, item in manifest["blocks"].items():
        path = Path(key)
        text = path.read_text() if path.is_file() else ""
        if BLOCK_BEGIN not in text or BLOCK_END not in text:
            print(f"AUSENTE    bloco em {path}")
            problems += 1
            continue
        start = text.index(BLOCK_BEGIN)
        end = text.index(BLOCK_END, start) + len(BLOCK_END)
        current = text[start:end].rstrip("\n") + "\n"
        if hashlib.sha256(current.encode()).hexdigest() != item["digest"]:
            print(f"MODIFICADO bloco em {path}")
            problems += 1
        else:
            print(f"OK         bloco em {path}")
    return 1 if problems else 0


def uninstall(dry_run: bool) -> int:
    manifest = load_manifest()
    for key, item in list(manifest["files"].items()):
        path = Path(key)
        current = digest(path)
        if current == "missing":
            print(f"OK      já ausente: {path}")
            manifest["files"].pop(key)
            continue
        if current != item["digest"]:
            print(f"AVISO   preservado porque foi modificado depois da instalação: {path}")
            continue
        if dry_run:
            action = "restaurar original" if item["previous"] == "present" else "remover"
            print(f"PLANO   {action}: {path}")
            continue
        restore_original(path, item["previous"])
        print(f"OK      {'restaurado' if item['previous'] == 'present' else 'removido'}: {path}")
        manifest["files"].pop(key)

    for key, item in list(manifest["blocks"].items()):
        path = Path(key)
        if not path.is_file():
            manifest["blocks"].pop(key)
            continue
        text = path.read_text()
        if BLOCK_BEGIN not in text:
            manifest["blocks"].pop(key)
            continue
        start = text.index(BLOCK_BEGIN)
        end = text.index(BLOCK_END, start) + len(BLOCK_END)
        current = text[start:end].rstrip("\n") + "\n"
        if hashlib.sha256(current.encode()).hexdigest() != item["digest"]:
            print(f"AVISO   bloco preservado porque foi modificado: {path}")
            continue
        if dry_run:
            print(f"PLANO   remover bloco de {path}")
            continue
        before = text[:start].rstrip("\n")
        after = text[end:].lstrip("\n")
        new_text = before + ("\n" if before else "")
        if after:
            new_text += ("\n" if before else "") + after
        if item["previous"] == "absent" and not new_text.strip():
            path.unlink()
        else:
            original = ORIGINALS / "files" / relative_key(path)
            if original.is_file() and new_text.rstrip("\n") == original.read_text().rstrip("\n"):
                new_text = original.read_text()
            path.write_text(new_text)
        print(f"OK      bloco removido: {path}")
        manifest["blocks"].pop(key)

    if not dry_run:
        save_manifest(manifest)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Deployment da experiência Deep Atlantic")
    parser.add_argument("--dry-run", action="store_true", help="mostra as alterações sem aplicá-las")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--diff", action="store_true")
    group.add_argument("--verify", action="store_true")
    group.add_argument("--rollback", action="store_true")
    group.add_argument("--uninstall", action="store_true")
    args = parser.parse_args()
    if (args.diff or args.verify) and args.dry_run:
        parser.error("--dry-run não se aplica a --diff nem a --verify")
    if args.diff:
        return diff()
    if args.verify:
        return verify()
    if args.rollback or args.uninstall:
        return uninstall(args.dry_run)
    return install(args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
