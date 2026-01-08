<template>
  <div class="app">
    <header class="app-header">
      <h1>🏭 工厂监控平台</h1>
      <span class="subtitle">AI 行为检测系统</span>
    </header>
    
    <main class="app-main">
      <div class="left-panel">
        <VideoSourceInput
          :is-active="session.isActive.value"
          :loading="session.loading.value"
          :error="session.error.value"
          @start="handleStart"
          @stop="handleStop"
        />
        
        <SessionStatus
          v-if="session.session.value"
          :session="session.session.value"
          :connected="wsConnected"
        />
        
        <AlertPanel
          :alerts="alerts"
          @clear="alerts = []"
        />
      </div>
      
      <div class="right-panel">
        <PersonList :persons="currentPersons" />
        
        <DetectionLog
          :logs="detectionLogs"
          @clear="detectionLogs = []"
        />
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, watch, onUnmounted } from 'vue'
import { useSession } from './composables/useSession.js'
import { useWebSocket } from './composables/useWebSocket.js'

import VideoSourceInput from './components/VideoSourceInput.vue'
import SessionStatus from './components/SessionStatus.vue'
import PersonList from './components/PersonList.vue'
import AlertPanel from './components/AlertPanel.vue'
import DetectionLog from './components/DetectionLog.vue'

// 会话管理
const session = useSession()

// 实时数据
const currentPersons = ref([])
const alerts = ref([])
const detectionLogs = ref([])

// WebSocket 连接状态
const wsConnected = ref(false)
let wsInstance = null

// 启动分析
async function handleStart({ source, config }) {
  try {
    await session.start(source, config)
    
    // 连接 WebSocket
    connectWebSocket()
  } catch (e) {
    console.error('启动失败:', e)
  }
}

// 停止分析
async function handleStop() {
  disconnectWebSocket()
  
  try {
    await session.stop()
  } catch (e) {
    console.error('停止失败:', e)
  }
  
  // 清空实时数据
  currentPersons.value = []
}

// 连接 WebSocket
function connectWebSocket() {
  if (!session.sessionId.value) return
  
  wsInstance = useWebSocket(session.sessionId.value, {
    onConnect: () => {
      wsConnected.value = true
    },
    onDisconnect: () => {
      wsConnected.value = false
    },
    onDetection: (msg) => {
      // 更新当前人员
      currentPersons.value = msg.persons
      
      // 添加到日志
      detectionLogs.value.push(msg)
      
      // 更新会话状态
      session.updateStatus({
        frames_processed: msg.frame_idx + 1,
        current_persons: msg.persons.length,
      })
    },
    onAlert: (msg) => {
      alerts.value.push(msg.alert)
      
      // 更新告警计数
      session.updateStatus({
        alerts_count: alerts.value.length,
      })
    },
    onStatus: (msg) => {
      session.updateStatus(msg)
    },
    onSessionEnded: (msg) => {
      wsConnected.value = false
      session.updateStatus({
        status: 'stopped',
        ...msg.final_stats,
      })
    },
    onError: (msg) => {
      console.error('WebSocket 错误:', msg)
    },
  })
  
  wsInstance.connect()
}

// 断开 WebSocket
function disconnectWebSocket() {
  if (wsInstance) {
    wsInstance.disconnect()
    wsInstance = null
  }
  wsConnected.value = false
}

// 清理
onUnmounted(() => {
  disconnectWebSocket()
})
</script>

<style>
* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  background: #e9ecef;
  min-height: 100vh;
}

.app {
  max-width: 1400px;
  margin: 0 auto;
  padding: 20px;
}

.app-header {
  text-align: center;
  margin-bottom: 24px;
}

.app-header h1 {
  font-size: 28px;
  color: #333;
  margin-bottom: 4px;
}

.subtitle {
  color: #666;
  font-size: 14px;
}

.app-main {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

@media (max-width: 900px) {
  .app-main {
    grid-template-columns: 1fr;
  }
}

.left-panel, .right-panel {
  display: flex;
  flex-direction: column;
}
</style>
