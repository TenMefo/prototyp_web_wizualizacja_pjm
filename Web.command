#!/bin/zsh
set -e
cd -- "${0:A:h}"
url='http://127.0.0.1:5180/'
if curl -fsS --max-time 2 "${url}health" 2>/dev/null | grep -q 'migaj-repo'; then
  open "$url"
  exit 0
fi
(
  for i in {1..30}; do
    if curl -fsS --max-time 1 "${url}health" 2>/dev/null | grep -q 'migaj-repo'; then
      open "$url"
      break
    fi
    sleep 0.3
  done
) &
exec npm start
