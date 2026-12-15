#!/bin/bash

# Usage: bash download_data_sequential.sh <experiment_id>
EXPERIMENT_ID="$1"

if [[ ! "$EXPERIMENT_ID" =~ ^[a-zA-Z0-9_-]+$ ]]; then
  echo "Usage: $0 <experiment_id>"
  exit 1
fi

umask 077
SRC_PATH="/mnt/data/$EXPERIMENT_ID"
DEST_DIR="../data/$EXPERIMENT_ID"
mkdir -p "$DEST_DIR"

echo "Loading VM IPs from vm_ips.json..."

jq -r 'to_entries[] | "\(.key) \(.value)"' vm_ips.json | while read -r name ip; do
  echo "[$name] Copying from $ip..."
  scp -o StrictHostKeyChecking=yes -r "root@$ip:$SRC_PATH/*" "$DEST_DIR"
  if [ $? -eq 0 ]; then
    echo "[$name] ✅ Success"
  else
    echo "[$name] ❌ Failed"
  fi
done

echo "✅ All transfers attempted. Files saved in $DEST_DIR"