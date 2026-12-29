#!/bin/sh
set -eu

# This entrypoint has NET_ADMIN only long enough to install a firewall inside
# its own container namespace. The crawler itself runs as uid 10001 without caps.
[ "${BRAND_PLATFORM_JOB_MODE:-}" = durable ] || { echo 'durable jobs are required' >&2; exit 1; }
[ -n "${BRAND_PLATFORM_DATABASE_URL:-}" ] || { echo 'database URL is required' >&2; exit 1; }

db_host="$(python -c 'import os, urllib.parse; print(urllib.parse.urlsplit(os.environ["BRAND_PLATFORM_DATABASE_URL"]).hostname or "")')"
[ -n "$db_host" ] || { echo 'database host is required' >&2; exit 1; }
db_ip="$(getent ahostsv4 "$db_host" | awk 'NR == 1 {print $1}')"
[ -n "$db_ip" ] || { echo 'database DNS lookup failed' >&2; exit 1; }
# Docker DNATs 127.0.0.11:53 to random per-container ports before OUTPUT filtering.
# Read only this namespace's DNS translation; never permit the rest of loopback.
dns_tcp_port="$(iptables -t nat -S DOCKER_OUTPUT | awk '/-p tcp/ && /--to-destination 127.0.0.11:/ {split($NF, p, ":"); print p[2]; exit}')"
dns_udp_port="$(iptables -t nat -S DOCKER_OUTPUT | awk '/-p udp/ && /--to-destination 127.0.0.11:/ {split($NF, p, ":"); print p[2]; exit}')"
[ -n "$dns_tcp_port" ] && [ -n "$dns_udp_port" ] || { echo 'Docker DNS NAT rule missing' >&2; exit 1; }

iptables -F OUTPUT
iptables -P OUTPUT DROP
iptables -A OUTPUT -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -d 127.0.0.11/32 -p udp --dport "$dns_udp_port" -j ACCEPT
iptables -A OUTPUT -d 127.0.0.11/32 -p tcp --dport "$dns_tcp_port" -j ACCEPT
iptables -A OUTPUT -d "$db_ip"/32 -p tcp --dport 5432 -j ACCEPT

# Deny local, private, shared, test and metadata ranges before public web ports.
for subnet in 0.0.0.0/8 10.0.0.0/8 100.64.0.0/10 127.0.0.0/8 \
    169.254.0.0/16 172.16.0.0/12 192.0.0.0/24 192.0.2.0/24 \
    192.168.0.0/16 198.18.0.0/15 198.51.100.0/24 203.0.113.0/24 \
    224.0.0.0/4 240.0.0.0/4 168.63.129.16/32; do
    iptables -A OUTPUT -d "$subnet" -j REJECT
done
iptables -A OUTPUT -p tcp -m multiport --dports 80,443 -j ACCEPT

# Fail closed for IPv6 until an IPv6 egress policy has been reviewed.
ip6tables -F OUTPUT
ip6tables -P OUTPUT DROP
exec setpriv --reuid 10001 --regid 10001 --clear-groups --bounding-set=-all --no-new-privs "$@"
