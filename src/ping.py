import os
import struct
import time
import socket
import select
import sys
import statistics
from dataclasses import dataclass

ICMP_ECHO_REQUEST = 8
ICMP_ECHO_REPLY = 0
ICMP_CODE = 0

@dataclass
class PingResult:
    seq: int
    rtt_ms: float | None
    ttl: int | None
    bytes: int | None
    error: str | None = None


def checksum(source: bytes) -> int:
    """Compute the Internet Checksum (RFC 1071) over the supplied data.

    Returns a 16-bit integer in host order; caller should place it in the
    packet using network byte order when packing.
    """
    sum_ = 0
    count = 0
    length = len(source)

    # Add 16-bit words in network byte order
    while count + 1 < length:
        word = (source[count] << 8) + source[count + 1]
        sum_ += word
        sum_ &= 0xFFFFFFFF
        count += 2

    if count < length:
        # Odd byte at the end
        sum_ += source[count] << 8
        sum_ &= 0xFFFFFFFF

    # Fold 32-bit sum to 16 bits
    while (sum_ >> 16) != 0:
        sum_ = (sum_ & 0xFFFF) + (sum_ >> 16)

    return (~sum_) & 0xFFFF


def create_packet(ident: int, seq: int, payload_size: int = 56) -> bytes:
    """Create a new echo request packet per ICMP format.

    Header: type (8), code (8), checksum (16), id (16), sequence (16)
    Payload: current time + padding
    """
    header = struct.pack('!BBHHH', ICMP_ECHO_REQUEST, ICMP_CODE, 0, ident, seq)
    # Put a timestamp then pad (use network byte order for timestamp for consistency)
    data = struct.pack('!d', time.time()) + bytes(max(0, payload_size - 8))
    chksum = checksum(header + data)
    header = struct.pack('!BBHHH', ICMP_ECHO_REQUEST, ICMP_CODE, chksum, ident, seq)
    return header + data


def parse_reply(packet: bytes, expected_id: int, expected_seq: int) -> tuple[float | None, int | None, int | None, str | None]:
    """Parse an ICMP echo reply and return (rtt_ms, ttl, bytes, error)."""
    # IPv4 header is minimum 20 bytes
    if len(packet) < 28:
        return None, None, None, 'packet too short'

    ip_header = packet[:20]
    iph = struct.unpack('!BBHHHBBHII', ip_header)
    ttl = iph[5]
    # Skip IP header
    icmp_header = packet[20:28]
    icmp_type, code, recv_checksum, p_id, p_seq = struct.unpack('!BBHHH', icmp_header)

    if icmp_type == 3:  # Destination unreachable, etc.
        return None, ttl, len(packet) - 20, 'destination unreachable'

    if icmp_type != ICMP_ECHO_REPLY or code != 0:
        return None, ttl, len(packet) - 20, f'unexpected icmp type/code {icmp_type}/{code}'

    if p_id != expected_id or p_seq != expected_seq:
        return None, ttl, len(packet) - 20, 'identifier/sequence mismatch'

    data = packet[28:]
    if len(data) < 8:
        return None, ttl, len(packet) - 20, 'data too short'

    (sent_time,) = struct.unpack('!d', data[:8])
    rtt_ms = (time.time() - sent_time) * 1000.0
    return rtt_ms, ttl, len(packet) - 20, None


def _raw_ping_once(sock: socket.socket, dest_addr: str, ident: int, seq: int, timeout: float, payload_size: int) -> PingResult:
    packet = create_packet(ident, seq, payload_size)
    send_time = time.time()
    try:
        sock.sendto(packet, (dest_addr, 1))
    except PermissionError as e:
        return PingResult(seq, None, None, None, f'permission error: {e}')
    except OSError as e:
        return PingResult(seq, None, None, None, f'send error: {e}')

    while True:
        remaining = send_time + timeout - time.time()
        if remaining <= 0:
            return PingResult(seq, None, None, None, 'request timeout')
        rlist, _, _ = select.select([sock], [], [], remaining)
        if not rlist:
            return PingResult(seq, None, None, None, 'request timeout')
        try:
            recv_packet, addr = sock.recvfrom(1024)
        except OSError as e:
            return PingResult(seq, None, None, None, f'recv error: {e}')

        rtt_ms, ttl, bytes_, err = parse_reply(recv_packet, ident, seq)
        if err is None:
            return PingResult(seq, rtt_ms, ttl, bytes_)
        # If it's a different echo or non-echo message, keep waiting until timeout


def ping(host: str, count: int = 4, timeout: float = 1.0, interval: float = 1.0, payload_size: int = 56) -> list[PingResult]:
    """Send ICMP echo requests to host and return list of PingResult.

    Attempts raw socket first. On Windows without admin, tries IcmpSendEcho via Iphlpapi.
    """
    dest_addr = socket.gethostbyname(host)
    ident = os.getpid() & 0xFFFF

    results: list[PingResult] = []

    # Try raw socket
    raw_sock: socket.socket | None = None
    try:
        raw_sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
        raw_sock.settimeout(timeout)
    except PermissionError:
        raw_sock = None
    except OSError:
        raw_sock = None

    if raw_sock is not None:
        with raw_sock:
            for seq in range(1, count + 1):
                res = _raw_ping_once(raw_sock, dest_addr, ident, seq, timeout, payload_size)
                results.append(res)
                if seq != count:
                    time.sleep(max(0, interval))
        return results

    # Windows fallback using IcmpSendEcho
    if sys.platform.startswith('win'):
        try:
            results = _win_icmp_ping(dest_addr, count, timeout, interval, payload_size)
            return results
        except Exception as e:
            # Fallback failed
            results = [PingResult(seq=i+1, rtt_ms=None, ttl=None, bytes=None, error=f'win icmp api error: {e}') for i in range(count)]
            return results
    else:
        # Non-windows without raw socket permission
        return [PingResult(seq=i+1, rtt_ms=None, ttl=None, bytes=None, error='raw socket not permitted (need root/admin)') for i in range(count)]


# --- Windows ICMP API fallback ---
if sys.platform.startswith('win'):
    import ctypes
    import ctypes.wintypes as wintypes

    class IP_OPTION_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("Ttl", ctypes.c_ubyte),
            ("Tos", ctypes.c_ubyte),
            ("Flags", ctypes.c_ubyte),
            ("OptionsSize", ctypes.c_ubyte),
            ("OptionsData", ctypes.c_void_p),
        ]

    class WinICMP_ECHO_REPLY(ctypes.Structure):
        _fields_ = [
            ("Address", wintypes.DWORD),
            ("Status", wintypes.DWORD),
            ("RoundTripTime", wintypes.DWORD),
            ("DataSize", wintypes.WORD),
            ("Reserved", wintypes.WORD),
            ("Data", ctypes.c_void_p),
            ("Options", IP_OPTION_INFORMATION),
        ]

    IcmpCreateFile = ctypes.windll.iphlpapi.IcmpCreateFile
    IcmpCloseHandle = ctypes.windll.iphlpapi.IcmpCloseHandle
    IcmpSendEcho = ctypes.windll.iphlpapi.IcmpSendEcho

    def _win_icmp_ping(dest_addr: str, count: int, timeout: float, interval: float, payload_size: int) -> list[PingResult]:
        handle = IcmpCreateFile()
        if handle == wintypes.HANDLE(-1).value:
            raise OSError('IcmpCreateFile failed')
        try:
            # Prepare data buffer
            send_data = (ctypes.c_char * payload_size)()
            for i in range(payload_size):
                send_data[i] = b'x'[0]

            # Prepare reply buffer large enough for one reply
            reply_size = ctypes.sizeof(WinICMP_ECHO_REPLY) + payload_size + 8
            reply_buffer = (ctypes.c_char * reply_size)()

            results: list[PingResult] = []
            dw_timeout = int(timeout * 1000)
            for seq in range(1, count + 1):
                num_replies = IcmpSendEcho(handle,
                                           socket.inet_addr(dest_addr),
                                           ctypes.byref(send_data),
                                           payload_size,
                                           None,
                                           ctypes.byref(reply_buffer),
                                           reply_size,
                                           dw_timeout)
                if num_replies == 0:
                    err_code = ctypes.GetLastError()
                    results.append(PingResult(seq, None, None, None, f'timeout or error {err_code}'))
                else:
                    # Interpret reply
                    rep = WinICMP_ECHO_REPLY.from_buffer(reply_buffer)
                    rtt_ms = float(rep.RoundTripTime)
                    ttl = int(rep.Options.Ttl)
                    bytes_ = int(rep.DataSize)
                    results.append(PingResult(seq, rtt_ms, ttl, bytes_))
                if seq != count:
                    time.sleep(max(0, interval))
            return results
        finally:
            IcmpCloseHandle(handle)
else:
    def _win_icmp_ping(*args, **kwargs):  # type: ignore
        raise NotImplementedError


def summarize(results: list[PingResult]) -> dict:
    sent = len(results)
    received = sum(1 for r in results if r.rtt_ms is not None)
    lost = sent - received
    loss_pct = (lost / sent) * 100 if sent else 0.0
    rtts = [r.rtt_ms for r in results if r.rtt_ms is not None]
    stats = {}
    if rtts:
        stats = {
            'min': min(rtts),
            'avg': statistics.mean(rtts),
            'max': max(rtts),
            'stddev': statistics.pstdev(rtts),
        }
    return {
        'sent': sent,
        'received': received,
        'loss_pct': loss_pct,
        'rtt_stats_ms': stats,
    }


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    import argparse

    parser = argparse.ArgumentParser(description='Simple ICMP ping in Python')
    parser.add_argument('host', help='Target hostname or IPv4 address')
    parser.add_argument('-c', '--count', type=int, default=4, help='Number of echo requests to send (default 4)')
    parser.add_argument('-W', '--timeout', type=float, default=1.0, help='Per-ping timeout in seconds (default 1.0)')
    parser.add_argument('-i', '--interval', type=float, default=1.0, help='Interval between pings in seconds (default 1.0)')
    parser.add_argument('-s', '--size', type=int, default=56, help='ICMP payload size in bytes (default 56)')

    args = parser.parse_args(argv)

    try:
        results = ping(args.host, count=args.count, timeout=args.timeout, interval=args.interval, payload_size=args.size)
    except socket.gaierror as e:
        print(f'Ping request could not find host {args.host}: {e}')
        return 2

    for r in results:
        if r.rtt_ms is not None:
            print(f'{args.size + 8} bytes from {args.host}: icmp_seq={r.seq} ttl={r.ttl} time={r.rtt_ms:.3f} ms')
        else:
            print(f'Request timeout for icmp_seq {r.seq} ({r.error})')

    summary = summarize(results)
    stats = summary['rtt_stats_ms']
    if stats:
        print(f"--- {args.host} ping statistics ---")
        print(f"{summary['sent']} packets transmitted, {summary['received']} received, {summary['loss_pct']:.1f}% packet loss")
        print(f"rtt min/avg/max/stddev = {stats['min']:.3f}/{stats['avg']:.3f}/{stats['max']:.3f}/{stats['stddev']:.3f} ms")
    else:
        print(f"--- {args.host} ping statistics ---")
        print(f"{summary['sent']} packets transmitted, {summary['received']} received, {summary['loss_pct']:.1f}% packet loss")

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
