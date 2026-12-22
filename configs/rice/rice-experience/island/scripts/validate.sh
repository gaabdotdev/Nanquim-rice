#!/usr/bin/env bash
# Valida a RICE Island: testes unitários, carregamento QML e testes de integração.
# A integração só é executada quando a ilha está em execução.
set -uo pipefail

ISLAND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_ROOT="$(cd "$ISLAND_DIR/../.." && pwd)"
STATUS=0

run() {
    local name="$1"
    shift
    echo "== $name"
    if "$@"; then
        echo "OK $name"
    else
        echo "FALHA $name"
        STATUS=1
    fi
}

run "máquina de estados" node "$ISLAND_DIR/tests/state-machine/test_state_machine.js"
run "geometria" node "$ISLAND_DIR/tests/unit/test_geometry.js"
run "eventos" node "$ISLAND_DIR/tests/events/test_events.js"
run "coordenador de eventos" node "$ISLAND_DIR/tests/events/test_coordinator.js"
run "modelo de mídia" node "$ISLAND_DIR/tests/unit/test_media_model.js"
run "navegação e eventos da Fase 03" node "$ISLAND_DIR/tests/unit/test_navigation.js"
run "seleção de player" python3 -m unittest discover -s "$ISLAND_DIR/tests/unit" -p 'test_player_selection.py'
run "classificação de letras" python3 -m unittest discover -s "$ISLAND_DIR/tests/unit" -p 'test_lyrics_classification.py'
run "providers e ações de sistema" python3 -m unittest discover -s "$ISLAND_DIR/tests/unit" -p 'test_system_providers.py'
run "adaptadores da plataforma" python3 -m py_compile "$ISLAND_DIR"/integrations/platform/*.py
run "interface de linha de comando" python3 -m py_compile "$ISLAND_DIR/scripts/island_cli.py"
run "integração com o Core" python3 -m py_compile "$REPO_ROOT/core/rice_core/cli/platform_commands.py"

if command -v qmllint >/dev/null 2>&1 || [ -x /usr/lib/qt6/bin/qmllint ]; then
    QMLLINT="$(command -v qmllint || echo /usr/lib/qt6/bin/qmllint)"
    echo "== sintaxe QML"
    QML_STATUS=0
    while IFS= read -r file; do
        output="$("$QMLLINT" "$file" 2>&1 || true)"
        if printf '%s\n' "$output" | grep -Eiq 'syntax error|Expected token|Unexpected token'; then
            echo "$output"
            QML_STATUS=1
        fi
    done < <(find "$ISLAND_DIR" -name '*.qml' | sort)
    if [ "$QML_STATUS" -eq 0 ]; then
        echo "OK sintaxe QML"
    else
        echo "FALHA sintaxe QML"
        STATUS=1
    fi
fi

if "$REPO_ROOT/rice" island status --json 2>/dev/null | python3 -c 'import json,sys; sys.exit(0 if json.load(sys.stdin)["data"]["running"] else 1)'; then
    run "integração em execução" python3 "$ISLAND_DIR/tests/integration/test_runtime.py"
    run "integração da Fase 02" python3 "$ISLAND_DIR/tests/integration/test_phase02_runtime.py"
    run "adaptador da plataforma" python3 "$ISLAND_DIR/tests/integration/test_platform_bridge.py"
    run "integração da Fase 03" python3 "$ISLAND_DIR/tests/integration/test_phase03_runtime.py"
else
    echo "== integração em execução"
    echo "BLOCKED: a RICE Island não está em execução. Inicie com: rice island start"
fi

exit "$STATUS"
