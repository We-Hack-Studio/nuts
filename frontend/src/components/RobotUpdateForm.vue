<template>
  <b-card class="mt-2">
    <b-form @submit="onSubmit">
      <b-form-row>
        <b-col md="12">
          <label for="id_name">名字</label>
        </b-col>
        <b-col md="12">
          <b-form-input id="id_name" type="text" v-model="form.name"></b-form-input>
        </b-col>
      </b-form-row>
      <b-form-row class="mt-2">
        <b-col md="12">
          <label for="id_paper_mode">纸面类型</label>
        </b-col>
        <b-col md="12">
          <b-form-select id="id_paper_mode" v-model="form.paperMode" :options="paperModeOptions"></b-form-select>
        </b-col>
      </b-form-row>
      <b-form-row class="mt-2">
        <b-col md="12">
          <b-form-checkbox id="id_enable" v-model="form.enabled" name="enable">
            启用
          </b-form-checkbox>
        </b-col>
      </b-form-row>
      <p v-if="testNet === false" class="text-muted small mt-2 mb-0">
        当前凭证是实盘。启用前要先完成模拟和币安模拟盘。
      </p>
      <b-alert v-if="gateMessage" id="live-gate-error" class="mt-2" show variant="danger">
        {{ gateMessage }}
      </b-alert>
      <b-button block type="submit" variant="primary" class="mt-3">更新</b-button>
    </b-form>
  </b-card>
</template>

<script>
import {getRobotsId, patchRobotsId} from '../api';

export default {
  name: 'RobotUpdateForm',
  data() {
    return {
      form: {
        name: '',
        enabled: false,
        paperMode: '',
      },
      testNet: null,
      gateMessage: '',
      paperModeOptions: [
        {value: '', text: '不单独标记'},
        {value: 'mock', text: '模拟'},
        {value: 'demo', text: '币安模拟盘'},
      ],
    };
  },
  computed: {
    robotId() {
      return this.$route.params.id;
    },
  },
  methods: {
    onSubmit(evt) {
      evt.preventDefault();
      this.gateMessage = '';
      const data = {
        name: this.form.name,
        enabled: this.form.enabled,
        paper_mode: this.form.paperMode || '',
      };
      patchRobotsId(this.robotId, data)
        .then(() => {
          this.$router.push(`/robot/${this.robotId}`);
        })
        .catch(err => {
          const body = (err.response && err.response.data) || {};
          const enabledErrors = body.enabled;
          this.gateMessage = Array.isArray(enabledErrors) ? enabledErrors[0] : '';
          if (!this.gateMessage) {
            this.$bvToast.toast('更新失败', {
              title: '无法更新机器人',
              autoHideDelay: 3000,
              toaster: 'b-toaster-top-right',
              variant: 'danger',
              appendToast: false,
            });
          }
        });
    },
    async getRobotsId() {
      try {
        const response = await getRobotsId(this.robotId);
        const data = response.data;
        this.form = {
          name: data.name,
          enabled: Boolean(data.enabled),
          paperMode: data.paper_mode || '',
        };
        this.testNet = data.test_net;
      } catch (err) {
        this.$bvToast.toast(`无法更新机器人数据，错误信息：${(err.response && err.response.data) || '未知错误'}`, {
          title: '数据更新失败',
          autoHideDelay: 3000,
          toaster: 'b-toaster-top-right',
          variant: 'danger',
          appendToast: false,
        });
      }
    },
  },
  mounted() {
    this.getRobotsId();
  },
};
</script>
