# Strategies

Strategies lets a signed-in admin add a named strategy, see it in the list, and open its detail. The console has no edit or delete control. The API allows list, retrieve, and create only.

## Sub-features

- `strategy-list` shows the strategies returned by `GET /api/v1/strategies/`.
- `strategy-create` saves a name, brief, description, and JSON specification from `#/strategy/add`.
- `strategy-detail` opens the saved name, brief, and description from the list.
- `strategy-no-update` reports HTTP 405 for PATCH, PUT, and DELETE on an existing strategy.

## How to get to it (user POV)

- Choose `策略` in the sidebar, then `新增策略`.
- Open `http://127.0.0.1:8080/#/strategy/list`.
- Open `http://127.0.0.1:8080/#/strategy/add`.
- Open `http://127.0.0.1:8080/#/strategy/<id>` for a strategy that already exists.

## Driving it with browser.mjs

Preconditions:

- `doctor` prints `doctor: ok`.
- No strategy is named `验证策略样例`.
- The browser profile is signed in as `admin`, or this recipe signs in first.

- **Sign in.** Open the login form and submit the seed account. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/login`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector 'input[type="text"]' --value admin`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector 'input[type="password"]' --value test123456`, `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 登录`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 创建机器人`.
- **Open the list.** Choose `策略`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role link --name "graph up 策略"` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 新增策略`. The hash is `#/strategy/list`.
- **Open the form.** Choose `新增策略`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 新增策略` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 名称：`. The hash is `#/strategy/add`.
- **Enter the strategy.** Fill the four fields. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_name' --value 验证策略样例`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_brief' --value 验证用简介`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_description' --value 由验证技能创建`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#textarea' --value '{"specVersion":"v0.1.0","parameters":[]}'`.
- **Submit.** Choose `提交`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 提交` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 验证策略样例`. The hash is `#/strategy/list` and the page has a link named `验证策略样例`.
- **Open the detail.** Choose that link. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role link --name 验证策略样例` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 验证用简介`. The page shows `验证策略样例`, `验证用简介`, and `由验证技能创建`.
- **Return to the list.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/strategy/list` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 验证策略样例`.
- **Confirm the row.** Save the console token and GET the collection. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs save-token` and `curl -fsS -H "Authorization: Token $(cat .cursor/skills/verify-nuts/.run/token)" http://127.0.0.1:8000/api/v1/strategies/ -o .cursor/skills/verify-nuts/artifacts/strategies/api-list.json`. The JSON `results` array contains `验证策略样例` with brief `验证用简介`.
- **Update and delete are refused.** Take the id of `验证策略样例` from that JSON. Run `curl -sS -o /tmp/verify-nuts-strategy-patch.json -w '%{http_code}' -X PATCH -H "Authorization: Token $(cat .cursor/skills/verify-nuts/.run/token)" -H 'Content-Type: application/json' -d '{"name":"renamed"}' http://127.0.0.1:8000/api/v1/strategies/<id>/`. PATCH, PUT, and DELETE each return 405 and the body is `["方法 “PATCH” 不被允许。"]` (or the matching method name). `OPTIONS` returns `Allow: GET, HEAD, OPTIONS`.
- **Proof.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs capture --click '#sidebarToggle' --text .cursor/skills/verify-nuts/artifacts/strategies/list.txt --screenshot .cursor/skills/verify-nuts/artifacts/strategies/list.png`. Both artifacts show `验证策略样例` and `YUFU 量化`.

## Gotchas

- `StrategyViewSet` includes list, retrieve, and create only. There is no strategy edit or delete control in the console. A 405 is the result of update and delete. Do not report a pass by skipping those calls.
- `#textarea` must be a JSON string such as `{"specVersion":"v0.1.0","parameters":[]}`. An empty specification returns 400 `值必须是有效的 JSON 数据。` The API field is `binary` JSON, so the POST body sends that text as a string, which is what the textarea does.
- Names are unique. A second create of `验证策略样例` fails. Do not rename the fixture to hide a dirty database; drop the verify-nuts volume and start again.
- The list request is async. Wait for `验证策略样例`, not for the hash change alone.
- A signed-out visit to `#/strategy/list` gets 401, the axios interceptor sends the browser to `#/login`, and the page toasts `无法获取策略列表数据`. Sign in before opening the list.
- `新增策略` is a button inside a link. Click the button name `新增策略`.
- Sidebar icons set `aria-label` from the icon name. The 策略 link's accessible name is `graph up 策略`, 机器人 is `cpu 机器人`, and 接入 is `key 接入`. The visible text is still 策略, 机器人, and 接入.
