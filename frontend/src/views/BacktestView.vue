<template>
  <div class="backtest-view mx-sm-2 mx-md-3">
    <h3>回测</h3>
    <p class="text-muted">行情使用内置样例 K 线，不会连接交易所。</p>
    <b-row>
      <b-col md="8">
        <b-card header="新建回测" header-tag="header">
          <b-alert :show="Boolean(errorMessage)" variant="danger">{{ errorMessage }}</b-alert>
          <b-form @submit="onSubmit">
            <b-form-group label="策略：" label-for="id_strategy">
              <b-form-select id="id_strategy" v-model="form.strategy" required>
                <b-form-select-option value="" disabled>请选择策略</b-form-select-option>
                <b-form-select-option
                    v-for="item in strategies"
                    :key="item.id"
                    :value="String(item.id)"
                >{{ item.name }}
                </b-form-select-option>
              </b-form-select>
            </b-form-group>
            <b-alert :show="Boolean(form.strategy) && !runnable" variant="warning">
              该策略规范无法回测。控制台回测运行指定价格策略（入场价格、出场价格、方向、数量）、收盘突破策略（回看根数、出场回看、数量）、收盘跌破策略（回看根数、出场回看、数量、方向）或收盘反向策略（回看根数、出场回看、数量、方向）。
            </b-alert>
            <b-form-group label="交易对：" label-for="id_pair">
              <b-form-input id="id_pair" v-model="form.pair" type="text" required></b-form-input>
            </b-form-group>
            <b-form-group label="初始资金：" label-for="id_initial_capital">
              <b-form-input
                  id="id_initial_capital"
                  v-model="form.initial_capital"
                  type="number"
                  step="any"
                  required
              ></b-form-input>
            </b-form-group>
            <template v-if="strategyKind === 'limit'">
              <b-form-group label="入场价格：" label-for="id_entry_price">
                <b-form-input
                    id="id_entry_price"
                    v-model="form.entry_price"
                    type="number"
                    step="any"
                    required
                ></b-form-input>
              </b-form-group>
              <b-form-group label="出场价格：" label-for="id_exit_price">
                <b-form-input
                    id="id_exit_price"
                    v-model="form.exit_price"
                    type="number"
                    step="any"
                    required
                ></b-form-input>
              </b-form-group>
              <b-form-group label="方向：" label-for="id_direction">
                <b-form-select id="id_direction" v-model="form.direction" required>
                  <b-form-select-option value="" disabled>请选择方向</b-form-select-option>
                  <b-form-select-option
                      v-for="option in directionOptions"
                      :key="option.value"
                      :value="option.value"
                  >{{ option.text }}
                  </b-form-select-option>
                </b-form-select>
              </b-form-group>
              <b-form-group label="数量：" label-for="id_amount">
                <b-form-input
                    id="id_amount"
                    v-model="form.amount"
                    type="number"
                    step="any"
                    required
                ></b-form-input>
              </b-form-group>
            </template>
            <template v-else-if="strategyKind === 'breakout' || strategyKind === 'breakdown' || strategyKind === 'fade'">
              <p v-if="strategyKind === 'fade'" class="text-muted">收盘反向</p>
              <b-form-group label="回看根数：" label-for="id_lookback">
                <b-form-input
                    id="id_lookback"
                    v-model="form.lookback"
                    type="number"
                    step="1"
                    required
                ></b-form-input>
              </b-form-group>
              <b-form-group label="出场回看：" label-for="id_exit_lookback">
                <b-form-input
                    id="id_exit_lookback"
                    v-model="form.exit_lookback"
                    type="number"
                    step="1"
                    required
                ></b-form-input>
              </b-form-group>
              <b-form-group label="数量：" label-for="id_amount">
                <b-form-input
                    id="id_amount"
                    v-model="form.amount"
                    type="number"
                    step="any"
                    required
                ></b-form-input>
              </b-form-group>
              <b-form-group label="止损百分比：" label-for="id_stop_pct">
                <b-form-input
                    id="id_stop_pct"
                    v-model="form.stop_pct"
                    type="number"
                    step="any"
                    placeholder="省略或留空表示不止损"
                ></b-form-input>
              </b-form-group>
              <b-form-group
                  v-if="strategyKind === 'breakdown' || strategyKind === 'fade'"
                  label="方向："
                  label-for="id_trade_side"
              >
                <b-form-select id="id_trade_side" v-model="form.trade_side" required>
                  <b-form-select-option value="" disabled>请选择方向</b-form-select-option>
                  <b-form-select-option
                      v-for="option in tradeSideOptions"
                      :key="option.value"
                      :value="option.value"
                  >{{ option.text }}
                  </b-form-select-option>
                </b-form-select>
              </b-form-group>
            </template>
            <b-button type="submit" variant="primary" :disabled="submitting || !runnable">开始回测</b-button>
          </b-form>
        </b-card>
      </b-col>
    </b-row>

    <h4 class="mt-4">回测结果</h4>
    <table class="table table-sm">
      <thead>
      <tr>
        <th>策略</th>
        <th>交易对</th>
        <th>状态</th>
        <th>总盈亏</th>
        <th>收益率</th>
        <th>交易次数</th>
      </tr>
      </thead>
      <tbody>
      <tr v-if="backtests.length === 0">
        <td colspan="6">还没有回测记录</td>
      </tr>
      <tr
          v-for="item in backtests"
          :key="item.id"
          :class="{'table-active': selectedId === item.id}"
          @click="selectedId = item.id"
      >
        <td>{{ item.strategy_name }}</td>
        <td>{{ item.pair }}</td>
        <td>{{ statusLabel(item.status) }}</td>
        <td>{{ formatAmount(item.result && item.result.total_pnl) }}</td>
        <td>{{ formatPercent(item.result && item.result.total_return) }}</td>
        <td>{{ item.result && item.result.trade_count }}</td>
      </tr>
      </tbody>
    </table>

    <div v-if="selected">
      <h5>成交明细</h5>
      <ul>
        <li>状态 {{ statusLabel(selected.status) }}</li>
        <li>总盈亏 {{ formatAmount(selected.result && selected.result.total_pnl) }}</li>
        <li>收益率 {{ formatPercent(selected.result && selected.result.total_return) }}</li>
        <li>交易次数 {{ selected.result && selected.result.trade_count }}</li>
        <li v-if="selected.result && selected.result.price_source === 'sample'">行情 样例</li>
      </ul>
      <table class="table table-sm">
        <thead>
        <tr>
          <th>开仓时间</th>
          <th>平仓时间</th>
          <th>方向</th>
          <th>入场价</th>
          <th>出场价</th>
          <th>数量</th>
          <th>盈亏</th>
        </tr>
        </thead>
        <tbody>
        <tr v-if="trades.length === 0">
          <td colspan="7">无成交</td>
        </tr>
        <tr v-for="(trade, index) in trades" :key="index">
          <td>{{ trade.opened_at }}</td>
          <td>{{ trade.closed_at }}</td>
          <td>{{ sideLabel(trade.side) }}</td>
          <td>{{ formatAmount(trade.entry_price) }}</td>
          <td>{{ formatAmount(trade.exit_price) }}</td>
          <td>{{ formatAmount(trade.amount) }}</td>
          <td>{{ formatAmount(trade.pnl) }}</td>
        </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script>
import {createBacktest, getBacktests} from '@/api/backtest';
import {getStrategies} from '@/api/strategy';

const LIMIT_CODES = ['entry_price', 'exit_price', 'direction', 'amount'];
const BREAKOUT_CODES = ['lookback', 'exit_lookback', 'amount'];

function specificationCodes(strategy) {
  const parameters = (strategy && strategy.specification && strategy.specification.parameters) || [];
  return parameters.map(item => item && item.code);
}

function kindFromStrategy(strategy) {
  const codes = specificationCodes(strategy);
  const limit = LIMIT_CODES.every(code => codes.includes(code));
  const breakout = BREAKOUT_CODES.every(code => codes.includes(code));
  const tradeSide = codes.includes('trade_side');
  const fade = codes.includes('fade');
  if (limit && (breakout || tradeSide || fade)) {
    return '';
  }
  if (tradeSide && !breakout) {
    return '';
  }
  if (fade && !breakout) {
    return '';
  }
  if (limit) {
    return 'limit';
  }
  if (fade && breakout) {
    return 'fade';
  }
  if (breakout && tradeSide) {
    return 'breakdown';
  }
  if (breakout) {
    return 'breakout';
  }
  return '';
}

function parseSpecification(value) {
  if (!value) {
    return {};
  }
  if (typeof value === 'string') {
    try {
      return JSON.parse(value);
    } catch (parseError) {
      return parseError ? {} : {};
    }
  }
  return value;
}

function formatAmount(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return '';
  }
  if (Math.abs(number - Math.round(number)) < 1e-8) {
    return String(Math.round(number));
  }
  return number.toFixed(2);
}

function formatPercent(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return '';
  }
  return (number * 100).toFixed(2) + '%';
}

function errorText(data) {
  if (!data) {
    return '回测失败';
  }
  if (typeof data === 'string') {
    return data;
  }
  if (Array.isArray(data)) {
    return data.join(' ');
  }
  const parts = [];
  Object.keys(data).forEach(key => {
    const value = data[key];
    if (Array.isArray(value)) {
      parts.push(value.join(' '));
    } else if (typeof value === 'string') {
      parts.push(value);
    }
  });
  return parts.join(' ') || '回测失败';
}

export default {
  name: 'backtest-view',
  data() {
    return {
      strategies: [],
      backtests: [],
      selectedId: null,
      submitting: false,
      errorMessage: '',
      form: {
        strategy: '',
        pair: 'BTCUSDT',
        initial_capital: 10000,
        entry_price: '',
        exit_price: '',
        direction: '',
        amount: '',
        lookback: '',
        exit_lookback: '',
        stop_pct: '',
        trade_side: '',
      },
    };
  },
  computed: {
    selectedStrategy() {
      return this.strategies.find(item => String(item.id) === String(this.form.strategy)) || null;
    },
    strategyKind() {
      return kindFromStrategy(this.selectedStrategy);
    },
    runnable() {
      return this.strategyKind !== '';
    },
    directionOptions() {
      const parameters = (this.selectedStrategy && this.selectedStrategy.specification.parameters) || [];
      const direction = parameters.find(item => item.code === 'direction');
      const items = (direction && direction.items) || [[1, '做多'], [-1, '做空']];
      return items.map(item => {
        if (Array.isArray(item)) {
          return {value: String(item[0]), text: String(item[1])};
        }
        return {
          value: String(item.value),
          text: String(item.display || item.text || item.value),
        };
      });
    },
    tradeSideOptions() {
      const parameters = (this.selectedStrategy && this.selectedStrategy.specification.parameters) || [];
      const tradeSide = parameters.find(item => item.code === 'trade_side');
      const items = (tradeSide && tradeSide.items) || [['short', '做空']];
      return items.map(item => {
        if (Array.isArray(item)) {
          return {value: String(item[0]), text: String(item[1])};
        }
        return {
          value: String(item.value),
          text: String(item.display || item.text || item.value),
        };
      });
    },
    selected() {
      return this.backtests.find(item => item.id === this.selectedId) || null;
    },
    trades() {
      if (!this.selected || !this.selected.result || !this.selected.result.trades) {
        return [];
      }
      return this.selected.result.trades;
    },
  },
  watch: {
    'form.strategy'(value, oldValue) {
      if (String(value) === String(oldValue)) {
        return;
      }
      this.form.entry_price = '';
      this.form.exit_price = '';
      this.form.direction = '';
      this.form.amount = '';
      this.form.lookback = '';
      this.form.exit_lookback = '';
      this.form.stop_pct = '';
      this.form.trade_side = '';
      this.applyDefaults();
    },
    '$route.query.strategy'() {
      this.applyStrategyQuery();
    },
  },
  mounted() {
    this.loadPage();
  },
  methods: {
    formatAmount,
    formatPercent,
    statusLabel(status) {
      if (status === 'succeeded') {
        return '已完成';
      }
      if (status === 'failed') {
        return '失败';
      }
      return status || '';
    },
    sideLabel(side) {
      if (side === 'long') {
        return '做多';
      }
      if (side === 'short') {
        return '做空';
      }
      return side || '';
    },
    toast(message, title) {
      this.$bvToast.toast(message, {
        title: title,
        autoHideDelay: 3000,
        toaster: 'b-toaster-top-center',
        variant: 'danger',
        appendToast: false,
      });
    },
    async loadPage() {
      await this.loadStrategies();
      await this.loadBacktests();
      this.applyStrategyQuery();
    },
    async loadStrategies() {
      try {
        const response = await getStrategies();
        this.strategies = response.data.results.map(strategy => ({
          id: strategy.id,
          name: strategy.name,
          specification: parseSpecification(strategy.specification),
        }));
      } catch (error) {
        const message = error.response ? '无法获取策略列表数据' : error.message;
        this.toast(message, '无法获取策略列表数据');
      }
    },
    async loadBacktests() {
      try {
        const response = await getBacktests();
        this.backtests = response.data.results;
        if (!this.backtests.length) {
          this.selectedId = null;
          return;
        }
        const stillVisible = this.backtests.some(item => item.id === this.selectedId);
        if (!stillVisible) {
          this.selectedId = this.backtests[0].id;
        }
      } catch (error) {
        const message = error.response ? '无法获取回测列表' : error.message;
        this.toast(message, '无法获取回测列表');
      }
    },
    applyStrategyQuery() {
      const query = this.$route.query.strategy;
      if (!query) {
        return;
      }
      const id = String(query);
      if (this.strategies.some(item => String(item.id) === id)) {
        this.form.strategy = id;
      }
    },
    applyDefaults() {
      if (!this.runnable) {
        return;
      }
      const parameters = this.selectedStrategy.specification.parameters || [];
      parameters.forEach(item => {
        if (item.default === null || item.default === undefined || item.default === '') {
          return;
        }
        if (item.code === 'entry_price') {
          this.form.entry_price = item.default;
        }
        if (item.code === 'exit_price') {
          this.form.exit_price = item.default;
        }
        if (item.code === 'direction') {
          this.form.direction = String(item.default);
        }
        if (item.code === 'amount') {
          this.form.amount = item.default;
        }
        if (item.code === 'lookback') {
          this.form.lookback = item.default;
        }
        if (item.code === 'exit_lookback') {
          this.form.exit_lookback = item.default;
        }
        if (item.code === 'stop_pct') {
          this.form.stop_pct = item.default;
        }
        if (item.code === 'trade_side') {
          this.form.trade_side = String(item.default);
        }
      });
    },
    async onSubmit(event) {
      event.preventDefault();
      if (!this.runnable || this.submitting) {
        return;
      }
      this.submitting = true;
      this.errorMessage = '';
      const closeExtreme = this.strategyKind === 'breakout'
        || this.strategyKind === 'breakdown'
        || this.strategyKind === 'fade';
      const parameters = closeExtreme
        ? {
          lookback: Number(this.form.lookback),
          exit_lookback: Number(this.form.exit_lookback),
          amount: Number(this.form.amount),
        }
        : {
          entry_price: Number(this.form.entry_price),
          exit_price: Number(this.form.exit_price),
          direction: Number(this.form.direction),
          amount: Number(this.form.amount),
        };
      if (this.strategyKind === 'breakdown' || this.strategyKind === 'fade') {
        parameters.trade_side = this.form.trade_side;
      }
      if (this.strategyKind === 'fade') {
        parameters.fade = 'close';
      }
      if (
        closeExtreme
        && this.form.stop_pct !== ''
        && this.form.stop_pct !== null
      ) {
        parameters.stop_pct = Number(this.form.stop_pct);
      }
      const payload = {
        strategy: Number(this.form.strategy),
        pair: this.form.pair,
        initial_capital: Number(this.form.initial_capital),
        parameters: parameters,
      };
      try {
        const created = await createBacktest(payload);
        await this.loadBacktests();
        this.selectedId = created.data.id;
      } catch (error) {
        if (error.response) {
          this.errorMessage = errorText(error.response.data);
        } else {
          this.toast(error.message, '回测失败');
        }
      } finally {
        this.submitting = false;
      }
    },
  },
};
</script>
