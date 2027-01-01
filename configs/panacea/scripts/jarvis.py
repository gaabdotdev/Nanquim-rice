#!/usr/bin/env python3
"""Jarvis: assistente local read-only via Ollama tool calling.

Uso:
  jarvis.py "como tá o uso de CPU e vai chover hoje?"
  echo "como tá a gpu?" | jarvis.py --stdin
  jarvis.py --list-tools
  jarvis.py --dry-run sys_status
  jarvis.py --json "estado da rede"

Somente tools da ALLOWLIST fixa são executadas. Nenhum shell arbitrário,
eval ou argumento vindo do modelo é repassado aos scripts.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Allowlist fixa. script/args são relativos a BASE_DIR (configs/panacea/scripts).
# "reuses" documenta o script real do rice reutilizado direto ou pelo wrapper.
ALLOWLIST: dict[str, dict] = {
    "sys_status": {
        "script": "jarvis-tools/sys_status",
        "args": [],
        "reuses": "sysload.sh",
        "desc": "Estado do sistema: CPU %, RAM usada/total/livre em GB, load average, uptime, temperatura da CPU e uso/temperatura da GPU.",
    },
    "gpu_status": {
        "script": "jarvis-tools/gpu_status",
        "args": [],
        "reuses": "novo (sysfs DRM/hwmon; nvidia-smi fallback)",
        "desc": "Detalhes da GPU: uso %, VRAM usada/total em GB e temperatura (AMD sysfs ou NVIDIA).",
    },
    "top_procs": {
        "script": "jarvis-tools/top_procs",
        "args": [],
        "reuses": "novo (ps; nenhum script isola só o top)",
        "desc": "Top 5 processos por CPU e top 5 por RAM (nome e porcentagem).",
    },
    "weather_now": {
        "script": "jarvis-tools/weather_now",
        "args": [],
        "reuses": "weather.sh",
        "desc": "Clima agora no local padrão (Alpestre): temperatura, sensação, umidade, vento e condição.",
    },
    "weather_forecast": {
        "script": "jarvis-tools/weather_forecast",
        "args": [],
        "reuses": "weather_forecast.sh",
        "desc": "Previsão do tempo: resumo de hoje (chuva %, mín/máx) e próximas horas.",
    },
    "net_status": {
        "script": "jarvis-tools/net_status",
        "args": [],
        "reuses": "homelab.sh net + wifi.sh status",
        "desc": "Rede: interface, IP local, internet, SSH, Wi-Fi (rádio, SSID, sinal) e Tailscale.",
    },
    "homelab_status": {
        "script": "jarvis-tools/homelab_status",
        "args": [],
        "reuses": "homelab.sh hub",
        "desc": "Resumo do homelab: hostname, SSH, Docker, Ollama, serviços falhos e avisos.",
    },
    "docker_status": {
        "script": "jarvis-tools/docker_status",
        "args": [],
        "reuses": "homelab.sh docker",
        "desc": "Containers Docker: nomes e status.",
    },
    "focus_stats": {
        "script": "jarvis-tools/focus_stats",
        "args": [],
        "reuses": "focustime/get_stats.py",
        "desc": "Tempo de foco hoje: total, top apps, pico e comparação com ontem.",
    },
    "disk_usage": {
        "script": "jarvis-tools/disk_usage",
        "args": [],
        "reuses": "homelab.sh storage",
        "desc": "Uso de disco: partições principais (%, GB usados/livres), discos e saúde.",
    },
    "calendar_today": {
        "script": "calendar_api.sh",
        "args": ["today"],
        "reuses": "calendar_api.sh today",
        "desc": "Eventos da agenda de hoje.",
    },
    "calendar_summary": {
        "script": "calendar_api.sh",
        "args": ["summary"],
        "reuses": "calendar_api.sh summary",
        "desc": "Resumo da agenda: contagem de eventos/prazos/tarefas e próximo evento.",
    },
    "workspaces": {
        "script": "jarvis-tools/workspaces",
        "args": [],
        "reuses": "ws-preset list",
        "desc": "Workspaces do Hyprland: workspace ativo e presets salvos com apps.",
    },
    "monitors": {
        "script": "jarvis-tools/monitors",
        "args": [],
        "reuses": "monitors.sh list",
        "desc": "Monitores conectados: nome, resolução, taxa, posição, escala e workspace ativo.",
    },
    "audio_streams": {
        "script": "audio_streams.sh",
        "args": ["list"],
        "reuses": "audio_streams.sh list",
        "desc": "Streams de áudio ativos por app: nome, volume e mudo.",
    },
}

TOOL_TIMEOUT_S = 5.0
CHAT_TIMEOUT_S = float(os.environ.get("JARVIS_TIMEOUT", "120"))
MAX_TOOL_ROUNDS = 4

SYSTEM_PROMPT = (
    "Você é o Jarvis, assistente local do PC (Linux/Hyprland/Panacea). "
    "Responda em português do Brasil, curto, objetivo e direto. "
    "Use as ferramentas fornecidas sempre que a pergunta depender de dados reais "
    "(sistema, clima, rede, homelab, foco, disco, agenda, workspaces, monitores, áudio). "
    "Você não tem shell nem acesso livre: só pode usar as ferramentas fornecidas. "
    "Nunca invente números. Se uma ferramenta retornar available=false ou erro, diga que está indisponível. "
    "Combine ferramentas quando a pergunta pedir coisas diferentes."
)


def build_tools_schema() -> list[dict]:
    schema = []
    for name, entry in ALLOWLIST.items():
        schema.append({
            "type": "function",
            "function": {
                "name": name,
                "description": entry["desc"],
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": [],
                },
            },
        })
    return schema


def _command_for(path: Path, args: list[str]) -> list[str]:
    try:
        first = path.open("rb").readline(128).decode("utf-8", "replace")
    except Exception:
        first = ""
    if "python" in first:
        return [sys.executable, str(path), *args]
    if "bash" in first or first.strip().endswith("/sh"):
        return ["bash", str(path), *args]
    return [str(path), *args]


def execute_tool(name: str) -> dict:
    """Executa uma tool da allowlist fixa e retorna dict com ok/result/error."""
    if not isinstance(name, str) or name not in ALLOWLIST:
        return {"ok": False, "error": "tool_not_allowed", "name": name}
    entry = ALLOWLIST[name]
    path = BASE_DIR / entry["script"]
    if not path.is_file():
        return {"ok": False, "error": "tool_missing", "name": name}
    cmd = _command_for(path, list(entry["args"]))
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=TOOL_TIMEOUT_S,
            cwd=str(BASE_DIR),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "name": name}
    except Exception as e:
        return {"ok": False, "error": type(e).__name__, "name": name}
    if proc.returncode != 0:
        return {"ok": False, "error": f"exit_{proc.returncode}", "name": name}
    out = proc.stdout.strip()
    try:
        return {"ok": True, "name": name, "result": json.loads(out)}
    except Exception:
        return {"ok": False, "error": "invalid_json", "name": name, "raw": out[:200]}


def chat(host: str, model: str, messages: list[dict], tools: list[dict]) -> dict:
    url = host.rstrip("/") + "/api/chat"
    body = json.dumps({
        "model": model,
        "messages": messages,
        "tools": tools,
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=CHAT_TIMEOUT_S) as r:
        return json.load(r)


def run_chat(host: str, model: str, question: str, want_json: bool) -> int:
    tools = build_tools_schema()
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    tools_called: list[str] = []
    tool_results: dict[str, dict] = {}
    answer = ""

    for _ in range(MAX_TOOL_ROUNDS):
        try:
            resp = chat(host, model, messages, tools)
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode(errors="replace")[:200]
            except Exception:
                pass
            print(f"Erro Ollama HTTP {e.code}: {detail}", file=sys.stderr)
            return 3
        except urllib.error.URLError as e:
            if isinstance(e.reason, (TimeoutError, socket.timeout)):
                print(f"Timeout do Ollama após {CHAT_TIMEOUT_S:.0f}s", file=sys.stderr)
                return 4
            print(f"Ollama offline/inacessível em {host}: {e.reason}", file=sys.stderr)
            return 2
        except (TimeoutError, socket.timeout):
            print(f"Timeout do Ollama após {CHAT_TIMEOUT_S:.0f}s", file=sys.stderr)
            return 4
        except Exception as e:
            print(f"Erro ao falar com Ollama: {type(e).__name__}: {e}", file=sys.stderr)
            return 4

        msg = resp.get("message") or {}
        calls = msg.get("tool_calls") or []
        if not calls:
            answer = (msg.get("content") or "").strip()
            break

        messages.append(msg)
        for call in calls:
            fn = call.get("function") or {}
            name = fn.get("name", "")
            # Argumentos do modelo são ignorados: nenhuma tool aceita parâmetros
            # livres e a allowlist é fixa.
            res = execute_tool(name)
            tools_called.append(name)
            tool_results[name] = res
            payload = (
                res.get("result")
                if res.get("ok")
                else {"error": res.get("error")}
            )
            content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            messages.append({
                "role": "tool",
                "name": name,
                "tool_name": name,
                "content": content,
            })
    else:
        answer = "(limite de rodadas de ferramentas atingido)"

    if want_json:
        print(json.dumps({
            "answer": answer,
            "tools_called": tools_called,
            "tool_results": tool_results,
        }, ensure_ascii=False, separators=(",", ":")))
    else:
        print(answer)
    return 0


def print_tools(want_json: bool) -> int:
    items = []
    for name, entry in ALLOWLIST.items():
        items.append({
            "name": name,
            "script": str(BASE_DIR / entry["script"]),
            "args": entry["args"],
            "reuses": entry["reuses"],
            "description": entry["desc"],
        })
    if want_json:
        print(json.dumps(items, ensure_ascii=False, separators=(",", ":")))
        return 0
    for it in items:
        argv = " ".join([it["script"], *it["args"]])
        print(f"{it['name']:<18} {argv}")
        print(f"{'':<18} reuses: {it['reuses']}")
    return 0


def run_dry(tool_name: str, want_json: bool) -> int:
    if tool_name == "__all__":
        results = {}
        ok = True
        for name in ALLOWLIST:
            res = execute_tool(name)
            results[name] = res
            if not res.get("ok"):
                ok = False
        if want_json:
            print(json.dumps(results, ensure_ascii=False, separators=(",", ":")))
        else:
            for name, res in results.items():
                if res.get("ok"):
                    print(f"[{name}] {json.dumps(res['result'], ensure_ascii=False, separators=(',', ':'))}")
                else:
                    print(f"[{name}] ERRO {res.get('error')}")
        return 0 if ok else 1

    if tool_name not in ALLOWLIST:
        print(f"Tool não está na allowlist: {tool_name}", file=sys.stderr)
        return 2
    res = execute_tool(tool_name)
    if want_json:
        print(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    elif res.get("ok"):
        print(json.dumps(res["result"], ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps({"error": res.get("error"), "name": tool_name}, separators=(",", ":")))
    return 0 if res.get("ok") else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Jarvis local (Ollama tool calling read-only)")
    ap.add_argument("question", nargs="?", help="pergunta")
    ap.add_argument("--stdin", action="store_true", help="lê a pergunta do stdin")
    ap.add_argument("--host", default=os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434")
    ap.add_argument("--model", default=os.environ.get("JARVIS_MODEL") or "qwen3:8b")
    ap.add_argument("--json", action="store_true", help="saída JSON com tools chamadas e dados brutos")
    ap.add_argument("--list-tools", action="store_true", help="exibe allowlist e script real de cada tool")
    ap.add_argument(
        "--dry-run",
        nargs="?",
        const="__all__",
        metavar="TOOL",
        help="executa a tool registrada sem chamar o Ollama",
    )
    args = ap.parse_args()

    if args.list_tools:
        return print_tools(args.json)

    if args.dry_run is not None:
        return run_dry(args.dry_run, args.json)

    host = args.host if args.host.startswith(("http://", "https://")) else "http://" + args.host
    host = host.rstrip("/")

    if args.stdin:
        args.question = sys.stdin.read().strip()
    if not args.question:
        ap.error("informe a pergunta via argumento ou --stdin")
    return run_chat(host, args.model, args.question, args.json)


if __name__ == "__main__":
    sys.exit(main())
