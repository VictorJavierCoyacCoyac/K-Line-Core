#!/usr/bin/env bash
# Instala K-Line Core en tu usuario: compila la interfaz (si hace falta) y crea el comando `k-line-core`.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v uv >/dev/null 2>&1; then
  echo "Falta uv. Instálalo con:  sudo pacman -S uv   (o: curl -LsSf https://astral.sh/uv/install.sh | sh)"
  exit 1
fi

if [ ! -f src/k_line_core/ui_dist/index.html ]; then
  if ! command -v npm >/dev/null 2>&1; then
    echo "Para compilar la interfaz necesitas Node.js 20 o más nuevo:  sudo pacman -S nodejs npm"
    exit 1
  fi
  echo "Compilando la interfaz…"
  (cd ui && npm install --no-fund --no-audit && npm run build)
fi

echo "Instalando K-Line Core…"
uv tool install --force .
k-line-core acceso-directo || true

grupo="dialout"
[ -f /etc/arch-release ] && grupo="uucp"
if ! id -nG "$USER" | grep -qw "$grupo"; then
  echo
  echo "Falta un paso para usar el adaptador USB:"
  echo "  sudo usermod -aG $grupo $USER"
  echo "Después cierra sesión y vuelve a entrar."
fi

echo
echo "Listo. Abre K-Line Core desde el menú de aplicaciones o con:  k-line-core"
echo "Para probarlo sin el auto:  k-line-core ui --sim ventilador_falla"
