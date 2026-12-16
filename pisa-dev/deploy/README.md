# PISA IoT - deployment

Same pattern as the other PISA projects: GitHub Actions builds images and pushes them to Docker Hub
(`pk178/work`), a self-hosted runner on the server runs `docker compose pull && up -d`.

```
pisa-dev/deploy/
  github/pisa-build.yml      -> copy to .github/workflows/
  docker/Dockerfile.overlay  official ThingsBoard image + PISA jar
  server/                    central server (synced to PISA_IOT_WORKDIR by the deploy job)
  edge/                      Edge at a site + SAWACO bridge service
```

Images: `pk178/work:pisa-iot.tb-node-latest`, `pk178/work:pisa-iot.tb-edge-latest` (+ `-<run_number>`).

## One-time setup

Repository secrets (Settings -> Secrets and variables -> Actions), or reuse organisation secrets:
`DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`, and new `PISA_IOT_WORKDIR`
(e.g. `/opt/pisa-iot`, a folder the runner user can write to).

The self-hosted runner must be allowed for this repository (Org settings -> Actions -> Runner groups).

## What the deploy job does

1. Copies `pisa-dev/deploy/server/*` into `PISA_IOT_WORKDIR` (never touches `.env`, `backups/`, data volumes).
2. Runs `update.sh`: first time -> `setup-server.sh` (creates `.env` with a random DB password, checks ports
   8380/1883/7070, installs the database); afterwards -> `docker compose pull && up -d`.

Run "Build & Deploy PISA IoT" by hand with `skip_build` ticked to redeploy without rebuilding.
