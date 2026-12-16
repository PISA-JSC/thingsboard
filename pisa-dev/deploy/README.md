# PISA IoT - deployment

Everything runs from this repository: the server clones it once, and later updates are a `git pull`
(by hand with `./update.sh`, or automatically by the GitHub Actions `deploy` job).

```
pisa-dev/deploy/
  github/pisa-build.yml   -> copy to .github/workflows/ (builds images, optional auto-deploy)
  docker/Dockerfile.overlay  official image + PISA jar
  server/                 central ThingsBoard server (docker compose)
  edge/                   Edge at a site + SAWACO bridge service
```

## Server: first time

```bash
sudo mkdir -p /opt/pisa-iot && sudo chown $USER /opt/pisa-iot
git clone --filter=blob:none --sparse -b pisa/4.3 https://github.com/PISA-JSC/thingsboard.git /opt/pisa-iot/repo
cd /opt/pisa-iot/repo && git sparse-checkout set pisa-dev/deploy
cd pisa-dev/deploy/server
./setup-server.sh          # 1st run creates .env (random DB password) -> check ports / image
./setup-server.sh          # 2nd run: checks ports, pulls image, installs DB, starts
```

Default ports (change in `.env`): web 8380, MQTT 1883, Edge RPC 7070. The database has no published port.
Optional HTTPS: `COMPOSE_PROFILES=https` + `TB_DOMAIN=...` (needs host ports 80/443).

## Server: updates

```bash
/opt/pisa-iot/repo/pisa-dev/deploy/server/update.sh
```

## Auto-deploy from GitHub Actions

Repository Settings -> Secrets and variables -> Actions:
- variable `DEPLOY_ENABLED` = `true`
- secrets `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` (private key whose public key is in the server user's
  `~/.ssh/authorized_keys`), optional `DEPLOY_PORT`

After each successful image build the job SSHes in and runs `update.sh`. The server must be reachable over SSH
from the internet; if it is not, run `update.sh` by hand or install a self-hosted runner on the server.
