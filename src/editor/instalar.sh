#!/usr/bin/env bash
# Editor de Texto do Pomar OS (estilo TextEdit) no lugar do Kate, que fica instalado como reserva (fora da Colheita
# e da Dock). Idempotente.
#   /usr/local/bin/macbook-editor                       o app
#   /usr/local/share/pomar/editor/{formatos,ortografia}.py
#   /usr/local/share/applications/macbook-editor.desktop
#   /usr/local/share/applications/org.kde.kate.desktop  cópia do Kate com NoDisplay=true
# Padrão do usuário para texto simples e RTF (mimeapps.list); a Dock troca o Kate pelo Editor na mesma posição.
# O LibreOffice (já instalado pelo 40-desktop) é o motor invisível de .docx/.rtf; o hunspell-pt-br, o da ortografia.
# Uso (root): instalar.sh <usuário>        instalar.sh --remover <usuário>
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
remover=0; [ "${1:-}" = --remover ] && { remover=1; shift; }
U=${1:-${DESKTOP_USER:-}}
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
[ -n "$U" ] && UHOME=$(getent passwd "$U" | cut -d: -f6) || { echo "ERRO: informe o usuário" >&2; exit 1; }
G=$(id -gn "$U")
APPS=/usr/local/share/applications
L=$UHOME/.config/plank/dock1/launchers
MIMES="text/plain text/rtf application/rtf text/markdown text/x-log"

trocar_dock(){ local de=$1 para=$2 f
  [ -d "$L" ] || return 0
  for f in "$L"/*-"$de".dockitem; do
    [ -f "$f" ] || continue
    printf '[PlankDockItemPreferences]\nLauncher=file://%s/%s.desktop\n' "$APPS" "$para" > "${f%-"$de".dockitem}-$para.dockitem"
    chown "$U:$G" "${f%-"$de".dockitem}-$para.dockitem"; rm -f "$f"
  done; }
padrao(){ local app=$1 m; shift
  for m in "$@"; do
    runuser -u "$U" -- env HOME="$UHOME" XDG_CONFIG_HOME="$UHOME/.config" \
      kwriteconfig5 --file mimeapps.list --group 'Default Applications' --key "$m" "$app" 2>/dev/null || true
  done; }

if [ $remover = 1 ]; then
  pkill -u "$U" -f '/usr/local/bin/macbook-editor' 2>/dev/null || true
  rm -rf /usr/local/bin/macbook-editor /usr/local/share/pomar/editor "$APPS/macbook-editor.desktop" "$APPS/org.kde.kate.desktop"
  trocar_dock macbook-editor org.kde.kate
  sed -i "s|$APPS/org.kde.kate.desktop|/usr/share/applications/org.kde.kate.desktop|" "$L"/*-org.kde.kate.dockitem 2>/dev/null || true
  padrao org.kde.kate.desktop $MIMES
  echo "editor: removido (o Kate volta a ser o padrão)"; exit 0
fi

# ortografia em português (o dicionário que o LibreOffice também usa; ~1 MB)
[ -f /usr/share/hunspell/pt_BR.dic ] || \
  apt-get -o DPkg::Lock::Timeout=600 install -y --no-install-recommends hunspell-pt-br libhunspell-1.7-0 || \
  echo "editor: aviso: sem hunspell-pt-br, a verificação ortográfica fica desligada"
install -Dm755 "$AQUI/editor.py" /usr/local/bin/macbook-editor
install -Dm644 "$AQUI/formatos.py" /usr/local/share/pomar/editor/formatos.py
install -Dm644 "$AQUI/ortografia.py" /usr/local/share/pomar/editor/ortografia.py
install -Dm644 "$AQUI/macbook-editor.desktop" "$APPS/macbook-editor.desktop"
python3 -m py_compile /usr/local/bin/macbook-editor /usr/local/share/pomar/editor/formatos.py \
  /usr/local/share/pomar/editor/ortografia.py
rm -rf /usr/local/bin/__pycache__
if [ -f /usr/share/applications/org.kde.kate.desktop ]; then
  grep -v '^NoDisplay=' /usr/share/applications/org.kde.kate.desktop | sed '0,/^\[Desktop Entry\]/s//[Desktop Entry]\nNoDisplay=true/' \
    > "$APPS/org.kde.kate.desktop"
fi
trocar_dock org.kde.kate macbook-editor
update-desktop-database "$APPS" 2>/dev/null || true
padrao macbook-editor.desktop $MIMES
echo "editor: instalado para $U"
