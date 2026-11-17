export interface HealthData {
  status: 'ok' | 'degraded' | 'unavailable'
  services: Record<string, string>
  versions: Record<string, string>
}

export interface HealthResponse {
  data: HealthData
  meta: {
    request_id: string
    schema_version: string
  }
}
