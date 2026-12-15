import json
import random

# Load VM IPs
with open("vm_ips.json") as f:
    vm_ips = json.load(f)

regions = list(vm_ips.keys())
random.shuffle(regions)

# Randomly pick 3–4 regions for proxies
num_proxies = random.choice([3, 4])
proxy_regions = regions[:num_proxies]
client_regions = regions[num_proxies:]

# Build proxy_ips.json (append :3128 for Squid port)
proxy_ips = {region: f"{vm_ips[region]}:3128" for region in proxy_regions}

# Build client_ips.json
client_ips = {region: vm_ips[region] for region in client_regions}

# Save to files
with open("proxies.json", "w") as f:
    json.dump(proxy_ips, f, indent=4)

with open("client_ips.json", "w") as f:
    json.dump(client_ips, f, indent=4)

print("Proxies:", proxy_ips)
print("Clients:", client_ips)