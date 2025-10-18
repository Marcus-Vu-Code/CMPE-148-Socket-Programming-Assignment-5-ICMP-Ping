"""
Example usage of the ping module.

This demonstrates how to use the ping function programmatically.
"""
from src.ping import ping, summarize

def main():
    host = '8.8.8.8'  # Google DNS
    print(f'Pinging {host} with 4 packets...\n')
    
    results = ping(host, count=4, timeout=2.0, interval=1.0, payload_size=56)
    
    for r in results:
        if r.rtt_ms is not None:
            print(f'Reply from {host}: bytes={r.bytes} seq={r.seq} ttl={r.ttl} time={r.rtt_ms:.3f}ms')
        else:
            print(f'Request timeout for seq={r.seq} (error: {r.error})')
    
    summary = summarize(results)
    print(f'\n--- {host} ping statistics ---')
    print(f"{summary['sent']} packets transmitted, {summary['received']} received, {summary['loss_pct']:.1f}% packet loss")
    
    if summary['rtt_stats_ms']:
        stats = summary['rtt_stats_ms']
        print(f"rtt min/avg/max/stddev = {stats['min']:.3f}/{stats['avg']:.3f}/{stats['max']:.3f}/{stats['stddev']:.3f} ms")

if __name__ == '__main__':
    main()
