<template>
  <div class="alert-panel">
    <h3>🚨 告警信息 ({{ alerts.length }})</h3>
    
    <div v-if="alerts.length === 0" class="empty">
      暂无告警
    </div>
    
    <div v-else class="alerts">
      <div
        v-for="(alert, index) in displayAlerts"
        :key="alert.alert_id || index"
        :class="['alert-item', 'severity-' + alert.severity]"
      >
        <div class="alert-header">
          <span class="alert-icon">{{ getAlertIcon(alert.alert_type) }}</span>
          <span class="alert-type">{{ getAlertTypeText(alert.alert_type) }}</span>
          <span class="alert-time">{{ formatTime(alert.timestamp) }}</span>
        </div>
        <div class="alert-message">{{ alert.message }}</div>
        <div class="alert-meta">
          人员 ID: {{ alert.person_id }} | 持续: {{ alert.duration.toFixed(1) }}s
        </div>
      </div>
    </div>
    
    <button v-if="alerts.length > 0" class="btn-clear" @click="$emit('clear')">
      清空告警
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  alerts: {
    type: Array,
    default: () => [],
  },
  maxDisplay: {
    type: Number,
    default: 10,
  },
})

defineEmits(['clear'])

const displayAlerts = computed(() => {
  return props.alerts.slice(-props.maxDisplay).reverse()
})

function getAlertIcon(type) {
  const map = {
    using_phone: '📱',
    sleeping: '😴',
  }
  return map[type] || '⚠️'
}

function getAlertTypeText(type) {
  const map = {
    using_phone: '玩手机',
    sleeping: '睡觉',
  }
  return map[type] || type
}

function formatTime(timestamp) {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  return date.toLocaleTimeString('zh-CN')
}
</script>

<style scoped>
.alert-panel {
  background: #fff3cd;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 16px;
  border: 1px solid #ffc107;
}

h3 {
  margin: 0 0 12px 0;
  font-size: 16px;
  color: #856404;
}

.empty {
  color: #856404;
  font-size: 14px;
  text-align: center;
  padding: 20px;
}

.alerts {
  max-height: 300px;
  overflow-y: auto;
}

.alert-item {
  background: white;
  padding: 12px;
  border-radius: 6px;
  margin-bottom: 8px;
  border-left: 4px solid #ffc107;
}

.alert-item.severity-warning {
  border-left-color: #ffc107;
}

.alert-item.severity-critical {
  border-left-color: #dc3545;
  background: #ffebee;
}

.alert-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.alert-icon {
  font-size: 18px;
}

.alert-type {
  font-weight: 600;
  font-size: 14px;
}

.alert-time {
  margin-left: auto;
  font-size: 12px;
  color: #666;
}

.alert-message {
  font-size: 14px;
  margin-bottom: 4px;
}

.alert-meta {
  font-size: 12px;
  color: #666;
}

.btn-clear {
  margin-top: 12px;
  padding: 6px 12px;
  background: #856404;
  color: white;
  border: none;
  border-radius: 4px;
  font-size: 12px;
  cursor: pointer;
}

.btn-clear:hover {
  background: #6d5303;
}
</style>
