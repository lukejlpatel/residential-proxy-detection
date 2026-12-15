import csv
import paramiko
import time
import os
import sys
import json
import random

# --- Configuration -----------------------------------------------------------
USERNAME = "root"  # SSH user
KEY_FILE = os.path.expanduser("~/.ssh/id_rsa")
RESET_MODE = "--reset" in sys.argv
SEED = None  # set to an int for reproducible assignment, e.g., 42

# Real-life–inspired access profiles (approximate home/last-mile conditions)
# Each profile controls delay/jitter/loss via netem and bandwidth via TBF.
TRAFFIC_PROFILES = [
    {
        "name": "fiber_good",
        "delay": "10ms", "jitter": "2ms", "loss": "0.05%",
        "rate": "100mbit", "burst": "128kbit", "latency": "50ms",
    },
    {
        "name": "cable_avg",
        "delay": "20ms", "jitter": "5ms", "loss": "0.1%",
        "rate": "30mbit", "burst": "64kbit", "latency": "50ms",
    },
    {
        "name": "dsl_ok",
        "delay": "30ms", "jitter": "8ms", "loss": "0.2%",
        "rate": "12mbit", "burst": "48kbit", "latency": "75ms",
    },
    {
        "name": "wifi_noisy",
        "delay": "35ms", "jitter": "12ms", "loss": "0.5%",
        "rate": "8mbit", "burst": "32kbit", "latency": "100ms",
    },
    {
        "name": "mobile_4g",
        "delay": "50ms", "jitter": "20ms", "loss": "0.5%",
        "rate": "15mbit", "burst": "64kbit", "latency": "120ms",
    },
    {
        "name": "mobile_3g_poor",
        "delay": "80ms", "jitter": "30ms", "loss": "1.0%",
        "rate": "2mbit", "burst": "32kbit", "latency": "200ms",
    },
]

# --- Load VM list ------------------------------------------------------------
with open('vm_list.csv') as f:
    reader = csv.DictReader(f)
    vm_list = list(reader)  # expects columns: hostname, ip

# --- Helper functions --------------------------------------------------------

def generate_commands(profile: dict):
    """
    Build tc/iptables commands for a given profile.
    We:
      - exclude SSH (tcp/22) from shaping via iptables mangle,
      - route everything else to a prio band with netem (delay/jitter/loss),
      - then apply TBF to enforce the bandwidth cap on that band.
    """
    if RESET_MODE:
        return [
            "sudo tc qdisc del dev eth0 root || true",
            "sudo iptables -t mangle -F",
        ]

    delay = profile['delay']
    jitter = profile['jitter']
    loss = profile['loss']
    rate = profile['rate']
    burst = profile['burst']
    tbf_latency = profile['latency']

    return [
        # Clean slate
        "sudo tc qdisc del dev eth0 root || true",
        "sudo iptables -t mangle -F",

        # Exempt SSH from shaping
        "sudo iptables -t mangle -A OUTPUT -p tcp --dport 22 -j RETURN",
        # Mark all remaining egress
        "sudo iptables -t mangle -A OUTPUT -j MARK --set-mark 10",

        # Priority qdisc: we'll use band 1:3 for shaped traffic
        "sudo tc qdisc add dev eth0 root handle 1: prio",

        # Apply netem on shaped band (1:3)
        f"sudo tc qdisc add dev eth0 parent 1:3 handle 30: netem delay {delay} {jitter} loss {loss}",

        # Then apply TBF under netem to cap bandwidth
        f"sudo tc qdisc add dev eth0 parent 30: handle 40: tbf rate {rate} burst {burst} latency {tbf_latency}",

        # Send marked packets to the shaped band
        "sudo tc filter add dev eth0 parent 1:0 protocol ip handle 10 fw flowid 1:3",
    ]


def apply_profile(ip: str, hostname: str, profile: dict):
    print(f"[{hostname}] Connecting to {ip}...")
    ssh = paramiko.SSHClient()
    ssh.load_system_host_keys()
    ssh.set_missing_host_key_policy(paramiko.RejectPolicy())

    try:
        ssh.connect(ip, username=USERNAME, key_filename=KEY_FILE)
        for cmd in generate_commands(profile):
            stdin, stdout, stderr = ssh.exec_command(cmd)
            stdout.channel.recv_exit_status()  # wait for command to finish
        mode = "RESET" if RESET_MODE else profile['name']
        print(f"[{hostname}] Applied: {mode} (rate={profile.get('rate', 'n/a')}, delay={profile.get('delay', 'n/a')})")
    except Exception as e:
        print(f"[{hostname}] Error: {e}")
    finally:
        ssh.close()


# --- Random assignment -------------------------------------------------------
if SEED is not None:
    random.seed(SEED)

assignments = {}  # hostname -> profile dict
profiles_pool = TRAFFIC_PROFILES.copy()

for vm in vm_list:
    hostname = vm["hostname"]
    # If we run out of unique profiles, sample with replacement
    if not profiles_pool:
        profile = random.choice(TRAFFIC_PROFILES)
    else:
        profile = profiles_pool.pop(random.randrange(len(profiles_pool)))
    assignments[hostname] = profile

# Save assignments as JSON (in the same directory as this script)
assign_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tc_assignments.json')
with open(assign_path, 'w') as jf:
    json.dump({h: p for h, p in assignments.items()}, jf, indent=2)
print(f"Saved traffic control assignments to {assign_path}")

# --- Apply to all servers ----------------------------------------------------
for vm in vm_list:
    apply_profile(vm["ip"], vm["hostname"], assignments[vm["hostname"]])
    time.sleep(1)