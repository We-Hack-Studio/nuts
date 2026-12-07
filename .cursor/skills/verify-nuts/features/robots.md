# Robots

Robots is the console home. A signed-in user sees the robot list, opens a robot console, and can start the create form. Finishing create needs a credential and a strategy, which `init_db` does not insert.

## Sub-features

- `robot-list` shows `创建机器人` and the robots from `GET /api/v1/robots/`.
- `robot-create-open` opens the create form from the list.
- `robot-create-save` persists a robot only when a credential and a strategy already exist.
- `robot-console` opens `#/robot/<id>` with `持有仓位` and `当前委托`.
- `robot-delete` asks `确认删除？` and deletes from the list.

## How to get to it (user POV)

- Open `http://127.0.0.1:8080/` or `http://127.0.0.1:8080/#/robot/list`.
- Choose `机器人` in the sidebar. Its accessible name is `cpu 机器人`.
- Choose `创建机器人` on the list, or open `http://127.0.0.1:8080/#/robot/create`.
- Choose a robot name on the list to open its console.
- Choose the pencil icon to open `#/robot/<id>/update`.
- Choose the trash icon and confirm `确认` to delete.

## Driving it with browser.mjs

Preconditions:

- `doctor` prints `doctor: ok`.
- The browser profile is signed in as `admin`.
- `robot-create-save` also needs one strategy and one credential. Baseline `init_db` has neither. If the `策略` select only contains the placeholder, stop and report that unmet precondition. Do not insert a robot through the ORM or a test factory.

- **Open the list.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/robot/list` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 创建机器人`.
- **Open create.** Choose `创建机器人`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 创建机器人` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 交易所凭证:`. The hash is `#/robot/create`.
- **Stop when seed data is missing.** If `#id_strategy_template` has no saved strategy, the run ends here with the reason `init_db does not seed strategies or credentials`. Do not submit an empty form and call the list a success.
- **Save, only when both selects are populated.** Fill `名字` `#id_name` with `验证机器人`, choose the credential labeled `Binance - verify-nuts-fake` in `#id_credential` (`RobotCreateView` builds that label from `exchange.name` and `note`), fill `交易对` `#id_pair` with `BTCUSDT`, choose `现货` in `#idMarketType`, fill `#id_base_currency` with `BTC`, `#id_quote_currency` with `USDT`, and `#id_target_currency` with `USDT`, choose `验证策略样例` in `#id_strategy_template`, and choose `创建`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_name' --value 验证机器人`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_credential' --value 'Binance - verify-nuts-fake'`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_pair' --value BTCUSDT`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#idMarketType' --value 现货`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_base_currency' --value BTC`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_quote_currency' --value USDT`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_target_currency' --value USDT`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_strategy_template' --value 验证策略样例`, `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 创建`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 验证机器人`. The hash returns to `#/robot/list`.
- **Confirm the row.** `GET /api/v1/robots/` with the saved token contains `验证机器人`.
- **Open the console.** Choose the `验证机器人` link. The page shows `持有仓位` and `当前委托`. The asset chart block in `RobotView.vue` is commented out; its absence is not a failure.
- **Proof.** Expand the sidebar with `#sidebarToggle`, then write `artifacts/robots/list.txt` and `artifacts/robots/list.png` from the list. They show `验证机器人` and `YUFU 量化`.

## Gotchas

- The list polls `GET /api/v1/robots/` every 10 seconds. Wait for text, not for network idle.
- Create posts JSON:API through `sarala-json-api-data-formatter`. Drive the form. Do not hand-write that body unless you are checking the request the form sent.
- The console saves robot edits with `PATCH /api/v1/robots/<id>/`. The serializer map has `partial_update` and not `update`. Drive the pencil form, not a raw PUT.
- Delete confirms with `确认删除？`, ok button `确认`, cancel button `取消`. Cancelling leaves the robot in the list.
- A robot with no recent `ping_time` shows a red status dot. That is the offline state, not a failed page load.
