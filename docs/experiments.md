# Collecting new traffic

For the saved results, use the [local analysis instructions](../README.md#reproduce-the-results). The steps below provision and control live systems.

## Before deploying

The local analysis above needs no administrative privileges. Review these risks before running the collection tools.

- **Authorization and privacy.** Use only machines, proxy endpoints and traffic you have permission to study. Review the URL list before browsing. The agent captures on all interfaces, including unrelated traffic. Captures can contain payloads and identifiers. Visit logs include timestamps, URLs, hostnames and IPs. Use dedicated VMs, limit access and retention, and review derived files before sharing. Git ignore rules do not protect files copied outside Git.
- **Costs and deletion.** Cloud resources can incur charges until removed. Review the Terraform plan, account and state before applying or destroying infrastructure. Keep the state private and backed up. `infrastructure/vm/destroy_vms.sh` runs interactive Terraform destruction and removes local inventories after success. `clear_vm_data.sh` deletes the contents matched by `/mnt/data/*` across the listed machines after confirmation. Check the inventory and back up needed data first. Terminating experiments does not destroy VMs.
- **Privileges.** The supplied scripts use root SSH for software installation, Squid, WireGuard, traffic shaping, packet capture, file access and agent management. The current agent also launches Chrome with its sandbox disabled as root. A compromised page could compromise the VM. Use disposable isolated lab machines with no unrelated data, credentials or access to other systems. Disable SSH agent forwarding. Prefer a separate unprivileged sandboxed browser before using untrusted sites.
- **Network access.** Restrict SSH to the controller and Squid to intended clients using private networking or firewall rules. The Squid setup tools query api.ipify.org for the controller's public IP. Review the resulting allowlist. Keep TCP port 8000 closed.
- **SSH identity.** Verify each VM's SSH host key fingerprint through a trusted channel such as the provider console. Save the verified keys for the configured IPs in `~/.ssh/known_hosts` on the controller. Unknown or changed keys are rejected. Verify replacements independently after rebuilding a VM. Configure key-based login for batch SSH and check the key paths in the Paramiko scripts.

## Collect new data

Activate the virtual environment from the local analysis guide and install the full Python dependencies on the controller and experiment hosts as needed.

```bash
python -m pip install -r requirements.txt
```

The experiment tools also use `jq`, SSH, curl with Unix socket support on each VM, `tcpdump`, Squid, Chrome and ChromeDriver. Provisioning with `infrastructure/vm/terraform` requires Terraform and a DigitalOcean account. Start each numbered section from the repository root.

### 1. Deploy the agent from the controller

In each directory you use, copy the required `*.example.json` files to the same names without `.example` and replace the documentation addresses with your own. For example, run `cp gateway.example.json gateway.json` only if you have no existing configuration. Use one gateway per file, with an IP address and no port. Squid uses port 3128. WireGuard generates local peer files under `infrastructure/vm/client_peers/`. See `client_peer.example.json` for the format.

The agent listens only on `~/.thesis-agent/agent.sock` inside a private directory. The controller authenticates to each VM over SSH and runs curl there. There is no separate API password. Access to the agent account grants control of the experiments.

When upgrading, stop existing experiments and any old TCP agents first. Remove old firewall exceptions for port 8000. `ALLOWED_IPS` is no longer used. Deploy the agent and controller from the same revision. The deployment script uses the VM's default `python3`, so install its dependencies in that interpreter's environment.

From the controller, after preparing `vm_ips.json` and checking the target hosts, run

```bash
cd src/experiment/server
bash deploy_server.sh
bash check_servers.sh
```

For manual startup, run `python3 /root/server.py` on the VM as the agent account. Use the script entry point so the private socket configuration takes effect.

### 2. (Optional) Configure Gateway

Sticky or round-robin Squid config on the gateway VM.

```bash
cd src/experiment/server
python set_gateway_config.py --mode sticky      # or: --mode roundrobin
```

### 3. Run Experiments (from controller)

Ensure `vm_ips.json`, `client_ips.json`, `proxy_ips.json`, `gateway.json` are set in the same folder.

```bash
cd src/experiment/server
```

- Direct browsing (captures on clients):
  ```bash
  python run_experiment.py -d --duration 120
  ```
- Proxy (clients ↔ proxies directly; captures on proxies):
  ```bash
  python run_experiment.py -p --duration 120
  ```
- Gateway sticky:
  ```bash
  python run_experiment.py -gs --duration 120
  ```
- Gateway round-robin:
  ```bash
  python run_experiment.py -gr --duration 120
  ```
- Optional traffic control tagging in experiment id:
  ```bash
  python run_experiment.py -d -tc --duration 120
  ```
- Stop everything on all VMs:
  ```bash
  python run_experiment.py -t
  ```

Outputs (pcaps + visit logs) are written on each VM under `/mnt/data/<experiment_id>/`.

### 4. Extract features on the controller

Configure `src/packet_analysis/vm_ips.json` with the addresses used during capture. Repeat these commands for each experiment, replacing `1-direct` with its ID. Skip the download if the captures are already under `src/experiment/data/<experiment_id>/`.

```bash
id=1-direct
(cd src/experiment/server && bash download_data.sh "$id")
python src/packet_analysis/analyse_packets.py --id "$id"
```

Each `<region>-<experiment_id>.pcap` contributes one row to `src/packet_analysis/data/stats-<experiment_id>.csv`.

### 5. Cluster and evaluate new captures

Pass the modes you collected as positional arguments. Each requested mode needs at least one feature table. Matching is exact, so use `direct-tc proxy-tc gsticky-tc groundrobin-tc` for traffic-controlled runs. The controller's `-tc` flag tags the run. Apply the traffic profiles separately before capture.

```bash
cd src/clustering
mkdir -p ../../reproduced/new
python prepare_input.py direct proxy gsticky groundrobin --output ../../reproduced/new/aggregated.csv
python cluster.py ../../reproduced/new/aggregated.csv --output-csv ../../reproduced/new/results.csv
python evaluate.py ../../reproduced/new/results.csv --output ../../reproduced/new/evaluation.csv
```

## Notes

- The browsing list is in `src/experiment/server/urls.txt`.
- `infrastructure/vm/` contains Terraform files and helper scripts for provisioning, installing deps, and applying traffic control profiles.
- **Keep secrets out of the repo; sanitize any configs before committing.**
