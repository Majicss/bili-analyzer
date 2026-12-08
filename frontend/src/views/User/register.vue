<template>
  <div class="login">
    <span class="bg-arc arc-1"></span>
    <span class="bg-arc arc-2"></span>
    <span class="bg-arc arc-3"></span>
    <span class="bg-arc arc-4"></span>
    <div class="card">
      <div class="form-panel">
        <div class="brand">
          <p class="eyebrow">CREATE ACCOUNT</p>
          <div class="brand-title">
            <img class="brand-logo" :src="loginLogo" alt="BiliAnalyzer logo" />
            <span class="title">BiliAnalyzer</span>
          </div>
          <p class="subtitle">Bilibili弹幕与评论洞察实验室</p>
        </div>
        <el-form ref="formRef" :model="form" :rules="rules" size="large">
          <el-form-item class="!mb-24px" prop="username">
            <el-input v-model="form.username" clearable placeholder="输入用户名">
              <template #prefix>
                <iconify icon="mdi:user-outline" />
              </template>
            </el-input>
          </el-form-item>
          <el-form-item class="!mb-24px" prop="password">
            <el-input v-model="form.password" clearable show-password placeholder="输入密码">
              <template #prefix>
                <iconify icon="mdi:password-outline" />
              </template>
            </el-input>
          </el-form-item>
          <el-form-item class="!mb-24px" prop="password2">
            <el-input v-model="form.password2" clearable show-password placeholder="再次输入密码">
              <template #prefix>
                <iconify icon="mdi:password-outline" />
              </template>
            </el-input>
          </el-form-item>
          <el-form-item class="!mb-10px">
            <button class="login-btn" @click.prevent="submit">
              <span>{{ text }}</span>
            </button>
          </el-form-item>
          <el-form-item class="!mb-10px">
            <div class="flex justify-end w-full">
              <span class="register-link" @click="router.push('/login')">已有账号? 前往登录</span>
            </div>
          </el-form-item>
        </el-form>
      </div>
      <div class="visual-panel">
        <div class="visual-layer layer-1"></div>
        <div class="visual-layer layer-2"></div>
        <div class="visual-layer layer-3"></div>
        <div class="visual-device">
          <div class="device-screen">
            <div class="screen-top">
              <span></span>
              <span></span>
              <span></span>
            </div>
            <div class="screen-chart">
              <div class="bar bar-1"></div>
              <div class="bar bar-2"></div>
              <div class="bar bar-3"></div>
              <div class="bar bar-4"></div>
            </div>
            <div class="screen-footer">
              <div class="dot"></div>
              <div class="dot"></div>
              <div class="dot"></div>
            </div>
          </div>
          <div class="device-base"></div>
        </div>
        <div class="stat-card primary">
          <p class="label">实时在线</p>
          <p class="value">1,248</p>
          <div class="spark-line">
            <span></span><span></span><span></span><span></span><span></span>
          </div>
        </div>
        <div class="stat-card secondary">
          <p class="label">互动率</p>
          <p class="value">63%</p>
          <div class="pill">+8.4%</div>
        </div>
        <div class="bubble bubble-1"></div>
        <div class="bubble bubble-2"></div>
        <div class="bubble bubble-3"></div>
        <div class="decor-plant">
          <div class="leaf"></div>
          <div class="leaf leaf-2"></div>
          <div class="pot"></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { useUserStore } from "@/stores/user";
import loginLogo from "@/assets/login-logo.png";
const router = useRouter();
const text = ref("注 册");
const formRef = ref();
const form = reactive({
  username: null,
  password: null,
  password2: null,
});
const validatePassword2 = (rule, value, callback) => {
  if (value === "") {
    callback(new Error("请再次输入密码"));
  } else if (value !== form.password) {
    callback(new Error("两次输入的密码不一致"));
  } else {
    callback();
  }
};
const rules = {
  username: [{ required: true, message: "用户名不能为空", trigger: "blur" }],
  password: [{ required: true, message: "密码不能为空", trigger: "blur" }],
  password2: [
    { required: true, message: "请再次输入密码", trigger: "blur" },
    { validator: validatePassword2, trigger: "blur" },
  ],
};
const submit = () => {
  formRef.value.validate(async (valid) => {
    if (!valid) {
      return;
    }
    const { userRegister } = useUserStore();
    try {
      // 注册成功后手动跳转到首页，避免需要刷新才生效
      await userRegister(form);
      router.push("/index");
    } catch (e) {
      // 注册失败时保持在当前页，由 userRegister 自行提示错误
      console.error("注册失败", e);
    }
  });
};
</script>

<style lang="scss" scoped>
.login {
  --deep: #425d5f;
  --soft: #bacacb;
  --paper: #f8f7f2;
  --yellow: #fde7a2;
  --orange: #faa943;

  @apply relative flex justify-center items-center min-h-100vh w-100vw py-40px px-20px overflow-hidden;
  background: linear-gradient(180deg, #fdfcf7, #f7f2e6);

  &::before,
  &::after {
    content: "";
    @apply absolute rounded-full;
    background: radial-gradient(circle, rgba(186, 202, 203, 0.35), transparent 70%);
  }

  &::before {
    width: 780px;
    height: 780px;
    top: -220px;
    left: -240px;
  }

  &::after {
    width: 620px;
    height: 620px;
    bottom: -220px;
    right: -150px;
    background: radial-gradient(circle, rgba(66, 93, 95, 0.18), transparent 70%);
  }

  .bg-arc {
    @apply absolute rounded-full pointer-events-none opacity-60;
  }

  .arc-1 {
    width: 760px;
    height: 760px;
    top: -140px;
    right: -240px;
    background: radial-gradient(circle at 40% 35%, rgba(186, 202, 203, 0.5), transparent 65%);
  }

  .arc-2 {
    width: 560px;
    height: 560px;
    top: 60px;
    right: -120px;
    background: radial-gradient(circle at 35% 35%, rgba(66, 93, 95, 0.25), transparent 70%);
  }

  .arc-3 {
    width: 420px;
    height: 420px;
    top: 220px;
    left: -80px;
    background: radial-gradient(circle at 60% 40%, rgba(250, 169, 67, 0.25), transparent 65%);
  }

  .arc-4 {
    width: 360px;
    height: 360px;
    bottom: 40px;
    right: 240px;
    background: radial-gradient(circle at 50% 30%, rgba(66, 93, 95, 0.18), transparent 70%);
  }

  .card {
    @apply w-full max-w-1100px grid gap-0 overflow-hidden;
    grid-template-columns: minmax(380px, 500px) minmax(360px, 1fr);
    border-radius: 40px;
    background: #ffffff;
    box-shadow: 0 35px 90px rgba(66, 93, 95, 0.2);
  }

  .form-panel {
    @apply py-60px px-60px;
    background: linear-gradient(180deg, rgba(248, 247, 242, 0.9), #fff);

    .brand {
      @apply mb-30px;
    }

    .eyebrow {
      @apply uppercase text-xs tracking-[0.4em] mb-6px;
      color: rgba(66, 93, 95, 0.7);
    }

    .brand-title {
      @apply flex items-center gap-20px mb-12px;
    }

    .brand-logo {
      width: 60px;
      height: auto;
      display: block;
    }

    .title {
      @apply font-bold text-3xl block mb-4px;
      color: var(--deep);
    }

    .subtitle {
      @apply text-sm tracking-[0.4em] mb-6px;
      color: rgba(66, 93, 95, 0.7);
    }

    .login-btn {
      @apply rounded-xl text-white text-lg py-12px w-full font-bold transition-all flex items-center justify-center shadow-lg;
      background: linear-gradient(120deg, var(--deep), var(--soft));
      box-shadow: 0 12px 30px rgba(66, 93, 95, 0.25);
      &:hover {
        filter: brightness(1.05);
      }
    }

    .register-link {
      @apply cursor-pointer text-sm font-medium;
      color: var(--orange);
      &:hover {
        color: #e08c26;
      }
    }

    :deep(.el-input__wrapper) {
      @apply bg-white border border-transparent shadow-none rounded-xl;
      transition: border 0.2s ease, box-shadow 0.2s ease;
      &:hover {
        border-color: rgba(66, 93, 95, 0.25);
      }
      &.is-focus {
        border-color: var(--deep);
        box-shadow: 0 0 0 2px rgba(66, 93, 95, 0.12);
      }
    }

    :deep(.el-input__inner) {
      color: #556d6f;
      &::placeholder {
        color: rgba(85, 109, 111, 0.5);
      }
    }
  }

  .visual-panel {
    @apply relative overflow-hidden flex items-center justify-center;
    background: linear-gradient(200deg, var(--soft), #d5e4e0);

    .visual-layer {
      @apply absolute rounded-full;
      filter: blur(0.5px);
    }

    .layer-1 {
      width: 520px;
      height: 520px;
      background: radial-gradient(circle at 30% 30%, rgba(66, 93, 95, 0.3), transparent 60%);
    }

    .layer-2 {
      width: 420px;
      height: 420px;
      background: radial-gradient(circle at 60% 40%, rgba(250, 169, 67, 0.2), transparent 70%);
    }

    .layer-3 {
      width: 300px;
      height: 300px;
      background: radial-gradient(circle at 40% 40%, rgba(66, 93, 95, 0.25), transparent 65%);
    }

    .visual-device {
      @apply relative z-10 flex flex-col items-center;
    }

    .device-screen {
      @apply rounded-3xl p-24px w-80;
      width: 320px;
      background: #fff;
      border: 4px solid var(--deep);
      box-shadow: 0 20px 40px rgba(66, 93, 95, 0.25);
    }

    .screen-top {
      @apply flex gap-8px mb-16px;
      span {
        width: 12px;
        height: 12px;
        border-radius: 50%;
        background: var(--soft);
      }
    }

    .screen-chart {
      @apply flex justify-between items-end mb-16px;
      .bar {
        width: 18%;
        border-radius: 999px;
        background: linear-gradient(180deg, var(--deep), rgba(66, 93, 95, 0.6));
      }
      .bar-1 {
        height: 70px;
      }
      .bar-2 {
        height: 110px;
      }
      .bar-3 {
        height: 90px;
      }
      .bar-4 {
        height: 60px;
      }
    }

    .screen-footer {
      @apply flex gap-10px;
      .dot {
        width: 12px;
        height: 12px;
        border-radius: 50%;
        background: rgba(66, 93, 95, 0.3);
      }
    }

    .device-base {
      @apply mt-10 rounded-full;
      width: 260px;
      height: 16px;
      background: linear-gradient(90deg, rgba(66, 93, 95, 0.25), rgba(66, 93, 95, 0.05));
    }

    .stat-card {
      @apply absolute rounded-2xl p-16px text-white shadow-lg;
      backdrop-filter: blur(6px);
    }

    .stat-card.primary {
      bottom: 60px;
      right: 60px;
      background: linear-gradient(140deg, var(--deep), rgba(66, 93, 95, 0.8));
    }

    .stat-card.secondary {
      top: 70px;
      left: 40px;
      background: linear-gradient(140deg, rgba(250, 169, 67, 0.9), rgba(253, 231, 162, 0.9));
      color: var(--deep);
    }

    .stat-card .label {
      @apply text-xs uppercase tracking-widest opacity-80;
    }

    .stat-card .value {
      @apply text-2xl font-bold my-8px;
    }

    .stat-card .spark-line {
      @apply flex gap-4px;
      span {
        width: 6px;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.6);
      }
      span:nth-child(1) {
        height: 10px;
      }
      span:nth-child(2) {
        height: 16px;
      }
      span:nth-child(3) {
        height: 8px;
      }
      span:nth-child(4) {
        height: 18px;
      }
      span:nth-child(5) {
        height: 12px;
      }
    }

    .stat-card .pill {
      @apply inline-block px-12px py-4px rounded-full text-xs font-bold;
      background: rgba(255, 255, 255, 0.8);
      color: var(--deep);
    }

    .bubble {
      @apply absolute rounded-full opacity-70;
      background: rgba(255, 255, 255, 0.35);
    }

    .bubble-1 {
      width: 80px;
      height: 80px;
      top: 50px;
      right: 120px;
    }

    .bubble-2 {
      width: 60px;
      height: 60px;
      bottom: 90px;
      left: 120px;
    }

    .bubble-3 {
      width: 36px;
      height: 36px;
      bottom: 150px;
      right: 220px;
    }

    .decor-plant {
      @apply absolute bottom-40px left-40px flex flex-col items-center;
    }

    .decor-plant .leaf {
      width: 50px;
      height: 110px;
      border-radius: 60px 60px 0 0;
      background: linear-gradient(180deg, var(--deep), rgba(66, 93, 95, 0.6));
    }

    .decor-plant .leaf-2 {
      margin-top: -30px;
      transform: translateX(18px) scale(0.8);
      opacity: 0.9;
    }

    .decor-plant .pot {
      @apply w-14 h-8 rounded-full mt- -8px;
      background: linear-gradient(180deg, #fff, var(--yellow));
      border: 2px solid rgba(66, 93, 95, 0.2);
    }
  }
}
</style>
