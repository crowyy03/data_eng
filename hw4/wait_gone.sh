#!/bin/bash
node="$1"
closed="$2"
start=$(date -j -f %H:%M:%S "$closed" +%s)
last=""
while true; do
  list=$(./zkcli.sh -server localhost:2182 ls / 2>/dev/null | tail -1)
  now=$(date +%s)
  case "$list" in
    *"${node#/}"*) state="узел есть" ;;
    *) echo "$(date +%T) (+$((now - start)) с после закрытия окна) ls / -> $list"; echo "$(date +%T) узел $node исчез"; break ;;
  esac
  if [ "$state" != "$last" ] || [ $(( (now - start) % 15 )) -lt 3 ]; then
    echo "$(date +%T) (+$((now - start)) с после закрытия окна) ls / -> $list"
    last="$state"
  fi
  sleep 2
done
