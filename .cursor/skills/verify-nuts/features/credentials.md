# Credentials

Credentials lets a signed-in admin bind an exchange API key from the 接入 page and see the masked key in the list. The API stores the key. It does not call the exchange.

## Sub-features

- `credential-open` shows `绑定交易所凭据` and the exchanges from `init_db`.
- `credential-bind` saves a note, key, and secret for one exchange.
- `credential-live-reuse` refuses a live 币安 credential that reuses that test-net API key.
- `credential-list` shows the note and a masked key after submit.
- `credential-unbind` removes that card.

## How to get to it (user POV)

- Choose `接入` in the sidebar. Its accessible name is `key 接入`.
- Open `http://127.0.0.1:8080/#/credential`.

## Driving it with browser.mjs

Preconditions:

- `doctor` prints `doctor: ok`.
- The browser profile is signed in as `admin`.
- No credential note is `verify-nuts-fake`.
- Use a fake key. Do not type a real exchange key.

- **Open 接入.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/credential` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 绑定交易所凭据`. The exchange select includes `币安`.
- **Fill the fake test-net credential.** Choose `币安` in `#id_exchange` and check `测试网`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_exchange' --value 币安`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_note' --value verify-nuts-fake`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_api_key' --value not-a-real-key`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_secret' --value not-a-real-secret`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs click --selector '#id_test_net'`.
- **Bind.** Choose `绑定`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 绑定` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text verify-nuts-fake`. A toast says `交易所凭据绑定成功`, and a card shows the note.
- **Confirm the row.** `GET /api/v1/credentials/` with the saved token returns a row whose `note` is `verify-nuts-fake` and whose `api_key` is masked, not `not-a-real-key`.
- **Proof.** Screenshot the list, not the form. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs capture --click '#sidebarToggle' --text .cursor/skills/verify-nuts/artifacts/credentials/list.txt --screenshot .cursor/skills/verify-nuts/artifacts/credentials/list.png`. The artifacts show `verify-nuts-fake` and `YUFU 量化`, and they do not show `not-a-real-secret`. Take this screenshot before the reuse attempt. A failed bind leaves the typed secret on the form.
- **Refuse a live credential that reuses that key.** Stay on the credential page. The form reset leaves `测试网` unchecked. Choose `币安` again and bind note `verify-nuts-live-reuse` with the same fake key `not-a-real-key` and the same fake secret `not-a-real-secret`. Do not check `测试网`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_exchange' --value 币安`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_note' --value verify-nuts-live-reuse`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_api_key' --value not-a-real-key`, `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector '#id_secret' --value not-a-real-secret`, `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 绑定`, and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 实盘凭证不能和同一用户的测试网凭证共用 API Key。`. The invalid feedback is `formErrors['api_key'][0]` in `frontend/src/components/CredentialForm.vue`. The printed URL hash stays `#/credential`. Do not screenshot the form. Save the console token and confirm the rejected note was not stored. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs save-token` and `curl -fsS -H "Authorization: Token $(cat .cursor/skills/verify-nuts/.run/token)" http://127.0.0.1:8000/api/v1/credentials/ | python3 -c 'import json,sys; body=sys.stdin.read(); raise SystemExit(0 if "verify-nuts-live-reuse" not in body else 1)'`. The command exits 0. `GET /api/v1/credentials/` does not contain `verify-nuts-live-reuse`.

## Gotchas

- `#id_note` is required and the column max length is 30. `verify-nuts-fake` fits.
- The bind request does not contact Binance, Huobi, OKEx, or Bybit. A successful card does not mean the key is valid at an exchange.
- List responses mask `api_key` and `secret`. Assert the mask and the note, not the raw key.
- Do not screenshot the form after the key is typed. The secret is on screen there.
- Update from the card uses `PATCH /api/v1/credentials/<id>/`. Unbind uses `DELETE`. Those are real methods on this viewset, unlike strategies.
- After a successful bind the form sets test net back to unchecked. A second bind that does not check `测试网` is a live credential. The reuse error stays on the form as `formErrors['api_key'][0]`. It is not a success toast.
