from scapy.all import rdpcap, load_layer, TCP, IP
from scapy.layers.tls.all import TLSClientHello, TLSServerHello, TLSApplicationData
import pandas as pd
import argparse, json, os
from pathlib import Path
import logging

logging.getLogger("scapy.runtime").setLevel(logging.ERROR)
load_layer('tls')

HERE = Path(__file__).resolve().parent

def get_outgoing_client_hellos(packets: list, src_ip: str) -> list:
    """
    Get all TLS Client Hello packets from the pcap file.
    """
    client_hellos = {}
    for pkt in packets:
        if pkt.haslayer(IP) and pkt.haslayer(TLSClientHello) and str(pkt[IP].src) == src_ip:
            client_hello = pkt[TLSClientHello]
            for ext in client_hello.ext:
                if hasattr(ext, 'servernames') and ext.servernames:
                    sni = ext.servernames[0].servername.decode()
                    timestamp = float(pkt.time)
                    client_hellos[timestamp] = {
                        'timestamp': timestamp,
                        'src_ip': str(pkt[IP].src),
                        'dst_ip': str(pkt[IP].dst),
                        'src_port': pkt[TCP].sport,
                        'dst_port': pkt[TCP].dport,
                        'sni': sni
                    }

    client_hellos = dict(sorted(client_hellos.items()))
    return client_hellos

def get_incoming_server_hellos(packets: list, src_ip: str) -> list:
    """
    Get all TLS Server Hello packets from the pcap file.
    """
    server_hellos = {}
    for packet in packets:
        if packet.haslayer(IP) and packet.haslayer(TLSServerHello) and str(packet[IP].dst) == src_ip:
            server_hello = packet[TLSServerHello]
            timestamp = float(packet.time)
            server_hellos[timestamp] = {
                'timestamp': timestamp,
                'src_ip': str(packet[IP].src),
                'dst_ip': str(packet[IP].dst),
                'src_port': packet[TCP].sport,
                'dst_port': packet[TCP].dport,
                'version': server_hello.version
            }

    server_hellos = dict(sorted(server_hellos.items()))
    return server_hellos

def get_application_data_packets(packets: list, src_ip: str) -> list:
    """
    Get all TLS Application Data packets from the pcap file.
    """
    app_data_packets = {}
    for packet in packets:
        if packet.haslayer(IP) and packet.haslayer(TLSApplicationData):
            if str(packet[IP].dst) == src_ip:
                app_data = packet[TLSApplicationData]
                timestamp = float(packet.time)
                app_data_packets[timestamp] = {
                    'timestamp': timestamp,
                    'src_ip': str(packet[IP].src),
                    'dst_ip': str(packet[IP].dst),
                    'src_port': packet[TCP].sport,
                    'dst_port': packet[TCP].dport,
                    'data_length': len(app_data.data)
                }
    
    app_data_packets = dict(sorted(app_data_packets.items()))
    return app_data_packets

def compute_volume_ratio(packets: list, src_ip: str) -> float:
    """
    Compute size of incoming packets divided by size of outgoing packets.
    """

    incoming_size = 0
    outgoing_size = 0
    for packet in packets:
        if IP in packet:
            if packet[IP].src == src_ip:
                # Outgoing packet
                outgoing_size += len(packet)
            elif packet[IP].dst == src_ip:
                # Incoming packet
                incoming_size += len(packet)

    print(f"Incoming size: {incoming_size}, Outgoing size: {outgoing_size}")
    ratio = (incoming_size / outgoing_size) if outgoing_size > 0 else float('inf')
    print(ratio)
    return ratio

def get_common_ips(packets:list, src_ip: str) -> list:

    ip_counts = {}
    for packet in packets:
        if IP in packet:
            ip = packet[IP].src if packet[IP].src != src_ip else packet[IP].dst
            if ip not in ip_counts:
                ip_counts[ip] = 0
            ip_counts[ip] += 1

    sorted_ips = sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)
    most_common_ips = sorted_ips[:1]

    total_packets = len(packets)
    common_ips = [(ip, count, (count / total_packets) * 100) for ip, count in most_common_ips]
    print(common_ips)
    common_ips_percentages = [percentage for _, _, percentage in common_ips]
    return common_ips_percentages

def compute_rtts(packets: list, client_hellos: dict, server_hellos: dict, application_data_packets: dict) -> float:
    
    rtts = {}
    for client_timestamp, client_hello in client_hellos.items():
        server_ip = client_hello['dst_ip']
        sni = client_hello['sni']
        for server_timestamp, server_hello in server_hellos.items():
            if server_timestamp < client_timestamp:
                continue
            if server_timestamp - client_timestamp > 5:
                break
            if server_hello['src_ip'] == server_ip:
                for app_data_timestamp, app_data in application_data_packets.items():
                    if app_data_timestamp < client_timestamp:
                        continue
                    if app_data_timestamp - client_timestamp > 5:
                        break
                    if app_data['src_ip'] == server_ip:
                        rtts[client_timestamp] = {
                            'client_timestamp': client_timestamp,
                            'server_timestamp': server_timestamp,
                            'rtt': server_timestamp - client_timestamp,
                            'sni': sni,
                            'app_data_timestamp': app_data_timestamp,
                            'app_data_diff': app_data_timestamp - client_timestamp,

                        }
                        break
                break

    return rtts

def main():
    parser = argparse.ArgumentParser(description="Filter packets from pcap files.")
    parser.add_argument("--id", type=str, required=True, help="ID of the experiment to process.")
    args = parser.parse_args()
    experiment_id = args.id
    if not experiment_id or Path(experiment_id).name != experiment_id or experiment_id == "..":
        parser.error("Expected an experiment directory name")
    print(f"Processing pcap file with ID: {experiment_id}")

    experiment_dir = HERE.parent / "experiment" / "data" / experiment_id
    if not os.path.exists(experiment_dir):
        print(f"Experiment data directory {experiment_dir} does not exist.")
        exit(1)
    
    vm_ips = {}
    with open(HERE / "vm_ips.json") as f:
        vm_ips = json.load(f)

    pcap_files = {f:vm_ips[f.split("-")[0]] for f in sorted(os.listdir(experiment_dir)) if f.endswith(".pcap")}
    if not pcap_files:
        parser.error(f"No captures in {experiment_dir}")
    stats = {}
    for pcap_file, src_ip in pcap_files.items():
        print(f"Processing pcap file: {pcap_file} with source IP: {src_ip}")
        pcap_path = os.path.join(experiment_dir, pcap_file)
        packets = rdpcap(pcap_path)
        volume_ratio = compute_volume_ratio(packets, src_ip)
        common_ips = get_common_ips(packets, src_ip)
        client_hellos = get_outgoing_client_hellos(packets, src_ip)
        server_hellos = get_incoming_server_hellos(packets, src_ip)
        application_data_packets = get_application_data_packets(packets, src_ip)
        rtts = compute_rtts(packets, client_hellos, server_hellos, application_data_packets)
        deltas = [data['app_data_diff'] - data['rtt'] for data in rtts.values() if 'app_data_diff' in data]
        average_delta = sum(deltas) / len(deltas) if deltas else 0
        std_delta = (pd.Series(deltas).std() if deltas else 0)
        stats[pcap_file] = {
            'filename': pcap_file,
            'volume_ratio': volume_ratio,
            'common_ip_1': common_ips[0] if len(common_ips) > 0 else 0,
            'average_rtt': average_delta,
            'std_rtt': std_delta,
        }

    output = HERE / "data" / f"stats-{experiment_id}.csv"
    output.parent.mkdir(exist_ok=True)
    pd.DataFrame(stats.values()).to_csv(output, index=False)
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
