#!/bin/bash
set -eu
gateway=$(jq -er 'if length == 1 then .[] else error("Expected one gateway") end' "$(dirname "$0")/gateway.json")
for i in {1..10}; do
    curl -4 -x "http://$gateway:3128" https://ifconfig.me
    echo
    sleep 1
done
