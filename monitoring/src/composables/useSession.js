import { ref, computed } from 'vue'
import { createSession, stopSession, getSession } from '../api/index.js'

/**
 * 会话管理 composable
 */
export function useSession() {
  const session = ref(null)
  const loading = ref(false)
  const error = ref(null)
  
  const isActive = computed(() => {
    return session.value && ['pending', 'running'].includes(session.value.status)
  })
  
  const sessionId = computed(() => session.value?.session_id)
  
  async function start(source, config = {}) {
    loading.value = true
    error.value = null
    
    try {
      const result = await createSession(source, config)
      session.value = result
      return result
    } catch (e) {
      error.value = e.message
      throw e
    } finally {
      loading.value = false
    }
  }
  
  async function stop() {
    if (!session.value) return
    
    loading.value = true
    error.value = null
    
    try {
      const result = await stopSession(session.value.session_id)
      session.value = { ...session.value, status: 'stopped', ...result }
      return result
    } catch (e) {
      error.value = e.message
      throw e
    } finally {
      loading.value = false
    }
  }
  
  async function refresh() {
    if (!session.value) return
    
    try {
      const result = await getSession(session.value.session_id)
      session.value = result
      return result
    } catch (e) {
      error.value = e.message
    }
  }
  
  function updateStatus(status) {
    if (session.value) {
      session.value = { ...session.value, ...status }
    }
  }
  
  function clear() {
    session.value = null
    error.value = null
  }
  
  return {
    session,
    loading,
    error,
    isActive,
    sessionId,
    start,
    stop,
    refresh,
    updateStatus,
    clear,
  }
}
