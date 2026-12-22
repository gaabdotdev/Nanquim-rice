# Docker vs UFW on Debian

UFW manages host filter rules. Docker publishes container ports by inserting its
own iptables/nft rules, which often **bypass** UFW's default deny policy.

## Practical guidance (gaab-homelab v1)

1. Prefer binding published ports to localhost in Compose:

```yaml
ports:
  - "127.0.0.1:8080:80"
```

2. Expose services publicly only via a reverse proxy on the host (or a dedicated
   firewall in front of the machine).

3. Do not assume `ufw status` alone proves a container port is closed.

4. SSH is explicitly allowed by the bootstrap; other inbound ports stay denied
   at the UFW layer.
