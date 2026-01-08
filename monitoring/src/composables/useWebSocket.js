import { ref, onUnmounted } from 'vue'

/**
 * WebSocket 连接管理 composable
 * @param {string} sessionId - 会话 ID
 * @param {object} handlers - 消息处理器
 */
export function useWebSocket(sessionId, handlers = {}) {
  const connected = ref(false)
  const error = ref(null)
  
  let ws = null
  let reconnectTimer = null
  const maxReconnectAttempts = 3
  let reconnectAttempts = 0
  
  function getWsUrl() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const host = window.location.host
    return `${protocol}//${host}/ws/v1/sessions/${sessionId}`
  }
  
  function connect() {
    if (ws && ws.readyState === WebSocket.OPEN) {
      return
    }
    
    const url = getWsUrl()
    ws = new WebSocket(url)
    
    ws.onopen = () => {
      connected.value = true
      error.value = null
      reconnectAttempts = 0
      handlers.onConnect?.()
    }
    
    ws.onclose = (event) => {
      connected.value = false
      handlers.onDisconnect?.(event)
      
      // 尝试重连
      if (reconnectAttempts < maxReconnectAttempts && !event.wasClean) {
        reconnectAttempts++
        reconnectTimer = setTimeout(connect, 2000 * reconnectAttempts)
      }
    }
    
    ws.onerror = (e) => {
      error.value = 'WebSocket 连接错误'
      handlers.onError?.(e)
    }
    
    ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data)
        
        switch (message.type) {
          case 'detection':
            handlers.onDetection?.(message)
            break
          case 'alert':
            handlers.onAlert?.(message)
            break
          case 'status':
            handlers.onStatus?.(message)
            break
          case 'error':
            handlers.onError?.(message)
            break
          case 'session_ended':
            handlers.onSessionEnded?.(message)
            break
          case 'pong':
            // 心跳响应
            break
          default:
            console.log('未知消息类型:', message.type)
        }
      } catch (e) {
        console.error('解析消息失败:', e)
      }
    }
  }
  
  function disconnect() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    
    if (ws) {
      ws.close()
      ws = null
    }
    
    connected.value = false
  }
  
  function sendPing() {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send('ping')
    }
  }
  
  onUnmounted(() => {
    disconnect()
  })
  
  return {
    connected,
    error,
    connect,
    disconnect,
    sendPing,
  }
}
