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

