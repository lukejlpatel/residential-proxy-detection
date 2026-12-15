from ipaddress import ip_address
import json
import argparse
import random
import paramiko
import requests
import os

# Load input files
with open("gateway.json") as f:
    gateway_ip = list(json.load(f).values())[0]

with open("client_ips.json") as f:
    client_ips = list(json.load(f).values())

with open("proxies.json") as f:
    proxies = list(json.load(f).values())

# Get your public IP (to allow the operator as a client)
public_ip = str(ip_address(requests.get("https://api.ipify.org", timeout=10).text.strip()))
allowed_ips = client_ips + [public_ip]


def build_squid_conf_roundrobin(allowed_ips, proxies):
    conf = []
    # ACLs for allowed clients
    for ip in allowed_ips:
        conf.append(f"acl allowed_ips src {ip}")
    conf += [
        "http_access allow allowed_ips",
        "http_access deny all",
        "http_port 3128",
        "",
    ]
    # Parents with round-robin
    for proxy in proxies:
        host, port = proxy.split(":")
        conf.append(f"cache_peer {host} parent {port} 0 no-query round-robin")
    conf.append("never_direct allow all")
    return "\n".join(conf) + "\n"



# Helper for sticky mapping
def assign_sticky_mapping(client_ips, proxies):
    """Randomly assign each client a single proxy ensuring every proxy is used at least once if possible.
    Returns a dict {client_ip: proxy_host:port}.
    If there are more proxies than clients, raises a ValueError.
    """
    clients = list(client_ips)
    parents = list(proxies)

    if len(parents) > len(clients):
        raise ValueError(
            f"Cannot cover all proxies: {len(parents)} proxies but only {len(clients)} clients."
        )

    random.shuffle(clients)
    random.shuffle(parents)

    mapping = {}
    # ensure coverage: first, give each proxy one distinct client
    for c, p in zip(clients[:len(parents)], parents):
        mapping[c] = p
    # assign remaining clients randomly
    remaining_clients = clients[len(parents):]
    for c in remaining_clients:
        mapping[c] = random.choice(parents)

    return mapping

def build_squid_conf_sticky(allowed_ips, client_ips, proxies):
    """Map each client IP to exactly one parent proxy using a random assignment that covers all proxies if possible."""
    conf = []
    # ACLs for allowed clients
    for ip in allowed_ips:
        conf.append(f"acl allowed_ips src {ip}")
    conf += [
        "http_access allow allowed_ips",
        "http_access deny all",
        "http_port 3128",
        "",
    ]

    # Define peers (deterministic names)
    peer_names = {}
    for idx, proxy in enumerate(proxies):
        host, port = proxy.split(":")
        name = f"peer{idx}"
        conf.append(f"cache_peer {host} parent {port} 0 no-query name={name}")
        peer_names[proxy] = name

    # Build client->proxy mapping
    mapping = assign_sticky_mapping(client_ips, proxies)

    # Per-client ACLs and allows to their designated peer
    for i, cip in enumerate(client_ips):
        acl_name = f"client_{i}"
        conf.append(f"acl {acl_name} src {cip}")
        proxy = mapping[cip]
        peer_name = peer_names[proxy]
        conf.append(f"cache_peer_access {peer_name} allow {acl_name}")

    # Final deny-all per peer (AFTER allows)
    for proxy in proxies:
        conf.append(f"cache_peer_access {peer_names[proxy]} deny all")

    conf.append("never_direct allow all")

    return "\n".join(conf) + "\n", mapping


# Helper to save mapping as region codes
def save_mapping(mapping, client_ips, proxies, experiment_dir=".."):
    """Save client->proxy mapping in terms of region codes, not IPs."""
    # Load region dictionaries to reverse lookup
    with open("client_ips.json") as f:
        client_dict = json.load(f)
    with open("proxies.json") as f:
        proxy_dict = json.load(f)
    reverse_clients = {v: k for k, v in client_dict.items()}
    reverse_proxies = {v: k for k, v in proxy_dict.items()}
    region_map = {}
    for cip, proxy in mapping.items():
        c_region = reverse_clients.get(cip, cip)
        p_region = reverse_proxies.get(proxy, proxy)
        region_map[c_region] = p_region
    out_path = os.path.join(experiment_dir, "client_proxy_map.json")
    with open(out_path, "w") as f:
        json.dump(region_map, f, indent=2)
    print(f"Saved client->proxy region mapping to {out_path}")

# SSH and install squid, configure it, restart
def setup_remote_squid(host, conf_text, username="root", password=None, key_file=None):
    ssh = paramiko.SSHClient()
    ssh.load_system_host_keys()
    ssh.set_missing_host_key_policy(paramiko.RejectPolicy())
    if key_file:
        ssh.connect(host, username=username, key_filename=key_file)
    else:
        ssh.connect(host, username=username, password=password)

    commands = [
        "apt update",
        "apt install -y squid",
    ]

    for cmd in commands:
        stdin, stdout, stderr = ssh.exec_command(cmd)
        stdout.channel.recv_exit_status()

    # Push config using a heredoc to avoid quoting issues
    put_conf = (
        "cat > /etc/squid/squid.conf <<'EOF'\n" + conf_text + "EOF\n"
    )
    stdin, stdout, stderr = ssh.exec_command(put_conf)
    stdout.channel.recv_exit_status()

    # Restart squid
    stdin, stdout, stderr = ssh.exec_command("systemctl restart squid")
    stdout.channel.recv_exit_status()

    ssh.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Configure Squid gateway in round-robin or sticky mode")
    parser.add_argument("--mode", choices=["roundrobin", "sticky"], default="roundrobin",
                        help="Load-balancing mode: roundrobin (default) or sticky (per-client fixed peer)")
    args = parser.parse_args()

    if args.mode == "roundrobin":
        final_conf = build_squid_conf_roundrobin(allowed_ips, proxies)
        setup_remote_squid(gateway_ip, final_conf)
    else:
        try:
            final_conf, mapping = build_squid_conf_sticky(allowed_ips, client_ips, proxies)
            save_mapping(mapping, client_ips, proxies)
            setup_remote_squid(gateway_ip, final_conf)
        except ValueError as e:
            raise SystemExit(str(e))