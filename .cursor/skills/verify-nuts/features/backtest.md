# Backtest

Product text in `.ai/prd.md` says the platform supports 策略回测. The console and the API do not. A verification run of backtest reports that failure.

## Sub-features

- `backtest-route` has no Vue route and no sidebar entry.
- `backtest-api` has no `/api/v1/backtests/` resource.

## How to get to it (user POV)

- The sidebar entries are `机器人`, `策略`, and `接入`. None is 回测.
- There is no `#/backtest` link on the robot list, strategy list, or strategy detail page.

## Driving it with browser.mjs

Preconditions:

- `doctor` prints `doctor: ok`.
- The browser profile may be signed in or signed out. Neither creates a backtest screen.

- **Open the missing route.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/backtest`. The document title stays `坚果数字货币量化交易系统`. The main view has no 回测 heading, no backtest form, and no result table. The sidebar is still `机器人`, `策略`, and `接入`.
- **Call the missing API.** Run `curl -sS -o .cursor/skills/verify-nuts/artifacts/backtest/api.json -w '%{http_code}' http://127.0.0.1:8000/api/v1/backtests/`. The status is 404.
- **Proof of the failure.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs text --path .cursor/skills/verify-nuts/artifacts/backtest/page.txt`. The text has no backtest result. Record the feature id `backtest-route` and the status 404. The run result is failure because backtest is unimplemented.

## Gotchas

- Do not open `#/strategy/list` or `#/robot/list` and report backtest as verified.
- Do not add a temporary route or a stub 200 response to make this file pass.
- `.ai/prd.md` is the only place the word 回测 appears in the repo. `frontend/src/router/index.js` has no backtest path, and `config/api_router.py` does not register one.
