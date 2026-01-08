<template>
  <div class="detection-log">
    <div class="log-header">
      <h3>📋 检测日志</h3>
      <button v-if="logs.length > 0" class="btn-clear" @click="$emit('clear')">
        清空
      </button>
    </div>
    
    <div class="log-container" ref="logContainer">
      <div v-if="logs.length === 0" class="empty">
        暂无检测记录
      </div>
      
      <div
        v-for="(log, index) in displayLogs"
        :key="index"
        class="log-item"
      >
        <span class="log-time">{{ formatTime(log.timestamp) }}</span>
        <span class="log-frame">帧 {{ log.frame_idx }}</span>
        <span class="log-persons">
          检测到 {{ log.persons.length }} 人
        </span>
        <span v-if="log.persons.length > 0" class="log-behaviors">
          {{ formatBehaviors(log.persons) }}
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch, nextTick } from 'vue'

const props = defineProps({
  logs: {
    type: Array,
    default: () => [],
  },
  maxDisplay: {
    type: Number,
    default: 50,
  },
})

defineEmits(['clear'])

const logContainer = ref(null)

const displayLogs = computed(() => {
  return props.logs.slice(-props.maxDisplay)
})

// 自动滚动到底部
watch(() => props.logs.length, async () => {
  await nextTick()
  if (logContainer.value) {
    logContainer.value.scrollTop = logContainer.value.scrollHeight
  }
})

function formatTime(timestamp) {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  return date.toLocaleTimeString('zh-CN', { hour12: false })
}

function formatBehaviors(persons) {
  const behaviors = persons.map(p => {
    const icon = p.behavior.type === 'using_phone' ? '📱' :
                 p.behavior.type === 'sleeping' ? '😴' : '✅'
    return `${icon}ID-${p.person_id}`
  })
  return behaviors.join(' ')
}
</script>

<style scoped>
.detection-log {
  background: #f8f9fa;
  padding: 16px;
  border-radius: 8px;
}

.log-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

h3 {
  margin: 0;
  font-size: 16px;
}

.btn-clear {
  padding: 4px 10px;
  background: #6c757d;
  color: white;
  border: none;
  border-radius: 4px;
  font-size: 12px;
  cursor: pointer;
}

.btn-clear:hover {
  background: #5a6268;
}

.log-container {
  max-height: 200px;
  overflow-y: auto;
  font-family: monospace;
  font-size: 12px;
}

.empty {
  color: #999;
  text-align: center;
  padding: 20px;
}

.log-item {
  padding: 4px 0;
  border-bottom: 1px solid #eee;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.log-time {
  color: #666;
}

.log-frame {
  color: #007bff;
}

.log-persons {
  color: #28a745;
}

.log-behaviors {
  color: #856404;
}
</style>
