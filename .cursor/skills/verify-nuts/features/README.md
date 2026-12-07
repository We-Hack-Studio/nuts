# 坚果量化 verification map

This directory is the maintained source for verifying the user-facing behavior of 坚果量化. Read the index before driving the app, then use the matching feature file as the recipe.

## Baseline preconditions

- Launch with `bash .cursor/skills/verify-nuts/scripts/launch.sh`.
- The console is `http://127.0.0.1:8080/` and the API is `http://127.0.0.1:8000/api/v1/`. Routes are hash routes (`/#/login`).
- `COMPOSE_PROJECT_NAME=verify-nuts`. Do not drive a stack this run did not start.
- `init_db` has created superuser `admin` / `test123456` and exchanges 火币, 币安, OKEx, and Bybit. It has not created strategies, credentials, or robots.
- `bash .cursor/skills/verify-nuts/scripts/doctor.sh` prints `doctor: ok`.
- Browser commands go through `node .cursor/skills/verify-nuts/scripts/browser.mjs`.

## Driving conventions

- Start every recipe from the baseline state unless its preconditions say otherwise.
- Prefer role and accessible name, then the id attributes in the feature file.
- `fill --value` on a `<select>` matches the option's visible label, then its value. `click` on a checkbox or radio clicks the label text.
- Treat every command as literal. Keep quoted names and flags unchanged.
- The mounted shell is `SideBar.vue` and `TopBar.vue`. Do not drive `NavBar.vue`.
- Restore nothing by hand after a mutation if cleanup will drop the `verify-nuts` volume. Do not remove proof artifacts during cleanup.

## Proof and skip reporting

- Capture the user action and the resulting state, not only the final screen.
- UI proof includes the page text and a screenshot with `坚果量化` or `YUFU 量化` visible.
- Mutation proof includes a read-only GET of the row the console wrote.
- Record the feature id and entry point with every artifact.
- Report an unreachable path with the attempted command and the unmet precondition.
- Do not report a skipped entry point as verified through a different path.
- An unimplemented path fails. Do not replace it with a nearby page that returns 200.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing the user-visible behavior. It then uses exactly four H2 sections in this order.

1. `Sub-features` lists short IDs with one line for each behavior.
2. `How to get to it (user POV)` lists every user entry point.
3. `Driving it with browser.mjs` starts with `Preconditions:` and uses labeled bullets that pair each user action with an exact command and observable result.
4. `Gotchas` lists traps that can waste or invalidate a verification run.

## Features

- [Login](./login.md) covers the console sign-in form and landing on the robot list.
- [Strategies](./strategies.md) covers listing, creating, and opening a strategy, and the update/delete responses the API actually returns.
- [Robots](./robots.md) covers the robot list, create form, and console. Fresh `init_db` cannot finish create. A test-net robot can be enabled. A production credential cannot be enabled until mock and Binance Demo Trading have both been pinged, and an admin emergency-stop sets `纸面机器人` to `"enabled": false`.
- [Credentials](./credentials.md) covers binding a fake test-net exchange credential from the 接入 page, and refusing a live credential that reuses that API key.
- [Backtest](./backtest.md) runs a price strategy from `#/backtest` and reads the saved result from `GET /api/v1/backtests/`.
