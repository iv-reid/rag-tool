# Agency OS CLI Guide - Vercel Platform

Complete guide for the `agency-os` command-line interface for Vercel-based deployments.

## Table of Contents

- [Installation](#installation)
- [Quick Start](#quick-start)
- [Command Structure](#command-structure)
- [Command Reference](#command-reference)
- [Shell Completion](#shell-completion)
- [Examples](#examples)
- [Troubleshooting](#troubleshooting)

## Installation

The CLI is automatically installed when you install the project:

```bash
# Install in development mode
pip install -e .

# Verify installation
agency-os --version
agency-os --help
```

## Quick Start

```bash
# For new developers - complete setup
agency-os quickstart

# Or step by step:
cd frontend                  # Enter frontend directory
npm install                  # Install dependencies
agency-os env pull           # Pull environment variables from Vercel
agency-os dev                # Start development server

# Check the app
open http://localhost:3000   # View in browser
```

## Command Structure

The CLI is organized into logical command groups:

```
agency-os
├── dev             # Start development server
├── build           # Build for production
├── start           # Start production server
├── lint            # Run ESLint
├── format          # Format code (Prettier)
├── check           # Type check + lint
├── clean           # Clean build artifacts
├── init            # Initialize new project
├── quickstart      # Complete setup for new devs
├── test            # Testing commands
│   ├── unit        # Run Jest tests
│   ├── watch       # Watch mode
│   ├── e2e         # Playwright E2E tests
│   ├── ui          # Playwright UI
│   ├── coverage    # Coverage report
│   └── all         # Run all tests
├── deploy          # Deployment commands
│   ├── preview     # Deploy to preview
│   ├── prod        # Deploy to production
│   ├── link        # Link to Vercel project
│   └── status      # Check deployment status
├── env             # Environment management
│   ├── pull        # Pull from Vercel
│   ├── push        # Push to Vercel
│   └── list        # List env vars
├── db              # Database commands
│   ├── migrate     # Run migrations
│   ├── seed        # Seed database
│   ├── studio      # Open DB studio
│   └── console     # Vercel Postgres console
├── logs            # Log viewing
│   ├── tail        # Tail live logs
│   ├── latest      # Show latest
│   └── errors      # Error logs only
└── completion      # Shell completion
```

## Command Reference

### Development Commands

```bash
agency-os dev                # Start Next.js dev server (port 3000)
agency-os build              # Build for production
agency-os start              # Start production server
agency-os lint               # Run ESLint
agency-os format             # Format code with Prettier
agency-os check              # Type check + lint
```

### Testing Commands

```bash
agency-os test unit          # Run Jest unit tests
agency-os test watch         # Run tests in watch mode
agency-os test e2e           # Run Playwright E2E tests
agency-os test ui            # Open Playwright UI
agency-os test coverage      # Generate coverage report
agency-os test all           # Run all tests (unit + E2E)
```

### Deployment Commands

```bash
agency-os deploy preview     # Deploy to Vercel preview
agency-os deploy prod        # Deploy to production (with confirmation)
agency-os deploy link        # Link local project to Vercel
agency-os deploy status      # Check deployment status
```

### Environment Management

```bash
agency-os env pull           # Pull environment variables from Vercel
agency-os env push           # Push local .env to Vercel (with confirmation)
agency-os env list           # List Vercel environment variables
```

### Database Commands

```bash
agency-os db migrate         # Run database migrations
agency-os db seed            # Seed database with sample data
agency-os db studio          # Open database studio (Drizzle/Prisma)
agency-os db console         # Open Vercel Postgres console
```

⚠️ **Note:** Migration and seeding tools need to be configured. See setup instructions below.

### Log Viewing

```bash
agency-os logs tail          # Tail live logs from Vercel
agency-os logs latest        # Show latest logs
agency-os logs errors        # Show error logs only
```

### Project Management

```bash
agency-os init               # Initialize new Next.js project
agency-os clean              # Clean build artifacts and caches
agency-os check              # Run type check + lint
agency-os quickstart         # Complete setup for new developers
```

## Shell Completion

Enable tab completion for your shell:

### Bash

```bash
# Add to ~/.bashrc
eval "$(agency-os completion bash)"
```

### Zsh

```bash
# Add to ~/.zshrc
eval "$(agency-os completion zsh)"
```

### Fish

```bash
# Generate and save completion file
agency-os completion fish > ~/.config/fish/completions/agency-os.fish
```

## Examples

### Complete Development Workflow

```bash
# 1. Setup (first time only)
agency-os quickstart

# 2. Daily development
cd frontend
agency-os dev

# 3. Make changes, then test
agency-os test unit
agency-os test e2e

# 4. Check code quality
agency-os check
agency-os lint

# 5. Deploy to preview
agency-os deploy preview

# 6. Deploy to production (when ready)
agency-os deploy prod
```

### Testing Workflow

```bash
# Run unit tests in watch mode while developing
agency-os test watch

# Run all tests before committing
agency-os test all

# Check coverage
agency-os test coverage

# Run E2E tests with UI
agency-os test ui
```

### Environment Management

```bash
# Pull latest environment variables
agency-os env pull

# View current env vars
agency-os env list

# Push local changes to Vercel
agency-os env push
```

### Database Workflow

```bash
# Run migrations
agency-os db migrate

# Seed with sample data
agency-os db seed

# Open studio for visual editing
agency-os db studio

# View in Vercel console
agency-os db console
```

## Troubleshooting

### CLI Not Found

```bash
# Verify installation
pip show stream-lakehouse-rag

# Reinstall
pip install -e .

# Check PATH
which agency-os
```

### npm Command Not Found

Install Node.js:

**Windows:**
- Download from https://nodejs.org/

**macOS:**
```bash
brew install node
```

**Linux:**
```bash
# Ubuntu/Debian
sudo apt-get install nodejs npm

# Fedora
sudo dnf install nodejs npm
```

### Vercel CLI Not Found

```bash
# Install globally
npm install -g vercel

# Or use npx
npx vercel --version
```

### Environment Variables Missing

```bash
# Pull from Vercel
agency-os env pull

# Or manually create .env.local
cp .env.example .env.local
# Edit .env.local with your values
```

### Port Already in Use

```bash
# Kill process on port 3000
# Linux/macOS:
lsof -ti:3000 | xargs kill -9

# Windows:
netstat -ano | findstr :3000
taskkill /PID <PID> /F

# Or use different port
PORT=3001 agency-os dev
```

## Configuration

### Database Setup

The CLI includes database commands that need configuration:

**Option 1: Drizzle ORM** (Recommended)
```bash
cd frontend
npm install drizzle-orm @vercel/postgres drizzle-kit

# Create drizzle.config.ts
# Add migration scripts to package.json
```

**Option 2: Prisma**
```bash
cd frontend
npm install prisma @prisma/client

# Initialize Prisma
npx prisma init

# Add migration scripts to package.json
```

### Code Formatting

Add Prettier for code formatting:

```bash
cd frontend
npm install --save-dev prettier

# Add to package.json:
{
  "scripts": {
    "format": "prettier --write \"**/*.{ts,tsx,js,jsx,json,md}\""
  }
}
```

## Advanced Usage

### Custom npm Scripts

The CLI wraps npm scripts from `frontend/package.json`. Add custom commands:

```json
{
  "scripts": {
    "custom-task": "your-command-here"
  }
}
```

Then run: `cd frontend && npm run custom-task`

### CI/CD Integration

```yaml
# .github/workflows/deploy.yml
name: Deploy

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - run: pip install -e .
      - run: agency-os test all
      - run: agency-os deploy prod
```

## Help & Documentation

```bash
# Get help for any command
agency-os --help
agency-os test --help
agency-os deploy --help

# Show version
agency-os --version

# View this guide
cat CLI_GUIDE.md
```

## Additional Resources

- **Architecture**: See `frontend/ARCHITECTURE_SUMMARY.md`
- **Testing**: See `frontend/TESTING.md`
- **Deployment**: See `frontend/DEPLOYMENT.md`
- **Vercel Docs**: https://vercel.com/docs
- **Next.js Docs**: https://nextjs.org/docs

## Version History

- **v2.0.0** (2025-11-02)
  - Complete rewrite for Vercel-native architecture
  - Removed all Docker/GCP dependencies
  - Added Next.js development commands
  - Added Vercel deployment integration
  - Added testing commands (Jest + Playwright)
  - Added environment management
  - Added database commands (with migration support)
  - Added log viewing
  - Clean, focused CLI for modern development

- **v1.0.0** (Initial)
  - Basic Docker-based commands (deprecated)
