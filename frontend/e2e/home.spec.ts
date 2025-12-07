import { test, expect } from '@playwright/test'

test.describe('Home Page', () => {
  test('should display the home page with navigation cards', async ({ page }) => {
    await page.goto('/')

    // Check page title
    await expect(page).toHaveTitle(/Stream Lakehouse RAG/)

    // Check main heading
    await expect(page.getByRole('heading', { name: /Stream Lakehouse RAG Platform/i })).toBeVisible()

    // Check description
    await expect(page.getByText(/Production-ready event-sourced RAG platform/i)).toBeVisible()

    // Check navigation cards are present
    await expect(page.getByRole('link', { name: /RAG Query/i })).toBeVisible()
    await expect(page.getByRole('link', { name: /Documents/i })).toBeVisible()
    await expect(page.getByRole('link', { name: /Event Stream/i })).toBeVisible()
    await expect(page.getByRole('link', { name: /Admin/i })).toBeVisible()

    // Check feature list
    await expect(page.getByText(/Event Sourcing/i)).toBeVisible()
    await expect(page.getByText(/CQRS/i)).toBeVisible()
    await expect(page.getByText(/Vector Search/i)).toBeVisible()
  })

  test('should navigate to RAG Query page', async ({ page }) => {
    await page.goto('/')

    // Click on RAG Query card
    await page.getByRole('link', { name: /RAG Query/i }).click()

    // Should navigate to /rag
    await expect(page).toHaveURL(/\/rag/)
  })

  test('should navigate to Documents page', async ({ page }) => {
    await page.goto('/')

    // Click on Documents card
    await page.getByRole('link', { name: /Documents/i }).click()

    // Should navigate to /documents
    await expect(page).toHaveURL(/\/documents/)
  })

  test('should be responsive', async ({ page }) => {
    // Test mobile viewport
    await page.setViewportSize({ width: 375, height: 667 })
    await page.goto('/')

    // Navigation cards should stack on mobile
    await expect(page.getByRole('link', { name: /RAG Query/i })).toBeVisible()
  })

  test('should have proper meta tags', async ({ page }) => {
    await page.goto('/')

    // Check meta description
    const metaDescription = page.locator('meta[name="description"]')
    await expect(metaDescription).toHaveAttribute(
      'content',
      /Production-ready event-sourced RAG platform/
    )

    // Check keywords
    const metaKeywords = page.locator('meta[name="keywords"]')
    await expect(metaKeywords).toHaveAttribute('content', /RAG.*Vector Search/i)
  })
})
