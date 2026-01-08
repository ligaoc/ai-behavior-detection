<template>
  <div class="person-list">
    <h3>👥 检测人员 ({{ persons.length }})</h3>
    
    <div v-if="persons.length === 0" class="empty">
      暂无检测到人员
    </div>
    
    <div v-else class="persons">
      <div
        v-for="person in persons"
        :key="person.person_id"
        :class="['person-card', getBehaviorClass(person.behavior.type)]"
      >
        <div class="person-id">ID-{{ person.person_id }}</div>
        <div class="behavior">
          <span class="behavior-icon">{{ getBehaviorIcon(person.behavior.type) }}</span>
          <span class="behavior-text">{{ person.behavior.description }}</span>
        </div>
        <div class="duration">
          持续: {{ person.duration.toFixed(1) }}s
        </div>
        <div class="confidence">
          置信度: {{ (person.behavior.confidence * 100).toFixed(0) }}%
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
const props = defineProps({
  persons: {
    type: Array,
    default: () => [],
  },
})

function getBehaviorClass(type) {
  const map = {
    using_phone: 'warning',
    sleeping: 'danger',
    normal: 'normal',
  }
  return map[type] || 'normal'
}

function getBehaviorIcon(type) {
  const map = {
    using_phone: '📱',
    sleeping: '😴',
    normal: '✅',
  }
  return map[type] || '❓'
}
</script>

<style scoped>
.person-list {
  background: #f8f9fa;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 16px;
}

h3 {
  margin: 0 0 12px 0;
  font-size: 16px;
}

.empty {
  color: #999;
  font-size: 14px;
  text-align: center;
  padding: 20px;
}

.persons {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.person-card {
  background: white;
  padding: 12px;
  border-radius: 6px;
  border-left: 4px solid #28a745;
  min-width: 160px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.1);
}

.person-card.warning {
  border-left-color: #ffc107;
  background: #fff8e1;
}

.person-card.danger {
  border-left-color: #dc3545;
  background: #ffebee;
}

.person-id {
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 6px;
}

.behavior {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 4px;
}

.behavior-icon {
  font-size: 16px;
}

.behavior-text {
  font-size: 13px;
}

.duration, .confidence {
  font-size: 12px;
  color: #666;
}
</style>
