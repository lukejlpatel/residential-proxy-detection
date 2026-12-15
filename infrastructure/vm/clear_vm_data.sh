#!/bin/bash

if [ ! -f "vm_list.csv" ]; then
    echo "vm_list.csv not found!"
    exit 1
fi

cat vm_list.csv
read -r -p "Delete /mnt/data/* on all listed VMs? Type DELETE to proceed: " answer
[[ "$answer" == DELETE ]] || exit 1

while IFS=',' read -r hostname ip; do
    # Skip header or empty lines
    if [[ "$hostname" == "hostname" || -z "$ip" ]]; then
        continue
    fi
    ip=$(echo "$ip" | tr -d '\r\n ')
    if [ -n "$ip" ]; then
        echo "Clearing /mnt/data/ on $ip ..."
        ssh -o StrictHostKeyChecking=yes -n "root@${ip}" "rm -rf /mnt/data/*" || echo "Failed to clear data on $ip"
    fi
done < <(tail -n +2 "vm_list.csv")