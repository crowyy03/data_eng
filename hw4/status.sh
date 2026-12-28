#!/bin/bash
for i in 1 2 3; do
  if [ -n "$(docker ps -q -f name=^zk$i$)" ]; then
    echo "zk$i: $(docker exec zk$i zkServer.sh status 2>&1 | grep -E 'Mode|Error' | tr -d '\n')"
  else
    echo "zk$i: остановлен"
  fi
done
