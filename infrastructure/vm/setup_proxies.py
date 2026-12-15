import json
import subprocess
import requests
from ipaddress import ip_address

proxy_servers = ["ams", "blr", "fra", "lon", "nyc", "sfo", "sgp", "syd", "tor"]

# Load VM IPs from vm_ip.json
with open("vm_ips.json", "r") as f:
    vm_ips = {name: str(ip_address(ip)) for name, ip in json.load(f).items()}

# Get the current computer's public IP address
current_ip = str(ip_address(requests.get("https://api.ipify.org", timeout=10).text.strip()))

# Filter the VMs to only include those in the proxy_servers list
selected_vms = [(location, ip) for location, ip in vm_ips.items() if location in proxy_servers]

# Combine all IPs (including your current one) into one ACL line
allowed_ip_list = list(vm_ips.values())
allowed_ip_list.append(current_ip)
allowed_acl_lines = "\n".join([f"acl allowed_ips src {ip}" for ip in allowed_ip_list])

# Store Squid server details
squid_servers = {}

# SSH into each selected VM and set up Squid
for location, ip in selected_vms:
    print(f"Setting up Squid on {location} ({ip})...")
    try:
        remote_script = f"""
            apt update &&
            apt install -y squid &&
            cp /etc/squid/squid.conf /etc/squid/squid.conf.bak &&
            echo "{allowed_acl_lines}" > /etc/squid/squid.conf &&
            echo "http_access allow allowed_ips" >> /etc/squid/squid.conf &&
            echo "http_access deny all" >> /etc/squid/squid.conf &&
            echo "http_port 3128" >> /etc/squid/squid.conf &&
            systemctl restart squid
        """

        subprocess.run(
            ["ssh", "-o", "StrictHostKeyChecking=yes", f"root@{ip}", remote_script],
            check=True,
        )
        squid_servers[location] = f"{ip}:3128"
    except subprocess.CalledProcessError as e:
        print(f"Failed to set up Squid on {location} ({ip}): {e}")

# Write Squid server details to proxies.json
with open("proxies.json", "w") as f:
    json.dump(squid_servers, f, indent=4)

print("✅ Squid setup complete. Proxies saved to proxies.json.")