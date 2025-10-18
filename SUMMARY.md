# CMPE-148 Socket Programming Assignment 5: ICMP Ping - Implementation Summary

## Overview
This implementation provides a complete ICMP ping client in Python that:
- Sends ICMP Echo Request packets (ping)
- Receives ICMP Echo Reply packets (pong)
- Measures round-trip time (RTT)
- Records packet loss
- Calculates statistics (min/avg/max/stddev)

## Key Features

### 1. **Cross-Platform Support**
- **Raw sockets**: Linux, macOS, and Windows (with admin privileges)
- **Windows ICMP API**: Automatic fallback using `IcmpSendEcho` when admin privileges unavailable

### 2. **RFC Compliance**
- **RFC 1071**: Internet Checksum implementation
- **RFC 792**: ICMP Echo Request/Reply format
- Network byte order (big-endian) for all multi-byte fields

### 3. **Robust Implementation**
- Proper error handling (timeouts, permission errors, network errors)
- Sequence number and identifier matching
- TTL extraction from IP header
- Timestamp-based RTT calculation

## File Structure

```
f:\Github\CMPE-148-Socket-Programming-Assignment-5-ICMP-Ping\
├── src/
│   ├── __init__.py           # Package initializer
│   └── ping.py               # Main implementation (304 lines)
├── tests/
│   └── test_ping.py          # Unit tests (60 lines)
├── example.py                # Usage example
├── README.md                 # Documentation
├── .gitignore                # Git ignore rules
└── SUMMARY.md                # This file
```

## Core Components

### `src/ping.py`

**Functions:**
1. `checksum(source: bytes) -> int`
   - Implements RFC 1071 Internet Checksum
   - Handles odd-length data correctly
   - Returns 16-bit checksum value

2. `create_packet(ident: int, seq: int, payload_size: int) -> bytes`
   - Creates ICMP Echo Request packet
   - Header: type(8), code(8), checksum(16), id(16), seq(16)
   - Payload: timestamp (8 bytes) + padding

3. `parse_reply(packet: bytes, expected_id: int, expected_seq: int) -> tuple`
   - Parses ICMP Echo Reply from raw packet
   - Extracts TTL from IP header
   - Validates type, code, id, sequence
   - Computes RTT from embedded timestamp
   - Returns: (rtt_ms, ttl, bytes, error)

4. `ping(host: str, count: int, timeout: float, interval: float, payload_size: int) -> list[PingResult]`
   - Main entry point for ping operations
   - Attempts raw socket first
   - Falls back to Windows ICMP API if needed
   - Returns list of PingResult objects

5. `summarize(results: list[PingResult]) -> dict`
   - Calculates statistics: sent, received, loss%, min/avg/max/stddev RTT

6. `main(argv: list[str]) -> int`
   - Command-line interface with argparse
   - Displays per-ping results and summary

**Windows-specific:**
- `_win_icmp_ping()`: Uses ctypes to call `IcmpSendEcho` from `iphlpapi.dll`
- Structures: `IP_OPTION_INFORMATION`, `WinICMP_ECHO_REPLY`

### `tests/test_ping.py`

**Unit Tests:**
1. `test_checksum_known_case()`: Validates checksum computation
2. `test_create_packet_structure()`: Verifies packet format
3. `test_parse_reply_basic()`: Tests reply parsing with synthetic packet

All tests pass without requiring network access or special privileges.

## Usage Examples

### Command Line
```powershell
# Basic usage (4 pings, 1s interval, 1s timeout)
python -m src.ping example.com

# Custom options
python -m src.ping 8.8.8.8 -c 10 -i 0.5 -W 2 -s 64

# Display help
python -m src.ping --help
```

### Programmatic
```python
from src.ping import ping, summarize

# Ping a host
results = ping('8.8.8.8', count=4, timeout=2.0, interval=1.0, payload_size=56)

# Process results
for r in results:
    if r.rtt_ms is not None:
        print(f'Reply: seq={r.seq} ttl={r.ttl} time={r.rtt_ms:.3f}ms')
    else:
        print(f'Timeout: seq={r.seq} ({r.error})')

# Get statistics
stats = summarize(results)
print(f"Loss: {stats['loss_pct']:.1f}%")
print(f"RTT: {stats['rtt_stats_ms']}")
```

## Testing

Run unit tests:
```powershell
python -m pytest -v
```

All 3 tests pass:
- ✓ test_checksum_known_case
- ✓ test_create_packet_structure  
- ✓ test_parse_reply_basic

## Technical Details

### ICMP Packet Format
```
ICMP Header (8 bytes):
  0-7:   Type (8) = Echo Request/Reply
  8-15:  Code (0)
  16-31: Checksum
  32-47: Identifier (process ID)
  48-63: Sequence number

Payload (variable):
  0-63:  Timestamp (double, network byte order)
  64+:   Padding (zeros)
```

### IP Header Parsing
- Extracts TTL from byte offset 8 (zero-indexed field 5)
- Uses struct format: `!BBHHHBBHII` (big-endian)

### Windows API Integration
- **Functions**: `IcmpCreateFile`, `IcmpSendEcho`, `IcmpCloseHandle`
- **Library**: `iphlpapi.dll` (Windows system library)
- **Advantages**: No admin privileges required, simpler than raw sockets

## Permissions

### Windows
- **With admin**: Uses raw sockets (`SOCK_RAW`)
- **Without admin**: Uses `IcmpSendEcho` API automatically

### Linux/macOS
- Requires root: `sudo python3 -m src.ping example.com`
- Alternative: Set capabilities: `sudo setcap cap_net_raw+ep $(which python3)`

## Assignment Requirements Checklist

✅ Send ICMP Echo Request packets  
✅ Listen for ICMP Echo Reply packets  
✅ Measure round-trip time (RTT)  
✅ Record packet loss  
✅ Calculate statistics (min, mean, max, stddev)  
✅ Client-side only implementation  
✅ Simplified (not full RFC 1739 compliance)  
✅ Python implementation  
✅ Uses ICMP protocol  

## Additional Features (Beyond Requirements)

- ✅ Cross-platform support (Windows, Linux, macOS)
- ✅ Windows non-admin fallback
- ✅ Comprehensive error handling
- ✅ Command-line interface
- ✅ Programmatic API
- ✅ Unit tests
- ✅ Type hints
- ✅ Detailed documentation

## References

- **RFC 792**: Internet Control Message Protocol (ICMP)
- **RFC 1071**: Computing the Internet Checksum
- **RFC 1739**: ICMP Procedures (referenced in assignment, though date suggests RFC 792)
- **Textbook**: Computer Networking: A Top-Down Approach by Kurose & Ross

## Notes

1. This implementation prioritizes correctness and educational value over performance
2. The Windows ICMP API fallback makes testing possible without admin privileges
3. All network byte order conversions use explicit `!` format specifiers
4. Error messages are descriptive to aid in debugging
5. The code structure supports easy extension (e.g., adding traceroute features)

---
**Implementation Date**: October 18, 2025  
**Python Version**: 3.12.3  
**Test Framework**: pytest 8.3.3  
**Status**: ✅ All tests passing, ready for submission
