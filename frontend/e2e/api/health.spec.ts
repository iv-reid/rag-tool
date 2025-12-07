import { test, expect } from '@playwright/test'

test.describe('API: /api/health', () => {
  test('should return health status', async ({ request }) => {
    const response = await request.get('/api/health')

    expect(response.ok()).toBeTruthy()
    expect(response.status()).toBe(200)

    const data = await response.json()

    expect(data).toHaveProperty('status')
    expect(data).toHaveProperty('version', '2.0.0')
    expect(data).toHaveProperty('timestamp')
    expect(data).toHaveProperty('checks')

    expect(data.checks).toHaveProperty('database')
    expect(data.checks).toHaveProperty('event_bus')
    expect(data.checks).toHaveProperty('vector_search')
    expect(data.checks).toHaveProperty('llm')
  })

  test('should have correct content type', async ({ request }) => {
    const response = await request.get('/api/health')

    expect(response.headers()['content-type']).toContain('application/json')
  })

  test('should have cache-control headers', async ({ request }) => {
    const response = await request.get('/api/health')

    expect(response.headers()['cache-control']).toBe('no-store, must-revalidate')
  })

  test('should return timestamp in ISO format', async ({ request }) => {
    const response = await request.get('/api/health')
    const data = await response.json()

    // Validate ISO 8601 format
    const isoRegex = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/
    expect(data.timestamp).toMatch(isoRegex)

    // Validate it's a valid date
    const timestamp = new Date(data.timestamp)
    expect(timestamp.toString()).not.toBe('Invalid Date')
  })
})
