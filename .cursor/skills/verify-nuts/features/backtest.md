# Backtest

Backtest lets a signed-in admin run the documented limit-price strategy against the built-in sample candles and read the profit on `#/backtest`. The run does not call an exchange. With entry `100`, exit `110`, direction `做多`, amount `1`, and initial capital `10000`, the sample result is `总盈亏 10`.

## Sub-features

- `backtest-route` shows the 回测 heading, the 新建回测 form, the 回测结果 table, and the sidebar entry 回测.
- `backtest-run` runs an existing price strategy from that form and shows the sample trade.
- `backtest-api` returns the saved run from `GET /api/v1/backtests/` with status 200.

## How to get to it (user POV)

- Choose `回测` in the sidebar. Its accessible name is `bar chart 回测`.
- Open `http://127.0.0.1:8080/#/backtest`.
- On a strategy card in `#/strategy/list`, choose `回测`.
- On `#/strategy/<id>`, choose `回测此策略`.

## Driving it with browser.mjs

Preconditions:

- `doctor` prints `doctor: ok`.
- No strategy is named `验证回测策略`.
- The browser profile is signed in as `admin`, or this recipe signs in first.

- **Sign in.** Open the login form and submit the seed account. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/login`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector 'input[type="text"]' --value admin`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector 'input[type="password"]' --value test123456`, `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 登录`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 创建机器人`.
- **Open the route from the sidebar.** Choose `回测`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role link --name "bar chart 回测"` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 新建回测`. The hash is `#/backtest`. The page shows `回测`, `不会连接交易所`, and `还没有回测记录`.
- **Open the direct URL.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/backtest` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 回测结果`.
- **Create a runnable strategy.** Open the strategy form and submit the documented price specification. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/strategy/add`, `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 名称：`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_name' --value 验证回测策略`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_brief' --value 验证回测简介`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_description' --value 由验证技能创建的价格策略`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#textarea' --value '{"specificationVersion":"v1.0","description":"指定价格买入卖出","parameters":[{"code":"entry_price","name":"入场价格","type":"float","default":null,"editable":true},{"code":"exit_price","name":"出场价格","type":"float","default":null,"editable":true},{"code":"direction","name":"方向","type":"enum","default":null,"editable":true,"items":[{"value":1,"display":"做多"},{"value":-1,"display":"做空"}]},{"code":"amount","name":"数量","type":"float","default":null,"editable":true}]}'`. Choose `提交`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 提交` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 验证回测策略`. The hash is `#/strategy/list`.
- **Open backtest from the strategy card.** Choose `回测` on that card. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role link --name 回测` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 入场价格`. The hash starts with `#/backtest`.
- **Open backtest from the strategy detail.** Return to the list, open the strategy, and choose `回测此策略`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/strategy/list`, `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 验证回测策略`, `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role link --name 验证回测策略`, `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 回测此策略`, `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 回测此策略`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 入场价格`.
- **Enter the run.** Fill the price fields. The strategy is already selected. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_pair' --value BTCUSDT`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_initial_capital' --value 10000`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_entry_price' --value 100`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_exit_price' --value 110`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_direction' --value 做多`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_amount' --value 1`.
- **Submit.** Choose `开始回测`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 开始回测`, `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 总盈亏 10`, `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 收益率 0.10%`, `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 交易次数 1`, `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 2024-01-03T00:00:00Z`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 2024-01-07T00:00:00Z`. The page shows `已完成`, `成交明细`, `行情 样例`, and `验证回测策略`.
- **Confirm the row.** Save the console token and GET the collection. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs save-token` and `curl -fsS -H "Authorization: Token $(cat .cursor/skills/verify-nuts/.run/token)" http://127.0.0.1:8000/api/v1/backtests/ -o .cursor/skills/verify-nuts/artifacts/backtest/api.json`. The status is 200. The JSON `results` array contains `验证回测策略`, `"pair": "BTCUSDT"`, `"price_source": "sample"`, `"total_pnl": 10.0`, and `"trade_count": 1`.
- **Proof.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs capture --click '#sidebarToggle' --text .cursor/skills/verify-nuts/artifacts/backtest/page.txt --screenshot .cursor/skills/verify-nuts/artifacts/backtest/page.png`. Both artifacts show `总盈亏 10`, `验证回测策略`, and `YUFU 量化`.

## Gotchas

- The console backtest runs only a strategy whose specification includes `entry_price`, `exit_price`, `direction`, and `amount`. An empty specification returns 400 and the text `无法回测`. Do not point this recipe at `验证策略样例`.
- The form does not send candles. The API uses the built-in sample and does not call an exchange. The numbers above are that sample, not a placeholder. A 200 response without `总盈亏 10` and `2024-01-03T00:00:00Z` is not a pass.
- `GET /api/v1/backtests/` without the console token returns 401. A missing route returns 404. Neither is a pass. The proof is the authenticated 200 and the page result.
- Do not open `#/strategy/list` or `#/robot/list` and report backtest as verified.
- Sign in before opening `#/backtest`. A signed-out visit gets 401, the axios interceptor sends the browser to `#/login`, and the page toasts `无法获取回测列表`.
- `入场价格` is rendered only after a runnable strategy is selected. Wait for it before filling prices. Filling `#id_strategy` after the prices clears those prices.
- `#id_direction` is a select. Fill `做多`. The option `做多` is already in the page once the fields render, so do not use that word alone as proof that the run finished.
- On `#/backtest`, `验证回测策略` is also the text of a hidden `<option>`. `wait-text 验证回测策略` waits on that option and times out even when the result row is visible. The text dump includes the name. Do not wait for that string on this page.
- The strategy-card link's accessible name is `回测`. On a fresh database it is the only such link. If several strategies are listed, click `回测此策略` on the detail page instead.
- Names are unique. A second create of `验证回测策略` fails. Drop the verify-nuts volume and start again.
- Sidebar icons set `aria-label` from the icon name. The 回测 link's accessible name is `bar chart 回测`.
