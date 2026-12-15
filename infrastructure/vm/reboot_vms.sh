#!/bin/bash

if [ ! -f "vm_list.csv" ]; then
    echo "vm_list.csv not found!"
    exit 1
fi

while IFS=',' read -r hostname ip; do
    # Skip header or empty lines
    if [[ "$hostname" == "hostname" || -z "$ip" ]]; then
        continue
    fi
    ip=$(echo "$ip" | tr -d '\r\n ')
    if [ -n "$ip" ]; then
        echo "Rebooting $hostname ($ip) ..."
        ssh -o StrictHostKeyChecking=yes -n "root@${ip}" "reboot" || echo "Failed to reboot $ip"
    fi
done < <(tail -n +2 "vm_list.csv")