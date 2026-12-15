#!/bin/bash
set -eu
cd "$(dirname "$0")"
hosts=$(jq -er 'to_entries[] | [.key, .value] | @tsv' vm_ips.json)
status=0
while read -r name ip; do
    echo "Checking $name..."
    ssh -n -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 "root@$ip" \
        'curl -q --noproxy "*" -fsS --max-time 5 --unix-socket "$HOME/.thesis-agent/agent.sock" http://localhost/health' || status=1
    echo
done <<< "$hosts"
exit "$status"
