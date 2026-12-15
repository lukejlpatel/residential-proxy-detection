#!/bin/bash
set -eu
cd "$(dirname "$0")"
opts=(-o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10)
hosts=$(jq -er 'to_entries[] | [.key, .value] | @tsv' vm_ips.json)
while read -r name ip; do
    echo "Deploying agent on $name..."
    scp "${opts[@]}" server.py "root@$ip:/root/server.py.new"
    ssh -T "${opts[@]}" "root@$ip" 'bash -se' <<'REMOTE'
umask 077
command -v curl >/dev/null
python3 -c 'import fastapi, pandas, selenium, uvicorn'
pattern='^python3 /root/server[.]py$'
if pgrep -f "$pattern" >/dev/null; then
    pkill -f "$pattern"
    for i in {1..20}; do
        pgrep -f "$pattern" >/dev/null || break
        sleep 0.5
    done
    if pgrep -f "$pattern" >/dev/null; then
        echo "Previous agent still running" >&2
        exit 1
    fi
fi
mv /root/server.py.new /root/server.py
nohup python3 /root/server.py </dev/null >/root/out.log 2>&1 &
pid=$!
for i in {1..30}; do
    kill -0 "$pid" || break
    if curl -q --noproxy '*' -fs --max-time 2 --unix-socket "$HOME/.thesis-agent/agent.sock" http://localhost/health; then
        echo
        exit 0
    fi
    sleep 1
done
echo "Agent startup failed. Check /root/out.log" >&2
exit 1
REMOTE
done <<< "$hosts"
