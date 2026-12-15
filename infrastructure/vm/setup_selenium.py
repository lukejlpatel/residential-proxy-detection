import paramiko
import os
import json

# Config
username = "root"
ssh_key_path = "~/.ssh/id_rsa"
vm_json_path = "vm_ips.json"

# Commands to run remotely
commands = """

pip3 install pandas selenium selenium-wire Django django-extensions Werkzeug scapy matplotlib pyasn scikit-learn pyyaml python-decouple fastapi uvicorn
"""

def run_commands(ip, user, key_path, cmd):
    key_path = os.path.expanduser(key_path)
    ssh = paramiko.SSHClient()
    ssh.load_system_host_keys()
    ssh.set_missing_host_key_policy(paramiko.RejectPolicy())
    print(f"\n🔌 Connecting to {ip}...")

    try:
        ssh.connect(ip, username=user, key_filename=key_path, timeout=20)
        stdin, stdout, stderr = ssh.exec_command(cmd)
        # print("📤 STDOUT:")
        # for line in stdout:
        #     print(line, end="")
        print("\n⚠️ STDERR:")
        for line in stderr:
            print(line, end="")
        print(f"\n✅ Done on {ip}")
    except Exception as e:
        print(f"❌ Failed on {ip}: {e}")
    finally:
        ssh.close()

if __name__ == "__main__":
    with open(vm_json_path, "r") as f:
        vm_data = json.load(f)

    for region, ip in vm_data.items():
        print(f"\n🚀 Setting up {region} ({ip})")
        run_commands(ip, username, ssh_key_path, commands)