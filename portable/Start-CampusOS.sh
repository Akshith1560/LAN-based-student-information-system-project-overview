#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
echo "CampusOS: fictional data only; use an approved isolated LAN."
printf "Start LAN server? [y/N] "
read -r answer
case "$answer" in y|Y|yes|YES) exec ./CampusOS "$@";; *) exit 0;; esac
