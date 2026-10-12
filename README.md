# honeypot-lab

A fake Ubuntu server that lets attackers in, writes down everything they do, and shows it
on a Grafana dashboard. Deployed with one `terraform apply` on Oracle Cloud's always free tier.

![dashboard](docs/dashboard.png)

> the screenshot is from a local run with `tools/simulate.py` throwing fake bots at it,
> that's how the pipeline is tested before the box goes on the internet. the IPs are
> docker's, the payload URLs are from documentation ranges (`198.51.100.0/24`, `203.0.113.0/24`).

## What it does

- **ssh on port 22**: accepts the passwords bots try first (`123456`, `admin`, `root`...),
  then hands them a fake shell. Nothing typed there is ever executed: every command is
  answered from canned output (`uname -a` says Ubuntu 22.04 on a 4 core Xeon), `wget`
  and `curl` "fail to resolve" so the payload URL gets logged but never downloaded.
- **http on port 80**: answers like a forgotten WordPress, and sorts every request into
  `wordpress`, `env-leak` (`/.env`, `/.git/config`), `admin-panel`, `exploit` or `other`.
- **tags each ssh session** when it ends: `scanner`, `brute-force`, `credential-check`,
  `recon`, `dropper`, `miner`, `persistence` or `interactive` (`honeypot/tagger.py`).
  Rules, not ML: on day one there's no labelled data, and a regex you can read beats
  a model you can't argue with.

## How it fits together

```
 internet ──22──▶ honeypot (python, asyncssh) ──▶ /data/events.jsonl ──▶ alloy ──▶ loki ─┐
          ──80──▶        │                                                                 ├──▶ grafana (127.0.0.1 only)
                         └──── /metrics ◀── prometheus ────────────────────────────────────┘
 me ─────22222─▶ real sshd (key only, my ip only)
```

Every event is one json line. Loki is the database, Prometheus does the counters,
Grafana reads both.

## Run it locally

```sh
SSH_PUBLIC_PORT=2222 HTTP_PUBLIC_PORT=8081 docker compose up -d --build
docker run --rm --network honeypot-lab_default -v $PWD/tools:/tools:ro \
    honeypot-lab-honeypot python /tools/simulate.py honeypot 2222 8080 50
open http://localhost:3000
```

```sh
pip install -r requirements.txt pytest && pytest -q
```

## Put it on the internet

```sh
cd deploy
cp terraform.tfvars.example terraform.tfvars   # your OCI api key, your ssh key, your ip
terraform init && terraform apply
```

cloud-init moves the real sshd to port 22222 (keys only, reachable only from
`admin_cidr`), opens Oracle's image firewall, installs docker and starts the stack.
Grafana is never public:

```sh
ssh -p 22222 -L 3000:localhost:3000 ubuntu@<public_ip>
```

## Not getting owned by my own honeypot

Inviting attackers onto a box is the point, so the box assumes the fake shell will
break one day:

- the shell never runs anything. there's no `subprocess` anywhere in this repo
- the container runs as uid 10001, `read_only`, `cap_drop: ALL`, `no-new-privileges`,
  256 MB and 128 pids max
- the log shipper tails a file on a volume instead of mounting `/var/run/docker.sock`:
  whatever can read the docker socket is root on the host
- Grafana, Loki and Prometheus only listen inside the docker network or on 127.0.0.1
- the ssh host key is kept on the volume. a key that changes on every restart is a
  classic honeypot tell
- the http server never reads more than 8 KB of body from anyone

## CI

`.github/workflows/ci.yml` runs the tests, brings the whole stack up in the runner,
throws the simulator at it and fails if the events don't show up in Loki, then
runs `terraform fmt` and `terraform validate` on `deploy/`.
