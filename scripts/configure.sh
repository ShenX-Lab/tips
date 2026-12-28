#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
set -C
if [[ -e .env || -L .env ]]; then
    echo 'Existing .env left unchanged.' >&2
    exit 1
fi
key=$(openssl rand -hex 32)
[[ ${#key} == 64 ]]
{
    while IFS= read -r line; do
        if [[ $line == DJANGO_SECRET_KEY= ]]; then line+=$key; fi
        printf '%s\n' "$line"
    done < .env.example
    printf 'TIPS_UID=%s\nTIPS_GID=%s\n' "$(id -u)" "$(id -g)"
} > .env
mkdir -p database data/files data/reference temp
