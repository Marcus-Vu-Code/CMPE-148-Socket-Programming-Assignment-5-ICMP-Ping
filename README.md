# ICMP Ping (Python)

A minimal ICMP ping client in Python for CMPE-148 Assignment 5. Sends ICMP Echo Requests and reports replies with RTT, TTL, packet loss, and summary statistics (min/avg/max/stddev). Works on Windows and Linux/macOS with appropriate permissions.

## Features
- **Raw socket ICMP ping** with RFC 1071 checksum and timestamp payload
- **Windows fallback** using Iphlpapi `IcmpSendEcho` API (no admin required)
- **Per-ping output**: bytes, sequence number, TTL, round-trip time
- **Summary statistics**: packets sent/received/loss percentage and RTT min/avg/max/stddev
- **Configurable**: count, timeout, interval, payload size via command-line args

## Requirements
- Python 3.11+
- **Permissions**:
  - **Windows**: Raw sockets require Administrator privileges. Without admin, the code automatically uses `IcmpSendEcho` API.
  - **Linux/macOS**: Raw sockets require root (use `sudo`).

## Quick start

### Command-line usage

Ping a host 4 times with 1-second interval and 1-second timeout:

```powershell
python -m src.ping example.com
```

With custom options:

```powershell
python -m src.ping 8.8.8.8 -c 10 -i 0.5 -W 2 -s 64
```

**Options:**
- `-c COUNT`: Number of pings (default: 4)
- `-W TIMEOUT`: Timeout per ping in seconds (default: 1.0)
- `-i INTERVAL`: Interval between pings in seconds (default: 1.0)
- `-s SIZE`: ICMP payload size in bytes (default: 56)

### Programmatic usage

```python
from src.ping import ping, summarize

results = ping('8.8.8.8', count=4, timeout=2.0)
for r in results:
    if r.rtt_ms is not None:
        print(f'Reply: seq={r.seq} ttl={r.ttl} time={r.rtt_ms:.3f}ms')

summary = summarize(results)
print(f"Packet loss: {summary['loss_pct']:.1f}%")
```

See `example.py` for a complete programmatic usage example.

## Project layout
```
├── src/
│   ├── __init__.py
│   └── ping.py          # Main implementation (raw socket + Windows API)
├── tests/
│   └── test_ping.py     # Unit tests (checksum, packet parsing)
├── example.py           # Programmatic usage example
└── README.md
```

## Run tests

Run all unit tests (no network access required):

```powershell
python -m pytest -v
```

If pytest is not installed:

```powershell
python -m pip install pytest
python -m pytest -v
```

## Implementation notes
- **ICMP Echo Request** (type 8, code 0) with 16-bit identifier (PID) and sequence number
- **Checksum**: RFC 1071 Internet Checksum over ICMP header + payload
- **Payload**: 8-byte timestamp (network byte order) + padding to specified size
- **Parsing**: Extracts TTL from IP header, validates ICMP type/code/id/seq, computes RTT
- **Windows API**: Uses `IcmpCreateFile`, `IcmpSendEcho`, `IcmpCloseHandle` from `iphlpapi.dll` when raw sockets unavailable

## Troubleshooting

**"Permission denied" on Windows**: Run PowerShell as Administrator, or let the code use the Windows ICMP API automatically.

**"Permission denied" on Linux/macOS**: Run with `sudo`:
```bash
sudo python3 -m src.ping example.com
```

**Timeouts or high packet loss**: ICMP may be rate-limited or blocked by firewalls. Try a known-responsive host like `8.8.8.8`.

## Assignment context
This is Assignment 5 from *Computer Networking: A Top-Down Approach* (Kurose & Ross), Chapter 2. The assignment simplifies RFC 792/1739 requirements while demonstrating ICMP fundamentals, socket programming, and RTT measurement.
