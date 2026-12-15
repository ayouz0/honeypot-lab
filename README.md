a fake ssh server that lets attackers in and logs what they type without running anything, with a grafana dashboard for the logins, passwords and commands

![dashboard](docs/dashboard.png)

```sh
SSH_PUBLIC_PORT=2222 HTTP_PUBLIC_PORT=8081 docker compose up -d --build
```
