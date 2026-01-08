<template>
  <div class="session-status" v-if="session">
    <h3>📊 会话状态</h3>
    
    <div class="status-grid">
      <div class="status-item">
        <span class="label">状态</span>
        <span :class="['value', 'status-' + session.status]">
          {{ statusText }}
        </span>
      </div>
      
      <div class="status-item">
        <span class="label">已处理帧数</span>
        <span class="value">{{ session.frames_processed || 0 }}</span>
      </div>
      
      <div class="status-item">
        <span class="label">当前人员数</span>
        <span class="value">{{ session.current_persons || 0 }}</span>
      </div>
      
      <div class="status-item">
        <span class="label">运行时长</span>
        <span class="value">{{ formatDuration(session.duration_seconds) }}</span>
      </div>
      
      <div class="status-item">
        <span class="label">告警数</span>
        <span class="value alert-count">{{ session.alerts_count || 0 }}</span>
      </div>
    </div>
    
    <div class="ws-status">
      <span :class="['ws-indicator', { connected }]"></span>
      {{ connected ? 'WebSocket 已连接' : 'WebSocket 未连接' }}
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  session: Object,
  connected: Boolean,
})

const statusText = computed(() => {
  const map = {
    pending: '准备中',
    running: '运行中',
    stopped: '已停止',
    error: '错误',
  }
  return map[props.session?.status] || props.session?.status
})

function formatDuration(seconds) {
  if (!seconds) return '0:00'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${mins}:${secs.toString().padStart(2, '0')}`
}
</script>

<style scoped>
.session-status {
  background: #f8f9fa;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 16px;
}

h3 {
  margin: 0 0 12px 0;
  font-size: 16px;
}

.status-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 12px;
}

.status-item {
  display: flex;
  flex-direction: column;
}

.label {
  font-size: 12px;
  color: #666;
  margin-bottom: 4px;
}

.value {
  font-size: 18px;
  font-weight: 600;
}

.status-running { color: #28a745; }
.status-pending { color: #ffc107; }
.status-stopped { color: #6c757d; }
.status-error { color: #dc3545; }

.alert-count {
  color: #dc3545;
}

.ws-status {
  margin-top: 12px;
  font-size: 12px;
  color: #666;
  display: flex;
  align-items: center;
  gap: 6px;
}

.ws-indicator {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #dc3545;
}

.ws-indicator.connected {
  background: #28a745;
}
</style>
