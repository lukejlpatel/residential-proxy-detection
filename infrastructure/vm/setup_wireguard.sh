#!/bin/bash

VM_FILE="vm_ips.json"
SSH_USER="root"
VPN_SUBNET="10.0.0"
WG_PORT="51820"
OUTPUT_DIR="./client_peers"
mkdir -p "$OUTPUT_DIR"

index=2  # Start assigning IPs from .2

for name in $(jq -r 'keys[]' "$VM_FILE"); do
    ip=$(jq -r --arg name "$name" '.[$name]' "$VM_FILE")
    vpn_ip="${VPN_SUBNET}.${index}"
    echo ">>> Setting up WireGuard on $name ($ip) with VPN IP $vpn_ip"

    ssh -o StrictHostKeyChecking=yes "$SSH_USER@$ip" bash -s <<EOF
set -e
apt-get update -y
apt-get install -y wireguard

umask 077
wg genkey | tee /etc/wireguard/privatekey | wg pubkey > /etc/wireguard/publickey

cat > /etc/wireguard/wg0.conf <<EOL
[Interface]
Address = $vpn_ip/24
PrivateKey = \$(cat /etc/wireguard/privatekey)
DNS = 1.1.1.1

# Peer block should be added later
EOL

echo 'net.ipv4.ip_forward=1' >> /etc/sysctl.conf
sysctl -p
EOF

    echo ">>> Retrieving public key from $name"
    pubkey=$(ssh -o StrictHostKeyChecking=yes "$SSH_USER@$ip" "cat /etc/wireguard/publickey")
    
    # Save info for server-side peer config
    cat > "$OUTPUT_DIR/$name.json" <<EOP
{
  "name": "$name",
  "public_key": "$pubkey",
  "vpn_ip": "$vpn_ip",
  "real_ip": "$ip"
}
EOP

    index=$((index + 1))
    echo ">>> Done with $name"
done