---
name: review
description: "在 We-Hack-Studio/nuts（坚果量化控制台，Vue + Django）的 PR 或分支已经就绪、请人合并之前使用。按本仓库的 pytest、CI 和 /verify-nuts 做合并前审查，不合并代码。"
---

# 审查坚果量化

审查 We-Hack-Studio/nuts（坚果量化）相对 `master` 的改动。控制台是 Vue，接口是 Django / DRF。在 Cursor 里把自定义模式设为 `review`（本目录名），或在对话里要求审查已经就绪、还没请人合并的 PR 或分支时，按本文件做完再停。

产出是给人看的中文结论。人明确同意之前，到此为止：不合并，不向 `master` 推送，不代人执行 `gh pr merge`。审查过程中不改产品代码和业务代码。

从仓库根目录工作。先取合并基线再读 diff：

```bash
git fetch origin master
git diff --stat origin/master...HEAD
git diff origin/master...HEAD
git log --oneline origin/master..HEAD
```

工作区还有未提交改动时，同时读 `git diff` 和 `git diff --cached`，并在结论里写明审查的是工作区而不是已推送的分支。

## 要套用的做法

按下面这些技能的规则做判断。引用技能名，并写明它改变了哪一个判断。不要把上游 pstack 技能正文抄进仓库或审查记录。

- `/blast-radius`：找出这次改动会在别处弄坏什么。多数看起来危险的改动，安全与否取决于一条事实。把时间花在这条事实上。用运行证明它；口头说明、只指到某行、或只走查「失败路径走不到」都还不算证明。给结论时写清：它做了什么（含 diff 没写明的行为）、这条安全事实（已用运行证明，或未证明）、已证实的风险、已排除的风险、合并前最便宜的一次检查。已排除的风险要有 `file:line`，或写明搜过什么、没有匹配。不要编造调用方。
- `/principle-prove-it-works`：绿的编译、绿的 lint、作者说「我测过」，都不算行为已经成立。要有一条真实命令、一条用户走通的路径，或一份留下来的结果。命令、退出码和结果路径写进结论。
- `/principle-test-behavior-not-implementation`：测试断言调用方能观察到的行为。弄坏这个行为时测试应失败；只改内部实现、可观察结果不变时测试应继续通过。期望值来自需求。不要用被测代码再算一遍期望值。
- `/verify-nuts`：本仓库的正式端到端验收，正文在 `.cursor/skills/verify-nuts/SKILL.md`。compose 项目名是 `verify-nuts`。用户能点到的登录、策略、凭证、机器人，以及回测这条已知缺口，都按该技能验收。

`/blast-radius` 的把握分五档，报告安全事实停在哪一档：你这么说；你指到 `file:line`；你走查后失败路径走不到；你跑了会大声失败的测试或脚本；你在运行着的应用里复现了。前三档写成未证明。后两档才是用运行证明。

## 1. 测试有没有覆盖新行为

先回答：新的或改过的行为有没有单元测试或集成测试，覆盖够不够。够的标准只有一条：新行为被一条测试练到，功能坏了这条测试会失败。本仓库没有覆盖率百分比门槛，不要自造一个。

### 测试实际放在哪

pytest 从仓库根目录收集，配置在 `pyproject.toml` 的 `[tool.pytest.ini_options]`：

- `DJANGO_SETTINGS_MODULE = config.settings.test`
- `python_files = tests.py test_*.py`
- `norecursedirs = frontend`
- `addopts = --reuse-db --cov=yufuquant --cov-report html`

`config/settings/test.py` 使用 sqlite `:memory:`，密码哈希是 MD5，缓存和邮件都在内存里。这是测试配置。

测试文件：

- `yufuquant/users/tests/test_views.py`：用户接口；登录是 `@pytest.mark.django_db` 函数 `test_login`，打 `api:login`（`POST /api/v1/auth/login/`）
- `yufuquant/strategies/tests/test_views.py`
- `yufuquant/credentials/tests/test_views.py`
- `yufuquant/robots/tests/test_views.py`
- `yufuquant/robots/tests/test_serializers.py`
- `yufuquant/robots/tests/test_signals.py`
- `yufuquant/robots/tests/test_tasks.py`（`make_asset_record_snaps` 与 `AssetRecordSnap`）
- `yufuquant/core/tests/test_views.py`、`yufuquant/core/tests/test_serializers.py`
- `yufuquant/streams/tests.py`（包根下的 `tests.py`，不是 `tests/` 目录）
- `yufuquant/conftest.py` 提供 `api_client`（DRF `APIClient`）
- factory 在各 app 的 `tests/factories.py`。`yufuquant/exchanges/tests/` 只有 factory，没有 `test_*.py`

两种写法都算本仓库的测试：`django-test-plus` 的 `APITestCase`（`self.get` / `self.post`、`self.response_200` / `401` / `403` / `404`、`self.login`、`self.reverse("api:...")`），以及带 `api_client` 的 pytest 函数。调用方能看到的结果是状态码、响应字段、再次查到的数据库行、任务写出的快照、streams 对 topic 的分类。新测试断言这些。`test_me` 把整份响应和 `UserSerializer` 的输出比较，这是已有写法；审查不重写旧测试。新测试不要用被测序列化器再生成期望值。

`frontend/package.json` 的 scripts 只有 `serve`、`build`、`lint`。没有前端单测命令，CI 也不跑前端测试。控制台行为的可失败检查是 `/verify-nuts`，记在第 2 问。不要因为没有 `npm test` 另造覆盖率门槛。Django 行为仍要有 pytest。

### 命令

与 CI 相同，在仓库根目录、Python 3.8 上执行。`python --version` 不是 3.8 时，这次结果不能当成 CI 结果。CI 的 `python` 由 `actions/setup-python` 的 `python-version: "3.8"` 提供。

依赖还没装时，按 `.github/workflows/continuous.yml` 的安装步骤：

```bash
python -m pip install "poetry==1.1.15"
poetry env use python
poetry run pip install "pip==24.0" "setuptools==70.3.0"
poetry install
```

然后跑 CI 的四条检查：

```bash
poetry run mypy .
poetry run flake8
poetry run black . --check
poetry run pytest
```

`poetry run pytest` 会带上 addopts，不需要再手写 `--reuse-db` 或 `--cov`。HTML 报告写到 `htmlcov/`（已被 `.gitignore` 忽略）。按改动的 app 跑子集，确认新测试会执行：

```bash
poetry run pytest yufuquant/users/tests/test_views.py
poetry run pytest yufuquant/strategies/tests/test_views.py
poetry run pytest yufuquant/credentials/tests/test_views.py
poetry run pytest yufuquant/robots/tests/test_views.py
poetry run pytest yufuquant/robots/tests/test_paper_gate.py
poetry run pytest yufuquant/robots/tests/test_serializers.py
poetry run pytest yufuquant/robots/tests/test_signals.py
poetry run pytest yufuquant/robots/tests/test_tasks.py
poetry run pytest yufuquant/core/tests
poetry run pytest yufuquant/streams/tests.py
```

pytest-django 优先使用环境变量 `DJANGO_SETTINGS_MODULE`，它压过 `pyproject.toml`。跑 pytest 时这个变量必须未设置，或等于 `config.settings.test`。`.envs/.local/.django` 把它设成 `config.settings.local`，那是 compose 的 Postgres。不要在未覆盖该变量时于 django 容器里执行 `pytest`。本机没有 Python 3.8、只有本地 django 镜像时，用这一条（镜像 `compose/local/django/Dockerfile` 是 `python:3.8`，并且安装了含 pytest 的 dev 依赖；生产镜像带 `--no-dev`，不要用它跑测试）：

```bash
docker compose -f local.yml exec -T -e DJANGO_SETTINGS_MODULE=config.settings.test django pytest
```

### 覆盖率

`[tool.coverage.run]` 打开 `branch = true`，并写了 `source = ["."]` 与 omit：`manage.py`、`yufuquant/settings/*`、`yufuquant/scripts/*`、`*/migrations/*`。addopts 里的 `--cov=yufuquant` 把这次测量范围定为包 `yufuquant`；`branch`、omit 和 report 仍读 `[tool.coverage.*]`。`[tool.coverage.report]` 有 `show_missing = true` 和 `skip_covered = true`。`pyproject.toml` 和 `setup.cfg` 都没有 `fail_under`。覆盖率数字不会让 CI 变红。读 `htmlcov/` 只用来找没有被练到的新分支。本仓库没有用来判定通过的覆盖率百分比。

按 `/principle-test-behavior-not-implementation` 看新增或改过的测试：弄坏调用方能看到的结果时它会不会失败。会，才算够。pytest 全绿而断言钉在内部调用顺序上，不够。

没有新测试时，写明属于哪一种，还是合并阻断项：

- 只改文档（`docs/`、`README.md`、`mkdocs.yml`、`.ai/` 里的说明）且运行时代码没变：可以没有新测试。
- 只改 `.cursor/skills/` 且不改产品行为：可以没有产品测试。脚本行为变了，就跑那个脚本，这是第 2 问的验收。
- 只改锁文件（`poetry.lock`、`frontend/package-lock.json`、`frontend/yarn.lock`、`.cursor/skills/verify-nuts/package-lock.json`）且没有别的行为改动：可以不新增测试。`poetry.lock` 仍要跑上面的 `poetry run pytest`，因为 CI 安装的就是这把锁。`compose/local/node/Dockerfile` 只复制 `frontend/package.json` 再 `npm install`，所以只改前端两把锁、不改 `package.json`，镜像构建不会跟着变；结论里写上这条。
- 其余新的或改过的产品行为没有一条会失败的测试：合并阻断项。交易所 app 目前没有 `test_*.py`，改了 `yufuquant/exchanges` 的行为却没补测试，同样是阻断项，不要把「原来就没有测试文件」写成已经覆盖。

## 2. 用户路径有没有走 /verify-nuts

先回答：这次改动碰到的用户路径，有没有用 `/verify-nuts` 做过验收。不适用就写原因。跳过这一问不算审查完成。

读 `.cursor/skills/verify-nuts/SKILL.md` 和 `.cursor/skills/verify-nuts/features/README.md`，再按对应的 feature 文件操作。验收步骤以那些文件为准。

改动碰到下面任一处时，必须自己跑，或引用同一次分支上已经留下的证据。证据要能对上这次 diff：

| 用户路径 | 代码 | feature 文件 |
| --- | --- | --- |
| 登录 | `frontend/src/views/LoginView.vue`、`frontend/src/api/loginApi.js`、`yufuquant/users/`、`POST /api/v1/auth/login/` | `features/login.md` |
| 策略 | `frontend/src/views/Strategy*.vue`、`frontend/src/api/strategy.js`、`yufuquant/strategies/`、`/api/v1/strategies/` | `features/strategies.md` |
| 凭证 / 接入 | `frontend/src/views/CredentialView.vue`、`frontend/src/components/Credential*.vue`、`frontend/src/api/credential.js`、`yufuquant/credentials/`、`/api/v1/credentials/` | `features/credentials.md` |
| 机器人 | `frontend/src/views/Robot*.vue`、`frontend/src/components/Robot*.vue`、`frontend/src/components/robot-console/`、`frontend/src/api/robot.js`、`yufuquant/robots/`、`/api/v1/robots/`、`yufuquant/streams/`（`ws/v1/streams/`） | `features/robots.md` |
| 回测 | 只有本次改动声称实现了回测时才纳入 | `features/backtest.md` |

共享控制台也会碰到上述路径：`frontend/src/router/index.js`、`frontend/src/components/SideBar.vue`、`frontend/src/components/TopBar.vue`、`frontend/src/axiosService.js`、`frontend/src/store/`、`frontend/src/main.js`、`frontend/public/config.example.js`。改了这些，就跑实际受影响的 feature，并写明为什么是这几条。`GET /api/v1/exchanges/` 被 doctor 和接入使用；改了交易所列表，至少跑 doctor，凭证页面的行为变了再跑 `features/credentials.md`。

路由以 `frontend/src/router/index.js` 为准（hash 模式）：`/#/login`、`/#/robot/list`、`/#/robot/create`、`/#/robot/:id`、`/#/strategy/list`、`/#/strategy/add`、`/#/strategy/:id`、`/#/credential`。接入页是 `CredentialView.vue`。`ConnectView.vue` 没有注册进这个路由。接口注册在 `config/api_router.py`：`users`、`robots`、`strategies`、`exchanges`、`credentials`，另加 `auth/login/` 与 `auth/logout/`。没有 `backtests`。

从仓库根目录按顺序跑。`COMPOSE_PROJECT_NAME=verify-nuts`。8000 或 8080 上如果已经有不是这次启动的栈，停手，不要关那个栈。

```bash
bash .cursor/skills/verify-nuts/scripts/launch.sh
bash .cursor/skills/verify-nuts/scripts/doctor.sh
npm install --prefix .cursor/skills/verify-nuts
npx --prefix .cursor/skills/verify-nuts playwright install chromium
node .cursor/skills/verify-nuts/scripts/browser.mjs open http://127.0.0.1:8080/#/login
bash .cursor/skills/verify-nuts/scripts/cleanup.sh
```

`doctor.sh` 退出码 0 且输出 `doctor: ok` 之后才按 feature 文件驱动。上面的 `open` 只是登录页入口；后续点击、填写和断言以该 feature 文件里的命令为准。证据目录是 `.cursor/skills/verify-nuts/artifacts/` 加 feature 文件名（不含扩展名）：`login`、`strategies`、`robots`、`credentials`、`backtest`。例如登录页文本写到 `.cursor/skills/verify-nuts/artifacts/login/`。控制台证据要有页面文本和截图；有写入时再加控制台所用的 GET（`GET /api/v1/strategies/`、`GET /api/v1/robots/` 或 `GET /api/v1/credentials/`）。结论里引用这些路径。不要把 `.cursor/skills/verify-nuts/.run/token`、交易所密钥、secret、passphrase 抄进结论。跑完执行 `cleanup.sh`。

回测目前没有界面，`GET /api/v1/backtests/` 返回 404。`features/backtest.md` 记录的就是这个缺口：打开 `http://127.0.0.1:8080/#/backtest` 看不到回测，以及

```bash
curl -sS -o .cursor/skills/verify-nuts/artifacts/backtest/api.json -w '%{http_code}' http://127.0.0.1:8000/api/v1/backtests/
```

状态是 404。本次改动没有声称实现回测时，这个 404 不是回归，不要因为没做回测而阻断合并；第 2 问写明「未实现，且本次没有声称实现」。本次声称实现了回测时，按 `features/backtest.md` 驱动，404 和缺失页面就是没有交付，这是合并阻断项。不要打开策略列表或机器人列表，然后把回测写成已通过。

下面这些情况第 2 问适用性要写原因，而不是留空：

- 文档、锁文件、或与登录 / 策略 / 凭证 / 机器人 / 回测无关的后端改动：写明没有用户路径。Celery 周期、信号、序列化器若改变了用户能读回的数据，第 1 问的 pytest 仍要跑；控制台点不到的路径，写明为什么不启动 compose。
- 只改 `.cursor/skills/verify-nuts/` 的脚本或 feature 步骤：跑被改的脚本（launch、doctor、受影响的 feature、cleanup）并引用输出。只改本审查技能或不会改变命令的说明文字：写明没有产品用户路径，不启动 compose。
- 只改 `frontend/src/views/Account.vue`（路由 `/#/account`）：五份 feature 都不覆盖账户页。写明这一点。账户页有可见行为变化时，用 browser.mjs 打开该路由并留下 `artifacts/` 证据，同时说明这不是五份 feature 里的某一条。

按 `/principle-prove-it-works`，CI 里绿的 `poetry run pytest` 不能代替控制台验收。这次改动要求跑 `/verify-nuts` 时，结论里要有 `doctor: ok` 和对应 `artifacts/` 路径。缺任何一件，验收未证明，这是合并阻断项。

## 密钥和 CI

这两项的结果写进「结论」，不单独再开一问。

读完整份 `git diff origin/master...HEAD`。新出现的私钥、`ghp_` / `github_pat_` / `AKIA`、交易所 API key、生产口令、token，是合并阻断项。结论里写文件路径，不写密钥值。下面这些是仓库里已有的开发夹具，内容没被改成新的高熵值时，不要当成这次泄漏：`config/settings/test.py` 的测试 `SECRET_KEY`、`yufuquant/scripts/db/_init_superuser.py` 的种子超级用户、`.envs/.local/.django` 和 `.envs/.local/.postgres` 里已提交的本地变量。

CI 在 `.github/workflows/continuous.yml`，`on: [ push ]`。job `ci` 跑在 `ubuntu-24.04`，Python 3.8。工作流注释写明 `ubuntu-latest` 是 Ubuntu 26.04，没有 Python 3.8 构建。Poetry 固定 `poetry==1.1.15`。缓存未命中时才安装依赖，并先执行 `poetry run pip install "pip==24.0" "setuptools==70.3.0"`（注释：setuptools>=71 与锁里的 packaging 20.4 不兼容，pip>=24.1 拒绝 celery 4.4.7 的 metadata）。然后是 `poetry run mypy .`、`poetry run flake8`、`poetry run black . --check`、`poetry run pytest`。

job `cd-dev` 仅在 `github.ref == 'refs/heads/dev'` 时运行。审查目标是 `master` 时，不要等 `cd-dev`，也不要把它没跑写成失败。

CI 和镜像实际使用的 Python 是 3.8：工作流、`setup.cfg` 里 mypy 的 `python_version`、`pyproject.toml` 里 black 的 `target-version`、`compose/local/django/Dockerfile`、`compose/dev/django/Dockerfile`、`compose/production/django/Dockerfile` 都是 3.8。`pyproject.toml` 的 `python = ">=3.7,<4"` 宽于 CI。这次 diff 没改工作流时，不要把「还停在 3.8」写成缺陷。diff 改了工作流时，Python 3.8 以及 `pip==24.0`、`setuptools==70.3.0` 这些固定版本是会让安装失败的事实，按 `/blast-radius` 用一次真实安装或一次 Actions 日志证明。

用该分支 head SHA 上的 Actions 记录核对 job `ci`。记录对不上这次提交，或分支还没推送，就在 Python 3.8 上跑上一节的四条命令，并把输出当作证据。`ci` 失败时，对照 `master` 上最近一次运行：失败来自这次 diff，是合并阻断项；`master` 上同样失败且 diff 没碰到那段，写明这一点，并仍然列出失败的 step 名。

前端 diff 可以额外跑 `package.json` 里存在的 lint（CI 不跑它，所以它不是 CI 门槛）：

```bash
npm run lint
```

在 `frontend/` 目录执行。

## 3. 爆炸范围和能不能合并

给人看的正文用中文，并且只使用下面这个编号列表，标题逐字如此：

1. 结论
2. 爆炸范围
3. 需要对方决定的事项

### 1. 结论

列出阻断项，并写明是否建议合并。阻断项包括：新行为没有会失败的测试（且不属于上一节允许的文档 / 技能 / 锁文件）；该走 `/verify-nuts` 的用户路径没有证据；diff 里有新的密钥；job `ci` 因这次 diff 失败；安全事实未证明，而改动碰到登录、策略、凭证、机器人、回测或共享控制台。没有阻断项且安全事实已经用运行证明时，写建议合并。建议合并仍然等人决定。

### 2. 爆炸范围

按 `/blast-radius` 写这五块：

- 它做了什么，含 diff 没有写明的行为。
- 那一条安全事实。写明停在五档中的哪一档。已证明时贴命令和输出要点。未证明时直接写未证明。
- 已证实的风险：怎么坏、`file:line`、可能性、后果、怎么检查。
- 已排除的风险：检查过什么，为什么可以放下。
- 合并前最便宜的一次检查：一条现成的 pytest、一条 feature 驱动，或一次 CI step。审查时不往仓库里提交一次性脚本。

共享面上优先看这些会波及别处的点：`config/api_router.py`、`config/urls.py` 的 `/api/v1/`、`config/routing.py` 的 `ws/v1/streams/`、`yufuquant/core` 的异常处理、`frontend/src/router/index.js` 与 `SideBar.vue`。机器人定时任务只被 `yufuquant/robots/tests/test_tasks.py` 覆盖，控制台 feature 不会替它证明。

### 3. 需要对方决定的事项

第一项永远是：是否批准把这个分支合并进 `master`。本技能不合并。还有别的必须由人拍板的事就接着写，例如这次是否把回测留在已知未实现状态、前端没有单测是否接受只靠 `/verify-nuts`。没有别的事项时，写明合并与否是唯一要人决定的事。
