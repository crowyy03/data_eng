#!/bin/bash
for i in 1 2 3; do
  docker exec zk$i zkServer.sh status 2>/dev/null | grep -q 'Mode: leader' && echo zk$i
done
