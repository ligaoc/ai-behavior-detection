<template>
  <div class="video-source-input">
    <h3>📹 视频源</h3>
    
    <div class="input-group">
      <input
        v-model="source"
        type="text"
        placeholder="输入 RTSP/HTTP URL 或本地文件路径"
        :disabled="disabled"
        @keyup.enter="handleStart"
      />
    </div>
    
    <div class="config-group">
      <label>
        抽帧间隔:
        <input
          v-model.number="sampleInterval"
          type="number"
          min="0.5"
          max="5"
          step="0.5"
          :disabled="disabled"
        />
        秒
      </label>
    </div>
    
    <div class="button-group">
      <button
        v-if="!isActive"
        class="btn-start"
        :disabled="!source || loading"
        @click="handleStart"
      >
        {{ loading ? '启动中...' : '▶ 开始分析' }}
      </button>
      <button
        v-else
        class="btn-stop"
        :disabled="loading"
        @click="handleStop"
      >
        {{ loading ? '停止中...' : '⏹ 停止分析' }}
      </button>
    </div>
    
    <div v-if="error" class="error-msg">{{ error }}</div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({
  isActive: Boolean,
  loading: Boolean,
  error: String,
  disabled: Boolean,
})

const emit = defineEmits(['start', 'stop'])

const source = ref('')
const sampleInterval = ref(1.0)

function handleStart() {
  if (!source.value) return
  emit('start', {
    source: source.value,
    config: { sampleInterval: sampleInterval.value },
  })
}

function handleStop() {
  emit('stop')
}
</script>

<style scoped>
.video-source-input {
  background: #f8f9fa;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 16px;
}

h3 {
  margin: 0 0 12px 0;
  font-size: 16px;
}

.input-group input {
  width: 100%;
  padding: 10px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 14px;
  box-sizing: border-box;
}

.config-group {
  margin: 12px 0;
  font-size: 14px;
}

.config-group input {
  width: 60px;
  padding: 4px 8px;
  margin: 0 4px;
  border: 1px solid #ddd;
  border-radius: 4px;
}

.button-group {
  margin-top: 12px;
}

.btn-start, .btn-stop {
  padding: 10px 24px;
  border: none;
  border-radius: 4px;
  font-size: 14px;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-start {
  background: #28a745;
  color: white;
}

.btn-start:hover:not(:disabled) {
  background: #218838;
}

.btn-stop {
  background: #dc3545;
  color: white;
}

.btn-stop:hover:not(:disabled) {
  background: #c82333;
}

button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.error-msg {
  margin-top: 12px;
  padding: 8px;
  background: #f8d7da;
  color: #721c24;
  border-radius: 4px;
  font-size: 13px;
}
</style>
