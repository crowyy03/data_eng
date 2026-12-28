#!/bin/bash
export JAVA_HOME=/opt/homebrew/opt/openjdk@17
exec "$(dirname "$0")/client/apache-zookeeper-3.9.6-bin/bin/zkCli.sh" "$@"
