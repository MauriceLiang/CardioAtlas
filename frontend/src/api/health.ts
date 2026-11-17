import type { HealthResponse } from './types'

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch('/api/v1/health', { signal })
  const body = await response.json()
  if (!response.ok) {
    throw new Error(body?.error?.message || '后端健康检查失败')
  }
  return body as HealthResponse
}
