import argparse
import json
import subprocess
from ipaddress import ip_address
import os
import random
import shutil
from typing import Optional

failed_hosts = set()


def post_agent(ip, endpoint, payload=None):
    """Use SSH for authentication and transport. Send JSON only via stdin."""
    host = ip_address(ip)
    command = (
        'curl -q --noproxy "*" --fail --silent --show-error --max-time 45 '
        '--unix-socket "$HOME/.thesis-agent/agent.sock" '
        '-H "Content-Type: application/json" --data-binary @- '
        f'http://localhost/{endpoint}'
    )
    result = subprocess.run(
        ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
         "-o", "ConnectTimeout=10", f"root@{host}", command],
        input=json.dumps(payload or {}), text=True, stdout=subprocess.PIPE,
        timeout=60, check=True,
    )
    return json.loads(result.stdout)


# Load URLs
with open("urls.txt") as f:
    urls = [line.strip() for line in f if line.strip()]

def generate_experiment_id(type: str, traffic_control: bool = False) -> str:
    data_dir = "../data"
    os.makedirs(data_dir, exist_ok=True)
    existing = [
        int(name.split('-')[0]) for name in os.listdir(data_dir)
        if name.split('-')[0].isdigit() and os.path.isdir(os.path.join(data_dir, name))
    ]
    next_id = max(existing, default=0) + 1
    next_id = f"{str(next_id)}-{type}"
    if traffic_control:
        next_id += "-tc"

    with open("experiment_id.txt", "w") as f:
        f.write(next_id)
    return next_id

def save_client_proxy_map(experiment_id: str, mapping: dict):
    """Save {client_region: proxy_hostport} mapping under ../data/<experiment_id>/."""
    out_dir = os.path.join("../data", experiment_id)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "client_proxy_map.json")
    with open(out_path, "w") as f:
        json.dump(mapping, f, indent=2)
    print(f"Saved client→proxy mapping to {out_path}")

def assign_proxies_to_clients(client_ips_dict, proxies_dict):
    """Return a mapping {client_region: proxy_region} ensuring each proxy is used at least once
    when #clients >= #proxies. If there are more proxies than clients, some proxies will remain unused.
    """
    clients = list(client_ips_dict.items())  # [(region, ip), ...]
    proxies = list(proxies_dict.keys())    # ['region_code', ...]

    random.shuffle(clients)
    random.shuffle(proxies)

    mapping = {}
    # Cover each proxy at least once if we have enough clients
    cover_n = min(len(clients), len(proxies))
    for i in range(cover_n):
        region, _ip = clients[i]
        mapping[region] = proxies[i]

    # Assign remaining clients randomly
    remaining = clients[cover_n:]
    for region, _ip in remaining:
        mapping[region] = random.choice(proxies)

    return mapping

def run_experiment_direct(duration: Optional[int] = None):
    print("Running direct experiment...")

    # Experiment setup
    experiment_id = generate_experiment_id("direct", traffic_control=args.traffic_control)
    if args.traffic_control:
        try:
            src_tc = "tc_assignments.json"
            if os.path.exists(src_tc):
                dst_dir = os.path.join("../data", experiment_id)
                os.makedirs(dst_dir, exist_ok=True)
                shutil.copy(src_tc, os.path.join(dst_dir, "tc_assignments.json"))
                print(f"Copied {src_tc} to {dst_dir}")
            else:
                print("Warning: tc_assignments.json not found; skipping copy.")
        except Exception as e:
            print(f"Warning: could not copy tc_assignments.json: {e}")

    # Load VM IPs from vm_ips.json
    with open("vm_ips.json") as f:
        vm_ips = json.load(f)

    # Persist a direct-run mapping (no proxies)
    save_client_proxy_map(experiment_id, {name: "none" for name in vm_ips.keys()})

    # Loop over each VM and send the request
    for name, ip in vm_ips.items():
        print(f"\nLaunching Selenium and tcpdump on {name} ({ip})...")
        payload = {
            "urls": urls,
            "experiment_id": experiment_id,
            "filename": f"{name}-{experiment_id}"
        }
        if duration is not None:
            payload["duration"] = duration
        try:
            print(post_agent(ip, "run-direct", payload))
        except Exception as e:
            failed_hosts.add(ip)
            print(f"Error with {ip}: {e}")

def run_experiment_proxy(use_gateway: bool, duration: Optional[int] = None, gateway_mode: Optional[str] = None):
    print("Running proxy experiment...")

    experiment_type = "proxy"
    if use_gateway:
        if gateway_mode == "gsticky":
            experiment_type = "gsticky"
        elif gateway_mode == "groundrobin":
            experiment_type = "groundrobin"
        else:
            experiment_type = "gateway"
    experiment_id = generate_experiment_id(experiment_type, traffic_control=args.traffic_control)
    if args.traffic_control:
        try:
            src_tc = "tc_assignments.json"
            if os.path.exists(src_tc):
                dst_dir = os.path.join("../data", experiment_id)
                os.makedirs(dst_dir, exist_ok=True)
                shutil.copy(src_tc, os.path.join(dst_dir, "tc_assignments.json"))
                print(f"Copied {src_tc} to {dst_dir}")
            else:
                print("Warning: tc_assignments.json not found; skipping copy.")
        except Exception as e:
            print(f"Warning: could not copy tc_assignments.json: {e}")

    # Load IPs
    with open("client_ips.json") as f:
        client_ips = json.load(f)  # {region: ip}

    with open("proxy_ips.json") as f:
        proxy_ips = json.load(f)   # {region: ip:port}

    if use_gateway:
        with open("gateway.json") as f:
            gateways = json.load(f)
        if len(gateways) != 1:
            raise ValueError("Configure exactly one gateway in gateway.json")
        gateway_name, gateway_ip = next(iter(gateways.items()))
        gateway = f"{gateway_ip}:3128"
        # Build and persist mapping: every client uses the gateway region code
        mapping = {region: gateway_name for region in client_ips.keys()}
        if gateway_mode == "gsticky":
            # In gsticky mode, prefer the user-provided mapping file; do not write a generated one.
            try:
                src_path = "client_proxy_map.json"
                if os.path.exists(src_path):
                    dst_dir = os.path.join("../data", experiment_id)
                    os.makedirs(dst_dir, exist_ok=True)
                    shutil.copy(src_path, os.path.join(dst_dir, "client_proxy_map.json"))
                    print(f"Copied {src_path} to {dst_dir}")
                else:
                    print("Warning: client_proxy_map.json not found; no mapping copied for gsticky mode.")
            except Exception as e:
                print(f"Warning: could not copy client_proxy_map.json: {e}")
        else:
            # For gateway round-robin (or default gateway), persist a simple mapping to the gateway tag.
            save_client_proxy_map(experiment_id, mapping)
        # Launch Selenium with single gateway on client nodes
        for region, ip in client_ips.items():
            print(f"\nLaunching Selenium on {region} ({ip}) via gateway {gateway}")
            payload = {
                "proxy": gateway,
                "urls": urls,
                "experiment_id": experiment_id,
                "filename": f"{region}-{experiment_id}"
            }
            if duration is not None:
                payload["duration"] = duration
            try:
                print(post_agent(ip, "run-client", payload))
            except Exception as e:
                failed_hosts.add(ip)
                print(f"Error with {ip}: {e}")
    else:
        # Per-client sticky assignment to a specific upstream proxy region code
        assignment = assign_proxies_to_clients(client_ips, proxy_ips)  # {client_region: proxy_region}
        save_client_proxy_map(experiment_id, assignment)
        for region, ip in client_ips.items():
            proxy_region = assignment.get(region)
            upstream = proxy_ips[proxy_region]
            print(f"\nLaunching Selenium on {region} ({ip}) via assigned proxy {upstream}")
            payload = {
                "proxy": upstream,
                "urls": urls,
                "experiment_id": experiment_id,
                "filename": f"{region}-{experiment_id}"
            }
            if duration is not None:
                payload["duration"] = duration
            try:
                print(post_agent(ip, "run-client", payload))
            except Exception as e:
                failed_hosts.add(ip)
                print(f"Error with {ip}: {e}")

    # Launch tcpdump on proxy nodes (same in both modes)
    for region, proxy_ip_port in proxy_ips.items():
        ip = proxy_ip_port.split(":")[0]
        print(f"\nLaunching tcpdump on {region} ({ip})")
        payload = {
            "experiment_id": experiment_id,
            "filename": f"{region}-{experiment_id}",
            "urls": urls  # <-- Provide URL list to proxies too
        }
        if duration is not None:
            payload["duration"] = duration
        try:
            print(post_agent(ip, "run-proxy", payload))
        except Exception as e:
            failed_hosts.add(ip)
            print(f"Error with {ip}: {e}")

def terminate():
    print("Terminating all experiments...")

    # Load VM IPs
    with open("vm_ips.json") as f:
        vm_ips = json.load(f)

    # Send terminate request to each VM
    for name, ip in vm_ips.items():
        print(f"\nTerminating on {name} ({ip})...")
        try:
            print(post_agent(ip, "terminate"))
        except Exception as e:
            failed_hosts.add(ip)
            print(f"Error terminating on {ip}: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run or terminate experiments")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-d", "--direct", action="store_true", help="Run direct selenium + tcpdump experiment")
    group.add_argument("-p", "--proxy", action="store_true", help="Run proxy-based experiment with per-client assigned upstream proxies")
    group.add_argument("-gs", "--gsticky", action="store_true", help="Run via a single gateway (sticky naming: x-gsticky)")
    group.add_argument("-gr", "--groundrobin", action="store_true", help="Run via a single gateway (round-robin naming: x-groundrobin)")
    group.add_argument("-t", "--terminate", action="store_true", help="Terminate all running experiments")
    parser.add_argument("-tc", "--traffic_control", action="store_true", help="Append '-tc' to experiment id")


    parser.add_argument(
        "--duration",
        type=int,
        default=None,
        help="Optional duration in seconds; if provided, run commands auto-terminate after this many seconds."
    )

    args = parser.parse_args()

    if args.duration is not None and args.duration <= 0:
        parser.error("--duration must be positive")

    if args.direct:
        run_experiment_direct(duration=args.duration)
    elif args.gsticky:
        run_experiment_proxy(use_gateway=True, duration=args.duration, gateway_mode="gsticky")
    elif args.groundrobin:
        run_experiment_proxy(use_gateway=True, duration=args.duration, gateway_mode="groundrobin")
    elif args.proxy:
        run_experiment_proxy(use_gateway=False, duration=args.duration)
    elif args.terminate:
        terminate()

    if failed_hosts:
        raise SystemExit(f"Agent requests failed on {len(failed_hosts)} host(s)")
