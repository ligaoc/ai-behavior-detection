/**
 * API 调用封装
 */

const API_BASE = '/api/v1/stream'

/**
 * 创建分析会话
 * @param {string} source - 视频源地址
 * @param {object} config - 会话配置
 */
export async function createSession(source, config = {}) {
  const response = await fetch(`${API_BASE}/sessions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      source,
      source_type: 'auto',
      config: {
        sample_interval: config.sampleInterval || 1.0,
        alert_thresholds: config.alertThresholds || null,
      },
    }),
  })
  
  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.error_message || '创建会话失败')
  }
  
  return response.json()
}

/**
 * 获取会话列表
 * @param {boolean} includeStopped - 是否包含已停止的会话
 */
export async function listSessions(includeStopped = false) {
  const response = await fetch(
    `${API_BASE}/sessions?include_stopped=${includeStopped}`
  )
  
  if (!response.ok) {
    throw new Error('获取会话列表失败')
  }
  
  return response.json()
}

/**
 * 获取会话详情
 * @param {string} sessionId - 会话 ID
 */
export async function getSession(sessionId) {
  const response = await fetch(`${API_BASE}/sessions/${sessionId}`)
  
  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.error_message || '获取会话详情失败')
  }
  
  return response.json()
}

/**
 * 停止会话
 * @param {string} sessionId - 会话 ID
 */
export async function stopSession(sessionId) {
  const response = await fetch(`${API_BASE}/sessions/${sessionId}`, {
    method: 'DELETE',
  })
  
  if (!response.ok) {
    const error = await response.json()
    throw new Error(error.error_message || '停止会话失败')
  }
  
  return response.json()
}

/**
 * 获取系统配置
 */
export async function getConfig() {
  const response = await fetch(`${API_BASE}/config`)
  
  if (!response.ok) {
    throw new Error('获取配置失败')
  }
  
  return response.json()
}
