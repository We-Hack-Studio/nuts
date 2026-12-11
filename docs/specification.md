

# 坚果量化策略规范

## 简介

坚果量化策略规范旨在建立一套标准的数字货币量化交易策略描述文档规范，使任何符合该规范的策略均可接入坚果量化交易系统。策略描述文档格式当前仅支持 JSON，后续将支持 YAML。

## 版本

该规范目前处于 draft 状态，仅在坚果量化交易系统内部使用，并可能根据实际情况引入不兼容改善。

## 内容

### 顶层属性

**策略描述文档**是一个 JSON 对象，该对象有以下**顶层属性**：

## 顶级属性

| 属性名               | 说明                          |
| -------------------- | ----------------------------- |
| version              |                               |
| specificationVersion | 规格版本，当前最新版本为 v1.0 |
| desription           | 描述信息                      |
| parameters           | 策略参数对象                  |

## 策略参数列表

**策略参数列表**是一个 JSON 列表，列表的每一项均为**策略参数对象**。

## 策略参数对象

**策略参数对象**描述了策略的某项参数，它有以下属性：

| 属性名      | 说明                                                         |
| ----------- | ------------------------------------------------------------ |
| code        | 参数编码                                                     |
| name        | 用于显示的名称                                               |
| type        | 参数类型，支持 integer、float、decimal、enum、string         |
| description | 参数说明信息。                                               |
| default     | 参数默认值                                                   |
| editable    | 是否允许修改此参数                                           |
| items       | 一个 JSON 列表，列表每一项均为一个**参数枚举对象**。当参数类型为 enum 时必须，其余类型忽略。 |
| group       | 参数所属的组                                                 |

### 参数枚举对象

**参数枚举对象**描述了参数为 enum 类型时每项的枚举信息，它有以下属性：

| 属性名  |      | 说明   |
| ------- | ---- | ------ |
| value   |      | 存储值 |
| display |      | 展示值 |

## 示例

```json
{
   "version":"v0",
   "specicationVersion":"v1.0",
   "description":"",
   "parameters":[
      {
         "code":"entry_price",
         "name":"入场价格",
         "type":"float",
         "description":"",
         "default":null,
         "editable":true
      },
      {
         "code":"exit_price",
         "name":"出场价格",
         "type":"float",
         "description":"",
         "default":null,
         "editable":true
      },
      {
         "code":"direction",
         "name":"方向",
         "type":"enum",
         "description":"入场方向。如果是现货，做空表示先卖出资产再低价买回。",
         "default":null,
         "editable":true,
         "items":[
            {
                "value":1,
                "display":"做多"
            },
            {
                "value":-1,
                "display":"做空"
            }
         ]
      },
      {
         "code":"amount",
         "name":"数量",
         "type":"float",
         "description":"订单数量，必须 >0",
         "default":null,
         "editable":true
      }
   ]
}
```

示例文件 `yufuquant/scripts/fake/strategy-specification.json` 是指定价格策略。示例文件 `yufuquant/scripts/fake/close-breakout-specification.json` 是只做多的收盘突破策略。示例文件 `yufuquant/scripts/fake/close-breakdown-specification.json` 是只做空的收盘跌破策略。示例文件 `yufuquant/scripts/fake/close-fade-specification.json` 是收盘反向策略。

## 控制台回测

控制台用策略参数做回测，不另建一套策略语言，也不连接交易所。可运行的规范是指定价格、收盘突破、收盘跌破或收盘反向。规范有 `lookback`、`exit_lookback` 和 `amount`，没有 `trade_side`、也没有 `fade` 时，是收盘突破。有 `trade_side`，同时有 `lookback`、`exit_lookback` 和 `amount`，没有 `fade` 时，仍是收盘跌破。有 `fade`，并且有 `lookback`、`exit_lookback` 和 `amount` 时，是收盘反向，包括同时有 `trade_side`。`lookback`、`exit_lookback`、`amount`、`trade_side` 或 `fade` 与 `entry_price`、`exit_price`、`direction` 同时出现时不能回测。只有 `trade_side` 或只有 `fade`，没有 `lookback`、`exit_lookback` 和 `amount` 时也不能回测。

策略参数里要有 `entry_price`、`exit_price`、`direction` 和 `amount`。`direction` 为 `1` 时做多：收盘价小于等于入场价时按入场价买入，之后收盘价大于等于出场价时按出场价卖出。`direction` 为 `-1` 时做空，两个比较方向相反。同一笔回测可以在平仓后再次进场。

请求没有带 K 线时，指定价格策略使用内置样例收盘价。调用方也可以传入 `[{ "time": "...", "close": 100 }]`。成交规则是收盘价穿过限价，成交价用限价。结果里的 `fill_rule` 是 `close_crosses_limit`。

### 收盘突破

收盘突破只做多，没有 `direction`。参数编码是 `lookback`、`exit_lookback` 和 `amount`。`stop_pct` 可以省略。当前这根 K 线的收盘价不进入比较窗口。

`lookback` 和 `exit_lookback` 是大于 0 的整数。下标 `i` 满足 `i >= lookback` 才允许进场。下标 `i` 满足 `i >= exit_lookback` 才允许按新低出场。前面不够长的部分不是错误，也不产生信号。

空仓且收盘价大于前 `lookback` 根收盘价的最大值时，按该收盘价买入 `amount`。等于最大值不进场。持仓且收盘价小于前 `exit_lookback` 根收盘价的最小值时，按该收盘价卖出。等于最小值不出场。

`stop_pct` 省略、为 null 或空字符串时不止损。填写时它是大于 0 的百分比。止损价是入场价乘以 `1 - stop_pct / 100`。收盘价小于等于止损价时按该收盘价卖出，不按止损价成交。

同一根 K 线先判断出场，再判断进场。成交价是触发信号的收盘价。结果里的 `fill_rule` 是 `triggering_close`。

请求没有带 K 线时，收盘突破使用另一组内置样例。`lookback` 为 3、`exit_lookback` 为 2、`amount` 为 1 且不止损时，样例在 2024-02-04 以 103 进场，在 2024-02-07 以 104 出场。

```json
{
  "specificationVersion": "v1.0",
  "description": "收盘价向上突破近期最高价时做多，跌破近期最低价或触及止损时平仓。",
  "parameters": [
    {
      "code": "lookback",
      "name": "回看根数",
      "type": "integer",
      "description": "入场比较的前序收盘价根数，必须是大于 0 的整数。当前 K 线不计入窗口。",
      "default": 3,
      "editable": true
    },
    {
      "code": "exit_lookback",
      "name": "出场回看",
      "type": "integer",
      "description": "按新低出场时比较的前序收盘价根数，必须是大于 0 的整数。当前 K 线不计入窗口。",
      "default": 2,
      "editable": true
    },
    {
      "code": "amount",
      "name": "数量",
      "type": "float",
      "description": "订单数量，必须 >0",
      "default": 1,
      "editable": true
    },
    {
      "code": "stop_pct",
      "name": "止损百分比",
      "type": "float",
      "description": "止损百分比。省略或 null 表示不止损。",
      "default": null,
      "editable": true
    }
  ]
}
```

### 收盘跌破

收盘跌破是收盘突破的做空镜像。示例文件 v1 只做空。参数编码是 `lookback`、`exit_lookback`、`amount` 和 `trade_side`。`stop_pct` 可以省略。没有 `trade_side`、也没有 `fade` 的 `lookback`、`exit_lookback`、`amount` 仍是只做多的收盘突破。加上 `trade_side`、没有 `fade` 时是收盘跌破。有 `fade` 时是收盘反向。这些编码和 `entry_price`、`exit_price`、`direction` 同时出现时不能回测。

请求参数里 `trade_side` 为 `short` 时做空。省略、null、空字符串或 `long` 按做多规则进场和出场，保存下来的参数里没有 `trade_side`。创建回测时先并入规范默认值。示例文件的默认值是 `short`，请求不带该字段时仍做空。

当前这根 K 线的收盘价不进入比较窗口。`lookback` 和 `exit_lookback` 是大于 0 的整数。下标 `i` 满足 `i >= lookback` 才允许进场。下标 `i` 满足 `i >= exit_lookback` 才允许按新高出场。前面不够长的部分不是错误，也不产生信号。

空仓且收盘价小于前 `lookback` 根收盘价的最小值时，按该收盘价卖出 `amount`。等于最小值不进场。持仓且收盘价大于前 `exit_lookback` 根收盘价的最大值时，按该收盘价买回。等于最大值不出场。

`stop_pct` 省略、为 null 或空字符串时不止损。填写时它是大于 0 的百分比。止损价是入场价乘以 `1 + stop_pct / 100`。收盘价大于等于止损价时按该收盘价买回，不按止损价成交。

同一根 K 线先判断出场，再判断进场。成交价是触发信号的收盘价。结果里的 `fill_rule` 是 `triggering_close`。盈亏是入场价减出场价，再乘以 `amount`。

请求没有带 K 线时，收盘跌破使用另一组内置样例。`lookback` 为 3、`exit_lookback` 为 2、`amount` 为 1、`trade_side` 为 `short` 且不止损时，样例在 2024-03-04 以 97 进场，在 2024-03-07 以 96 出场，盈亏为 1。

```json
{
  "specificationVersion": "v1.0",
  "description": "收盘价跌破近期最低价时做空，创近期新高或触及止损时平仓。",
  "parameters": [
    {
      "code": "lookback",
      "name": "回看根数",
      "type": "integer",
      "description": "入场比较的前序收盘价根数，必须是大于 0 的整数。当前 K 线不计入窗口。",
      "default": 3,
      "editable": true
    },
    {
      "code": "exit_lookback",
      "name": "出场回看",
      "type": "integer",
      "description": "按新高出场时比较的前序收盘价根数，必须是大于 0 的整数。当前 K 线不计入窗口。",
      "default": 2,
      "editable": true
    },
    {
      "code": "amount",
      "name": "数量",
      "type": "float",
      "description": "订单数量，必须 >0",
      "default": 1,
      "editable": true
    },
    {
      "code": "stop_pct",
      "name": "止损百分比",
      "type": "float",
      "description": "止损百分比。省略或 null 表示不止损。",
      "default": null,
      "editable": true
    },
    {
      "code": "trade_side",
      "name": "方向",
      "type": "enum",
      "description": "v1 只做空。short 表示收盘跌破。",
      "default": "short",
      "editable": true,
      "items": [
        {
          "value": "short",
          "display": "做空"
        }
      ]
    }
  ]
}
```

### 收盘反向

收盘反向在收盘价创近期极值时反向开仓。参数编码是 `lookback`、`exit_lookback`、`amount` 和 `fade`。`trade_side` 和 `stop_pct` 可以同时出现。有 `fade`，并且有 `lookback`、`exit_lookback` 和 `amount` 时，是收盘反向，包括同时有 `trade_side`。有 `trade_side`、`lookback`、`exit_lookback` 和 `amount`，没有 `fade` 时，仍是收盘跌破。这些编码和 `entry_price`、`exit_price`、`direction` 同时出现时不能回测。只有 `fade`，没有 `lookback`、`exit_lookback` 和 `amount` 时也不能回测。

`fade` 的运行值只能是 `close`。请求里没有 `fade` 时，不是收盘反向。`fade` 不是 `close` 时，回测拒绝参数。`null`、空字符串、`true`、`1` 和字符串 `fade` 都不是合法值。

`trade_side` 为 `long`，或省略、为 null、为空字符串时，做多。`short` 时做空。保存下来的参数始终包含 `trade_side`。做多保存为 `long`。创建回测时先并入规范默认值。示例文件的 `trade_side` 默认是 `long`，`fade` 默认是 `close`。请求不带这两个字段时，仍按收盘反向做多。

当前这根 K 线的收盘价不进入比较窗口。`lookback` 和 `exit_lookback` 是大于 0 的整数。下标 `i` 满足 `i >= lookback` 才允许进场。下标 `i` 满足 `i >= exit_lookback` 才允许按极值出场。前面不够长的部分不是错误，也不产生信号。止损不受出场回看长度限制。下标小于 `exit_lookback` 时，止损仍可以出场。

做多时空仓且收盘价小于前 `lookback` 根收盘价的最小值时，按该收盘价买入 `amount`。等于最小值不进场。持仓且收盘价大于前 `exit_lookback` 根收盘价的最大值时，按该收盘价卖出。等于最大值不出场。

做空时空仓且收盘价大于前 `lookback` 根收盘价的最大值时，按该收盘价卖出 `amount`。等于最大值不进场。持仓且收盘价小于前 `exit_lookback` 根收盘价的最小值时，按该收盘价买回。等于最小值不出场。

`stop_pct` 省略、为 null 或空字符串时不止损。填写时它是大于 0 的百分比。做多止损价是入场价乘以 `1 - stop_pct / 100`。收盘价小于等于止损价时按该收盘价卖出。做空止损价是入场价乘以 `1 + stop_pct / 100`。收盘价大于等于止损价时按该收盘价买回。两种方向都按触发信号的收盘价成交。

同一根 K 线先判断出场，再判断进场。结果里的 `fill_rule` 是 `triggering_close`。做多盈亏是出场价减入场价，再乘以 `amount`。做空盈亏是入场价减出场价，再乘以 `amount`。做多时现金不足以按收盘价买入 `amount` 则跳过进场。做空不检查现金。

请求没有带 K 线时，收盘反向使用另一组内置样例。`lookback` 为 3、`exit_lookback` 为 2、`amount` 为 1、`trade_side` 为 `long`、`fade` 为 `close` 且不止损时，样例在 2024-04-04 以 99 进场，在 2024-04-06 以 103 出场，盈亏为 4。`final_equity` 为 10004。`trade_count` 为 1。`open_position` 为空。`price_source` 为 `sample`。

```json
{
  "specificationVersion": "v1.0",
  "description": "收盘价创近期新低时做多，创近期新高或触及止损时平仓。trade_side 为 short 时收盘价创近期新高做空，创近期新低或触及止损时买回。",
  "parameters": [
    {
      "code": "lookback",
      "name": "回看根数",
      "type": "integer",
      "description": "入场比较的前序收盘价根数，必须是大于 0 的整数。当前 K 线不计入窗口。",
      "default": 3,
      "editable": true
    },
    {
      "code": "exit_lookback",
      "name": "出场回看",
      "type": "integer",
      "description": "按新高出场时比较的前序收盘价根数，必须是大于 0 的整数。当前 K 线不计入窗口。",
      "default": 2,
      "editable": true
    },
    {
      "code": "amount",
      "name": "数量",
      "type": "float",
      "description": "订单数量，必须 >0",
      "default": 1,
      "editable": true
    },
    {
      "code": "stop_pct",
      "name": "止损百分比",
      "type": "float",
      "description": "止损百分比。省略或 null 表示不止损。",
      "default": null,
      "editable": true
    },
    {
      "code": "trade_side",
      "name": "方向",
      "type": "enum",
      "description": "long 表示收盘创新低做多，short 表示收盘创新高做空。",
      "default": "long",
      "editable": true,
      "items": [
        {
          "value": "long",
          "display": "做多"
        },
        {
          "value": "short",
          "display": "做空"
        }
      ]
    },
    {
      "code": "fade",
      "name": "反向",
      "type": "enum",
      "description": "close 表示收盘价创极值后反向开仓。",
      "default": "close",
      "editable": true,
      "items": [
        {
          "value": "close",
          "display": "收盘反向"
        }
      ]
    }
  ]
}
```

