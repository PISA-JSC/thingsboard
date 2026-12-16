# PISA branding kit

One source of truth for the look of the PISA IoT platform, applied to both UIs:

- ThingsBoard **server** UI: `thingsboard/ui-ngx`
- ThingsBoard **Edge** UI: `thingsboard-edge/ui-ngx` (same look + an orange `EDGE` chip)

## Contents

| File | Purpose |
|---|---|
| `assets/logo_title_white.svg` | Sidebar / login logo (white text, orange dots) |
| `assets/logo_white.svg` | Square logo |
| `assets/thingsboard.ico` | Favicon (file name kept so no code changes are needed) |
| `pisa-branding.scss` | Global polish: brand stripe, login page, hide IoT Hub menu, EDGE chip |
| `i18n/vi_VN.tsv` | Vietnamese UI translations (`key<TAB>"text"`); missing keys fall back to English |
| `apply_branding.py` | Applies everything to a ui-ngx folder; idempotent |

## Apply

```bash
# Server UI
python3 pisa-dev/branding/apply_branding.py ui-ngx

# Edge UI
python3 pisa-dev/branding/apply_branding.py ~/Documents/work/thingsboard-edge/ui-ngx --edge
```

What it changes: primary colour `#3f5c00` + green palette, logos and favicon, app/tab title
(`PISA IoT` / `PISA IoT Edge`), removes the GitHub star badge and thingsboard.io links,
dashboard footer, 2FA issuer name, imports `pisa-branding.scss`, and makes the dev proxy
target configurable with `TB_PROXY_TARGET`.

Vietnamese: the script builds `assets/locale/locale.constant-vi_VN.json` from `i18n/vi_VN.tsv`, adds
"Tiếng Việt" to the language list and makes it the default for users who have not picked a language
(use `--no-default-vi` to keep the browser language). To translate more, add lines to `vi_VN.tsv`
(keep `{{placeholders}}` and `{ x, plural, ... }` exactly) and re-run.

To change the look: edit files in this folder, re-run the script on both ui-ngx folders, commit both repos.
After an upstream upgrade (merge of a new `v4.3.x` tag) re-run the script; it prints a warning for any
pattern it can no longer find.

## Dev servers

```bash
# Server UI on :4200 -> server :8080
cd ui-ngx && nvm use && yarn start

# Edge UI on :4300 -> Edge :18080
cd ~/Documents/work/thingsboard-edge/ui-ngx && nvm use 22.23.4 && TB_PROXY_TARGET=http://localhost:18080 yarn start --port 4300
```
