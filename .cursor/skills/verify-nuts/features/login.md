# Login

Login lets a user enter the local seed account and land on the robot list. The console does not show a login link in the sidebar. The sign-in form is at `#/login`.

## Sub-features

- `login-open` shows the 坚果量化 sign-in form.
- `login-submit` accepts `admin` / `test123456` and stores `yufuquant:auth-token`.
- `login-land` opens the robot list with the `创建机器人` button.
- `login-reject` keeps the user on the form when the password is wrong.

## How to get to it (user POV)

- Open `http://127.0.0.1:8080/#/login`.
- From any console page, choose `登出` in the top-bar avatar menu. That item only navigates to `#/login`.

## Driving it with browser.mjs

Preconditions:

- `doctor` prints `doctor: ok`.
- The browser profile has no `yufuquant:auth-token`. A fresh `.run/profile` satisfies this.

- **Open the form.** Go to the sign-in page. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/login`. The page shows `坚果量化` and `使用账号密码登录`.
- **Enter the seed account.** Fill the unlabeled username field and the password field. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector 'input[type="text"]' --value admin` and `node .cursor/skills/verify-nuts/scripts/browser.mjs fill --selector 'input[type="password"]' --value test123456`.
- **Submit.** Choose `登录`. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs click --role button --name 登录` and `node .cursor/skills/verify-nuts/scripts/browser.mjs wait-text 创建机器人`. The URL hash is `#/robot/list`.
- **Confirm the token exists without writing it down.** Run `node .cursor/skills/verify-nuts/scripts/browser.mjs save-token`. The command prints `token saved to .run/token` and the file is non-empty. Do not copy it into artifacts.
- **Reject a bad password.** Open the form in a new profile, fill username `admin` and password `wrong-password`, and choose `登录`. The form stays on `#/login` and shows `无法使用提供的认证信息登录。` or the English string `Unable to log in with provided credentials.`
- **Proof.** Capture the robot list after the successful submit. Run `node .cursor/skills/verify-nuts/scripts/browser.mjs capture --click '#sidebarToggle' --text .cursor/skills/verify-nuts/artifacts/login/list.txt --screenshot .cursor/skills/verify-nuts/artifacts/login/list.png`. The artifacts show `创建机器人` and `YUFU 量化`.

## Gotchas

- `登出` does not call `POST /api/v1/auth/logout/` and does not clear `localStorage`. A profile that already has a token is still signed in after that click.
- `#/account` reads `state.user.token`, which login never sets. Opening 账户 throws when it masks the token. Do not use the account page as proof of login.
- The username input has no accessible name. On `#/login` it is the only `input[type="text"]`.
- `NavBar.vue` is not mounted. The login entry in that file is not on screen.
