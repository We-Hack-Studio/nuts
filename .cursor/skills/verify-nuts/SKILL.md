---
name: verify-nuts
description: "Drive the 坚果量化 console (Vue) and its Django/DRF API the way a user does, and capture proof. Use when a change to We-Hack-Studio/nuts needs a local end-to-end check of login, strategies, robots, credentials, or backtests."
---

# Verify 坚果量化

The primary surface is the Vue console. The Django REST API, Channels stream, Celery worker, and Django admin are supporting surfaces. Drive the console. Use the API only as the same calls the console makes, or to read back a row the console wrote.

Two stacks cannot run together. `local.yml` pins container names (`yufuquant_local_django`, `yufuquant_local_node`, `yufuquant_local_postgres`, `yufuquant_local_redis`, `yufuquant_local_celeryworker`, `yufuquant_local_celerybeat`) and publishes ports 8000 and 8080. This skill sets `COMPOSE_PROJECT_NAME=verify-nuts` so its volumes are `verify-nuts_local_postgres_data` and `verify-nuts_local_postgres_data_backups`. If those containers or ports are already taken by a stack this skill did not start, stop. Do not drive or stop that stack.

## Launch

From the repository root:

```bash
bash .cursor/skills/verify-nuts/scripts/launch.sh
```

The script builds and starts `docker compose -f local.yml` (the repo docs spell the same command `docker-compose`). It is ready only when both of these are true:

- `docker logs yufuquant_local_django` contains `Application startup complete`
- `docker logs yufuquant_local_node` contains `App running at`

`compose/local/django/start.sh` runs `compilemessages`, `migrate`, and `setup_periodic_tasks` before uvicorn. A database accepting connections is not ready. Wait for the uvicorn line.

On an empty volume the script then runs the repo seed:

```bash
docker compose -f local.yml exec -T django python manage.py runscript yufuquant.scripts.db.init_db
```

That creates superuser `admin` / `test123456` (see `yufuquant/scripts/db/_init_superuser.py`) and the exchanges 火币, 币安, OKEx, and Bybit. It does not seed strategies, credentials, or robots. Running it twice raises an integrity error on the admin user; the launch script skips it when `admin` already exists.

`frontend/public/index.html` loads `config.js`, which is gitignored. If `frontend/public/config.js` is missing, launch copies `frontend/public/config.example.js` and records that this run created it. The example points the console at `http://127.0.0.1:8000/api/v1` and `ws://127.0.0.1:8000/ws/v1/streams/`.

Console: `http://127.0.0.1:8080/`
API: `http://127.0.0.1:8000/api/v1/`

The router is Vue Router hash mode. Paths look like `http://127.0.0.1:8080/#/login`.

A missing `/app/.env` prints `Error reading /app/.env` from django-environ. Compose `env_file` already supplies settings. That warning does not mean the stack failed.

There is no second port set. Do not start another copy.

## Doctor

```bash
bash .cursor/skills/verify-nuts/scripts/doctor.sh
```

Doctor is read-only. It checks the ownership marker, that `yufuquant_local_django` belongs to compose project `verify-nuts` and is running, that the node container is running, that both ready log lines are present, that the console HTML title is `坚果数字货币量化交易系统`, that `config.js` is served, that `GET /api/v1/exchanges/` includes `币安`, and that seed user `admin` is a superuser. Exit code 0 prints `doctor: ok`. Anything else means do not drive this instance.

## Drive

Install the harness once from the repository root:

```bash
npm install --prefix .cursor/skills/verify-nuts
npx --prefix .cursor/skills/verify-nuts playwright install chromium
```

The harness is `node .cursor/skills/verify-nuts/scripts/browser.mjs`. The first `browser.mjs` command starts a detached process and keeps one page open, so later commands see the same form and `localStorage`. They print the page URL. Viewport is 1280x800. If the bundled Chromium binary is missing, that process uses Playwright's `chrome` channel instead. Cleanup kills the pid recorded in `.run/browser.pid`.

```bash
node .cursor/skills/verify-nuts/scripts/browser.mjs open <url>
node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector <css> --value <text>
node .cursor/skills/verify-nuts/scripts/browser.mjs click --selector <css>
node .cursor/skills/verify-nuts/scripts/browser.mjs click --role <role> --name <accessible-name>
node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text <text>
node .cursor/skills/verify-nuts/scripts/browser.mjs screenshot --path <file>
node .cursor/skills/verify-nuts/scripts/browser.mjs text --path <file>
node .cursor/skills/verify-nuts/scripts/browser.mjs save-token
node .cursor/skills/verify-nuts/scripts/browser.mjs capture --text <file> --screenshot <file> [--click <css>]
```

`fill` types into an input, textarea, or contenteditable element. On a `<select>` it chooses the option whose visible label equals `--value`, and when no label matches it chooses the option whose value equals `--value`. `#id_exchange` takes `币安`. `#idMarketType` takes `现货` (value `spots`).

`click --selector` on a checkbox or radio clicks the associated label text. Bootstrap Vue draws the `#id_test_net` box on that label's indicator, and the indicator does not receive the pointer, so the click goes to the label text `测试网`.

`capture` expands the sidebar and writes the page text and screenshot in one browser session, so the brand toggle is still on screen.

`save-token` writes the console token to `.cursor/skills/verify-nuts/.run/token`. Do not copy that file into artifacts.

The visible navigation is `frontend/src/components/SideBar.vue` (机器人, 策略, 回测, 接入) and `frontend/src/components/TopBar.vue`. `NavBar.vue` is not mounted. The sidebar starts collapsed (`isToggled` is true) but the link text is still in the page. `#sidebarToggle` expands it so the brand `YUFU 量化` is visible.

Prefer these handles:

- Login heading text `坚果量化`, password field `input[type="password"]`, submit button role `button` name `登录`. The username field has no label; it is `input[type="text"]` on `#/login`.
- Sidebar links, whose accessible names include the icon label: `cpu 机器人`, `graph up 策略`, `bar chart 回测`, `key 接入`. The visible words are 机器人, 策略, 回测, and 接入.
- Strategy create: `#id_name`, `#id_brief`, `#id_description`, `#textarea`, button `提交`.
- Robot create: `#id_name`, `#id_credential`, `#id_pair`, `#idMarketType`, `#id_paper_mode`, `#id_enable`, button `创建`. `#id_paper_mode` defaults to `不单独标记`. `#id_enable` is the checkbox whose label text is `启用`.
- Robot update: `#id_name`, `#id_paper_mode`, `#id_enable`, button `更新`. The list pencil is `a[data-robot-name="<robot name>"]`.
- Credential bind: `#id_exchange`, `#id_note`, `#id_api_key`, `#id_secret`, `#id_passphrase`, `#id_test_net`, button `绑定`.
- Backtest run: `#id_strategy`, `#id_pair`, `#id_initial_capital`, `#id_entry_price`, `#id_exit_price`, `#id_direction`, `#id_amount`, button `开始回测`. `#id_strategy` takes the strategy name. `#id_direction` takes `做多` or `做空`.

Read `features/README.md` before choosing a feature, then follow that feature file. Do not skip an entry point and report a different one as the same proof.

## Evidence

Write proof under `.cursor/skills/verify-nuts/artifacts/<feature>/`. Cleanup does not delete that directory.

For a console proof, capture the action and the resulting state:

- `text --path` of the page after the action
- `screenshot --path` of that same page, with `YUFU 量化` or `坚果量化` visible
- for a mutation, a second read of the stored row through the same API the console uses (`GET /api/v1/strategies/`, `GET /api/v1/robots/`, or `GET /api/v1/credentials/`)

Do not put the auth token, exchange key, secret, or passphrase in an artifact. The credential list API returns masked keys; a screenshot of the bind form before submit shows the typed secret, so screenshot the list after submit instead.

The local seed password is the one in `_init_superuser.py`. Do not substitute a live exchange credential. Credential journeys use an obvious fake key, with `测试网` checked. The API stores it and does not call an exchange.

Backtest proof is the `#/backtest` page after a run, plus `GET /api/v1/backtests/` with the console token. The page shows the sample result `总盈亏 10`. A 404 on that collection is a failure. Do not visit another page and call that a pass.

## Cleanup

```bash
bash .cursor/skills/verify-nuts/scripts/cleanup.sh
```

If `.cursor/skills/verify-nuts/.run/owned` exists, cleanup runs `docker compose -f local.yml down -v` for project `verify-nuts` only. That removes the containers this run started and the `verify-nuts_local_postgres_data` volumes. It does not remove `artifacts/`. If launch created `frontend/public/config.js`, cleanup deletes that file. It also deletes `.run/` (the browser pid, port, and token). It does not kill processes by name and does not stop a container whose compose project is not `verify-nuts`.

## Helpers

| Script | Invocation |
| --- | --- |
| Launch | `bash .cursor/skills/verify-nuts/scripts/launch.sh` |
| Doctor | `bash .cursor/skills/verify-nuts/scripts/doctor.sh` |
| Browser | `node .cursor/skills/verify-nuts/scripts/browser.mjs <command>` |
| Cleanup | `bash .cursor/skills/verify-nuts/scripts/cleanup.sh` |
