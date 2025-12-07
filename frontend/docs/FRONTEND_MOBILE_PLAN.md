# Frontend & Mobile Application Plan

**Version**: 2.0.0
**Date**: 2025-11-02
**Status**: Planning

Plan for building modern frontend and mobile applications on top of the Vercel-native RAG platform.

---

## Executive Summary

Build a complete multi-platform application suite:
- **Web App** (Next.js + React) - Primary interface
- **Mobile App** (React Native + Expo) - iOS & Android
- **Admin Portal** (Next.js) - Internal management

All applications consume the same Vercel-hosted API layer with Vercel-native services.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                   Client Applications                    │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   Web App    │  │  Mobile App  │  │ Admin Portal │ │
│  │  (Next.js)   │  │(React Native)│  │  (Next.js)   │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘ │
└─────────┼──────────────────┼──────────────────┼─────────┘
          │                  │                  │
          └──────────────────┼──────────────────┘
                             │
                  ┌──────────▼──────────┐
                  │   API Layer         │
                  │  (Next.js API       │
                  │   Routes)           │
                  └──────────┬──────────┘
                             │
          ┌──────────────────┼──────────────────┐
          │                  │                  │
          ▼                  ▼                  ▼
    ┌──────────┐      ┌──────────┐      ┌──────────┐
    │ Postgres │      │  Vector  │      │    KV    │
    │          │      │  Search  │      │  Cache   │
    └──────────┘      └──────────┘      └──────────┘
```

---

## 1. Web Application (Primary Interface)

### Technology Stack

- **Framework**: Next.js 14 (App Router)
- **UI Library**: React 18
- **Styling**: Tailwind CSS + shadcn/ui
- **State Management**: TanStack Query (React Query)
- **Auth**: NextAuth.js + JWT
- **Deployment**: Vercel

### Core Features

#### 1.1 Authentication & Authorization
```
- User login/signup
- OAuth providers (Google, GitHub)
- JWT token management
- Role-based access control (RBAC)
- Multi-tenancy support
```

#### 1.2 RAG Query Interface
```
- Natural language search bar
- Real-time streaming responses
- Source citation display
- Query history
- Saved searches
- Share results
```

#### 1.3 Document Management
```
- Upload documents (PDF, DOCX, TXT)
- Document viewer
- Document metadata editor
- Privacy level controls
- Bulk operations
- Search & filter
```

#### 1.4 Analytics Dashboard
```
- Query metrics
- Usage statistics
- Cost tracking
- Performance monitoring
- User activity
```

#### 1.5 Settings & Preferences
```
- Profile management
- API key management
- Notification preferences
- Theme customization
- Account settings
```

### Page Structure

```
/                           # Landing page
/login                      # Authentication
/signup                     # User registration
/dashboard                  # Main dashboard
/search                     # RAG query interface
/documents                  # Document management
  /documents/upload         # Upload documents
  /documents/[id]           # Document detail
/history                    # Query history
/analytics                  # Analytics dashboard
/settings                   # User settings
/settings/api-keys          # API key management
/settings/billing           # Billing & usage
```

### UI Components (shadcn/ui)

```typescript
// Key components to implement
- Button, Input, Textarea
- Card, Dialog, Sheet
- Table, DataTable
- Dropdown, Select
- Toast, Alert
- Command (search)
- Skeleton (loading states)
- Badge, Avatar
- Tabs, Accordion
- Progress, Spinner
```

### State Management Strategy

```typescript
// React Query for server state
const { data, isLoading } = useQuery({
  queryKey: ['documents'],
  queryFn: fetchDocuments,
})

// Zustand for UI state
const useUIStore = create((set) => ({
  sidebarOpen: true,
  theme: 'light',
  toggleSidebar: () => set((state) => ({
    sidebarOpen: !state.sidebarOpen
  })),
}))
```

---

## 2. Mobile Application (Cross-Platform)

### Technology Stack

- **Framework**: React Native + Expo
- **Navigation**: Expo Router
- **UI Library**: React Native Paper / Tamagui
- **State Management**: TanStack Query + Zustand
- **Auth**: expo-auth-session + JWT
- **Deployment**: EAS Build & Submit

### Core Features

#### 2.1 Mobile-Optimized UI
```
- Bottom tab navigation
- Swipe gestures
- Pull-to-refresh
- Haptic feedback
- Native animations
- Offline support
```

#### 2.2 RAG Query (Mobile)
```
- Voice input support
- Camera document scan
- Push notifications for results
- Share to other apps
- Quick actions
```

#### 2.3 Document Capture
```
- Camera integration
- Photo library access
- Document scanner
- OCR processing
- Upload queue
```

#### 2.4 Offline Capabilities
```
- Cache recent queries
- Queue uploads
- Sync when online
- Local search history
```

### Screen Structure

```
(tabs)
  /search                   # Main search interface
  /documents                # Document list
  /history                  # Query history
  /profile                  # User profile

(auth)
  /login                    # Login screen
  /signup                   # Signup screen

(modals)
  /camera                   # Document scan
  /settings                 # Settings modal
```

### Platform-Specific Features

```typescript
// iOS specific
- Face ID / Touch ID
- 3D Touch quick actions
- Siri shortcuts
- iOS share extension

// Android specific
- Fingerprint auth
- Android sharing
- App shortcuts
- Background sync
```

---

## 3. Admin Portal

### Technology Stack

- **Framework**: Next.js 14 (App Router)
- **UI Library**: shadcn/ui + Recharts
- **Auth**: NextAuth.js (admin roles)
- **Deployment**: Vercel (separate project)

### Core Features

#### 3.1 User Management
```
- User list & search
- User details & activity
- Role assignment
- Account suspension
- Usage quotas
```

#### 3.2 System Monitoring
```
- Real-time metrics dashboard
- Service health checks
- Error tracking
- Performance monitoring
- Cost analytics
```

#### 3.3 Content Moderation
```
- Review uploaded documents
- Flag inappropriate content
- Manual approval queue
- Audit logs
```

#### 3.4 Configuration
```
- Feature flags
- Rate limiting rules
- API key management
- System settings
```

---

## 4. Shared API Layer

### API Endpoints (Already Implemented)

```typescript
// Health Check
GET /api/health

// RAG Query
POST /api/rag/query
{
  "question": "What is...",
  "account_id": "acc-123",
  "top_k": 5,
  "use_tools": false
}

// Future endpoints to add:
POST /api/auth/login
POST /api/auth/signup
POST /api/auth/refresh
GET  /api/user/profile
POST /api/documents/upload
GET  /api/documents
GET  /api/documents/:id
DELETE /api/documents/:id
GET  /api/history
POST /api/analytics/track
```

### API Client (Shared)

```typescript
// lib/api-client.ts
import { createClient } from '@/lib/api'

const api = createClient({
  baseURL: process.env.NEXT_PUBLIC_API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Type-safe API calls
export const ragQuery = async (question: string) => {
  return api.post<RAGQueryResponse>('/api/rag/query', {
    question,
  })
}
```

---

## 5. Implementation Phases

### Phase 1: Foundation (Weeks 1-2)

**Web App:**
- [ ] Set up Next.js project structure
- [ ] Implement authentication (NextAuth.js)
- [ ] Create base layout & navigation
- [ ] Add shadcn/ui components
- [ ] Implement API client
- [ ] Create landing page

**Mobile:**
- [ ] Set up Expo project
- [ ] Configure navigation (Expo Router)
- [ ] Implement auth flow
- [ ] Create base components
- [ ] Set up API client

### Phase 2: Core Features (Weeks 3-5)

**Web App:**
- [ ] RAG query interface
- [ ] Document upload & management
- [ ] Query history
- [ ] Real-time streaming responses
- [ ] Source citation display

**Mobile:**
- [ ] Search interface
- [ ] Document camera capture
- [ ] Upload functionality
- [ ] Query history
- [ ] Offline support

### Phase 3: Advanced Features (Weeks 6-8)

**Web App:**
- [ ] Analytics dashboard
- [ ] Settings & preferences
- [ ] API key management
- [ ] Billing integration
- [ ] Advanced search filters

**Mobile:**
- [ ] Voice input
- [ ] Push notifications
- [ ] Background sync
- [ ] Share extensions
- [ ] Biometric auth

### Phase 4: Admin Portal (Weeks 9-10)

**Admin:**
- [ ] User management
- [ ] System monitoring
- [ ] Content moderation
- [ ] Analytics & reporting
- [ ] Configuration panel

### Phase 5: Polish & Launch (Weeks 11-12)

**All Apps:**
- [ ] Performance optimization
- [ ] Security audit
- [ ] Accessibility (WCAG 2.1 AA)
- [ ] E2E testing
- [ ] App Store submissions
- [ ] Production deployment

---

## 6. Technology Decisions

### Why Next.js for Web?

✅ **Pros:**
- Server-side rendering (SSR) for SEO
- API routes built-in
- Vercel optimized
- React 18 features
- TypeScript support

### Why React Native + Expo?

✅ **Pros:**
- True native performance
- Single codebase (iOS + Android)
- OTA updates with EAS Update
- Rich ecosystem
- Expo SDK features (camera, auth, etc.)

### Why shadcn/ui?

✅ **Pros:**
- Copy-paste components (full control)
- Tailwind CSS based
- Accessible by default
- Customizable
- No npm bloat

---

## 7. Design System

### Color Palette

```css
/* Light Mode */
--background: 0 0% 100%
--foreground: 222.2 84% 4.9%
--primary: 221.2 83.2% 53.3%
--secondary: 210 40% 96.1%
--muted: 210 40% 96.1%
--accent: 210 40% 96.1%

/* Dark Mode */
--background: 222.2 84% 4.9%
--foreground: 210 40% 98%
--primary: 217.2 91.2% 59.8%
/* ... */
```

### Typography

```css
font-family: 'Inter', sans-serif;

/* Heading Scale */
h1: 2.5rem (40px)
h2: 2rem (32px)
h3: 1.5rem (24px)
h4: 1.25rem (20px)

/* Body */
body: 1rem (16px)
small: 0.875rem (14px)
```

### Spacing

```css
/* Tailwind spacing scale */
1  = 0.25rem (4px)
2  = 0.5rem (8px)
4  = 1rem (16px)
6  = 1.5rem (24px)
8  = 2rem (32px)
12 = 3rem (48px)
16 = 4rem (64px)
```

---

## 8. API Documentation

### Authentication Flow

```typescript
// 1. Login
POST /api/auth/login
{
  "email": "user@example.com",
  "password": "secure-password"
}
// Returns: { access_token, refresh_token, user }

// 2. Use access token
GET /api/user/profile
Headers: { Authorization: "Bearer <access_token>" }

// 3. Refresh when expired
POST /api/auth/refresh
{
  "refresh_token": "<refresh_token>"
}
// Returns: { access_token, refresh_token }
```

### Error Handling

```typescript
// Standard error response
{
  "error": "Error message",
  "code": "ERROR_CODE",
  "details": { ... }
}

// Common error codes
- AUTH_REQUIRED (401)
- FORBIDDEN (403)
- NOT_FOUND (404)
- RATE_LIMIT_EXCEEDED (429)
- INTERNAL_ERROR (500)
```

---

## 9. Development Environment

### Prerequisites

```bash
# Node.js & npm
node >= 18.0.0
npm >= 9.0.0

# For mobile development
# Install Expo CLI
npm install -g expo-cli

# For iOS (macOS only)
Xcode 14+
CocoaPods

# For Android
Android Studio
Android SDK
```

### Project Setup

```bash
# Web application
cd frontend
npm install
npm run dev

# Mobile application
cd mobile
npm install
npm start

# Admin portal
cd admin
npm install
npm run dev
```

---

## 10. Testing Strategy

### Web App Testing

```bash
# Unit tests (Jest)
npm test

# Component tests (React Testing Library)
npm run test:components

# E2E tests (Playwright)
npm run test:e2e

# Type checking
npm run type-check
```

### Mobile Testing

```bash
# Unit tests
npm test

# Component tests
npm run test:components

# E2E tests (Detox)
npm run test:e2e:ios
npm run test:e2e:android
```

---

## 11. Deployment Strategy

### Web App (Vercel)

```bash
# Preview deployment
npm run deploy

# Production deployment
npm run deploy:prod

# Or connect GitHub for auto-deploy
```

### Mobile App (EAS)

```bash
# iOS build
eas build --platform ios

# Android build
eas build --platform android

# Submit to stores
eas submit --platform ios
eas submit --platform android
```

### Admin Portal (Vercel)

```bash
# Separate Vercel project
vercel --prod
```

---

## 12. Cost Estimates

### Monthly Costs

**Vercel (All Apps):**
- Hobby: $0/month
- Pro (recommended): $20/month per member

**Mobile (EAS):**
- Free tier: $0/month (limited builds)
- Production: $29/month (priority builds)

**Backend Services (from frontend):**
- Postgres: $0-15/month
- Upstash Vector: $0-10/month
- OpenAI API: $0.50-5/month
- **Total Backend**: $5-50/month

**Total Monthly Cost:**
- Development: ~$30/month
- Production (small scale): ~$75/month
- Production (scale): ~$150/month

---

## 13. Security Considerations

### Authentication Security

- [ ] Secure JWT storage (httpOnly cookies)
- [ ] CSRF protection
- [ ] Rate limiting on auth endpoints
- [ ] Password hashing (bcrypt)
- [ ] OAuth2 flow security
- [ ] Session management

### API Security

- [ ] Input validation (Zod)
- [ ] SQL injection prevention (Prepared statements)
- [ ] XSS protection (Content Security Policy)
- [ ] CORS configuration
- [ ] API rate limiting (Vercel KV)
- [ ] Request signing

### Mobile Security

- [ ] Secure token storage (Keychain/Keystore)
- [ ] SSL pinning
- [ ] Biometric authentication
- [ ] Jailbreak/root detection
- [ ] Code obfuscation
- [ ] Encrypted local storage

---

## 14. Performance Targets

### Web App

- First Contentful Paint (FCP): < 1.5s
- Largest Contentful Paint (LCP): < 2.5s
- Time to Interactive (TTI): < 3.5s
- Lighthouse Score: > 90

### Mobile App

- App launch time: < 2s
- Screen transition: < 300ms
- API response: < 500ms
- Smooth 60fps animations

---

## 15. Accessibility (a11y)

### WCAG 2.1 AA Compliance

- [ ] Keyboard navigation
- [ ] Screen reader support
- [ ] Color contrast ratios
- [ ] Focus indicators
- [ ] Alt text for images
- [ ] ARIA labels
- [ ] Form validation messages

---

## 16. Monitoring & Analytics

### Application Monitoring

```typescript
// Vercel Analytics (Web)
import { Analytics } from '@vercel/analytics'
<Analytics />

// Sentry (Error tracking)
import * as Sentry from "@sentry/nextjs"
Sentry.init({ dsn: "..." })

// PostHog (Product analytics)
import posthog from 'posthog-js'
posthog.init('...')
```

### Mobile Analytics

```typescript
// Expo Analytics
import * as Analytics from 'expo-analytics'

// Firebase Analytics
import analytics from '@react-native-firebase/analytics'
await analytics().logEvent('search_query', { query })
```

---

## Next Steps

1. **Review & Approve** this plan
2. **Set up repositories** (web, mobile, admin)
3. **Create project boards** (GitHub Projects)
4. **Begin Phase 1** (Foundation)

---

**Ready to build?** Let's create world-class applications! 🚀
