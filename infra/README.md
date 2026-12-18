# infra

English · [Nederlands](README.nl.md)

Phase 1: three unprivileged LXC containers on Proxmox, each with Docker Compose, rolled out with
Ansible. Everything is reachable from outside via the web interface over HTTPS; there is no VPN.

This is the design for later. For now the platform first runs standalone on one node, without
Traefik, PostgreSQL and SeaweedFS: see [single/README.md](single/README.md). When moving to the
cluster, the role `platform` will also use the single platform image.

## What runs on each node

Every node runs the same (`ansible/roles/platform/templates/compose.yaml.j2`):

| Service | Role | Failover |
|--------|-----|----------|
| etcd | decides who the database primary is | majority of 3 |
| PostgreSQL 17 + Patroni | 1 primary, 2 standbys, synchronous | automatic, 0 lost commits |
| SeaweedFS master, volume, filer + S3 | files, 2 copies on different nodes | keeps working with 2 of 3 nodes |
| Traefik | HTTPS, Let's Encrypt, HTTP/3, security headers, rate limiting | on every node |
| keepalived (on the container itself) | holds the VIP | the VIP moves within seconds |
| platform-api and platform-web | the platform itself, with admin at `/beheer` | Traefik skips failed nodes |

We only reuse what we cannot do better ourselves; admin and monitoring are in the platform's own
web app (see `docs/fase-0/beslissingen.md`, B14, development repo).

## 1. Proxmox (via the web interface)

One container per Proxmox host, **Create CT**:

- Template: Debian 13 (or 12) or Ubuntu 24.04, **Unprivileged container checked**
- Cores 4, Memory 16384 MB, **Swap 0**
- Root disk 64 GB on your ZFS storage
- Network: fixed IP, all three in the same subnet; keep one extra free IP aside for the VIP
- After creating it:
  - **Options → Features:** `nesting` and `keyctl` on (needed for Docker)
  - **Resources → Add → Mount Point:** 700 GB on your ZFS storage, path `/tank`, *Backup* off,
    *Skip replication* on (the platform replicates itself)
  - **Options → Start at boot:** on
- In the container (Console, as root): `apt update && apt install -y sudo openssh-server python3`, then `adduser beheer`, `usermod -aG sudo beheer` and put your public SSH key in `/home/beheer/.ssh/authorized_keys`.

Proxmox 8.1 or newer is needed, so Docker can use its fast storage driver (overlay2) on ZFS.

**Firewall** (Datacenter → Firewall on, and per container → Firewall):

| Direction | Source | Port | Why |
|----------|------|-------|--------|
| IN accept | anywhere | TCP 80, TCP 443, UDP 443 | the platform |
| IN accept | subnet of the nodes | all | replication between them |
| IN accept | your admin PC or LAN | TCP 22 | Ansible |
| IN accept | subnet of the nodes | VRRP (protocol 112) | keepalived |
| Input policy | | DROP | |

**Router:** forward only TCP 80, TCP 443 and UDP 443 to the VIP. **DNS:** an A record
`app.<domain>` pointing to your public IP.

**Snapshots** (every hour, keep 24 hours, 7 days, 4 weeks): in the shell of every Proxmox host,
with the dataset of the mount point (`zfs list | grep subvol-<CT-ID>`):

```bash
apt install sanoid
cat >> /etc/sanoid/sanoid.conf <<'SAN'
[rpool/data/subvol-101-disk-1]
    use_template = platform

[template_platform]
    hourly = 24
    daily = 7
    weekly = 4
    monthly = 0
    autosnap = yes
    autoprune = yes
SAN
systemctl enable --now sanoid.timer
```

## 2. Settings

```bash
cd infra/ansible
cp inventory/hosts.example.yml inventory/hosts.yml   # IPs of the 3 containers
$EDITOR group_vars/all.yml                            # VIP, subnet, domain, email

# generate and encrypt the secrets
for k in postgres_superuser_password postgres_replication_password postgres_rewind_password \
         seaweedfs_s3_access_key seaweedfs_s3_secret_key keepalived_auth_pass platform_admin_token; do
  echo "$k: $(openssl rand -hex 24)"
done > group_vars/all.local.yml
ansible-vault encrypt group_vars/all.local.yml
```

## 3. Rolling out

```bash
pip install ansible
ansible-galaxy collection install -r requirements.yml
ansible-playbook site.yml -e @group_vars/all.local.yml --ask-vault-pass
```

The first time every node builds the images; after that everything runs. Open
`https://app.<domain>/beheer` and sign in with `platform_admin_token`
(`ansible-vault view group_vars/all.local.yml`). As long as `acme_staging: true` is set, the
browser warns about the certificate; set it to `false` and run the playbook again once everything
works.

## The platform in a ClusterForge cluster

When the platform runs in a ClusterForge cluster (template media-platform), updating and rolling
back use two commands of their own in ClusterForge:
[cluster/platform-bijwerken.sh](cluster/platform-bijwerken.sh) (update) and
[cluster/platform-terug.sh](cluster/platform-terug.sh) (roll back). How to set them up and use
them, and what you never do: `docs/runbooks/cluster.md` (development repo). Never run
`install.sh` on a cluster node. The test with simulated nodes:
`bash infra/cluster/tests/test_cluster_scripts.sh`.

## Checking locally

```bash
yamllint -s .
cd infra/ansible && ansible-lint site.yml
ansible-playbook -i inventory/hosts.example.yml tests/render.yml -e render_dir=/tmp/render
docker compose -f /tmp/render/node1/compose.yaml config -q
```

## Alerts

The app itself checks the system status of `/beheer` every minute (`api/app/systeemwacht.py`): a
node, etcd, Patroni, SeaweedFS or the app going away, no database primary, jobs not running, a
certificate about to expire. When a problem stays for **3 minutes**, the admins get one
notification, and one more when it is back to normal. One node reports (the first whose app
answers), so never three times the same.

| Channel | Set up | Also without database? |
|---------|--------|------------------------|
| Bell in the web app and the apps | nothing | no |
| Push on your phone (ntfy app) | plugin *Notifications on your phone*, Account → Notifications | no |
| Central ntfy (problem ID, "resolved") | `NTFY_URL`, `NTFY_TOKEN`, `NTFY_TOPIC` or plugin *Notifications to ntfy (admin)* | **yes** |
| Email to the admins | plugin *Mail*: relay + "Notifications by mail too" | no |
| Email to fixed addresses | `PLATFORM_ALERT_MAIL` (+ `PLATFORM_ALERT_SMTP`) | **yes** |
| Heartbeat (everything down) | `PLATFORM_ALERT_HEARTBEAT_URL` | n/a |

- `PLATFORM_ALERT_MAIL`: comma-separated addresses; they get every problem directly over SMTP.
- `PLATFORM_ALERT_SMTP`: `host:port` of a relay without login (e.g. the Postfix relay); empty =
  the relay of the plugin *Mail*. `PLATFORM_ALERT_MAIL_FROM`: the sender.
- `PLATFORM_ALERT_HEARTBEAT_URL`: gets a GET every minute from the reporting node. Create a
  check with a 5-minute period at [healthchecks.io](https://healthchecks.io) or in Uptime Kuma
  (monitor "Push"): if the whole cluster goes away (power, network, router), that service
  alerts you, because nothing inside can report any more.
- `PLATFORM_ALERT_CONFIRM_S` (default `180`): how long a problem must stay.
- `PLATFORM_ALERT_IGNORE` (default `disk_full,media_sandbox_off`): codes without an alert; a
  full data disk is already notified once a day.
- `PLATFORM_ALERT_WATCH=false` turns the watch off.

Not yet in this step (phase 1 part 2): offsite backups (pgBackRest and restic), Redis and search,
and the failover test itself.
