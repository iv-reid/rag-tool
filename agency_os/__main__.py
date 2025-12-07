"""
Agency OS CLI - Vercel-Native Platform CLI

Comprehensive command-line interface for the Vercel-based Stream Lakehouse RAG platform.

Features:
- Next.js development and build commands
- Vercel deployment and environment management
- Database migrations and seeding
- Testing (Jest + Playwright)
- Code quality tools
"""

import subprocess
import sys
import os
from typing import Optional
from pathlib import Path

import click

# Try to import rich for better output, fall back to basic output
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    RICH_AVAILABLE = True
    console = Console()
except ImportError:
    RICH_AVAILABLE = False
    console = None

# Detect if we're in frontend directory
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
IS_IN_FRONTEND = Path.cwd().name == "frontend" or Path.cwd() == FRONTEND_DIR


def run_npm(command: str, cwd: Optional[Path] = None, check: bool = True) -> None:
    """Run an npm command with proper error handling."""
    work_dir = cwd or (FRONTEND_DIR if not IS_IN_FRONTEND else Path.cwd())

    try:
        subprocess.run(
            ["npm", "run"] + command.split(),
            cwd=work_dir,
            check=check
        )
    except subprocess.CalledProcessError as e:
        if RICH_AVAILABLE:
            console.print(f"[red]✗ Error running 'npm run {command}'[/red]")
        else:
            click.echo(click.style(f"✗ Error running 'npm run {command}'", fg='red'), err=True)
        sys.exit(e.returncode)
    except FileNotFoundError:
        if RICH_AVAILABLE:
            console.print("[red]✗ Error: 'npm' command not found. Please install Node.js.[/red]")
        else:
            click.echo(click.style("✗ Error: 'npm' command not found. Please install Node.js.", fg='red'), err=True)
        sys.exit(1)


def run_vercel(command: str, check: bool = True) -> None:
    """Run a Vercel CLI command."""
    try:
        subprocess.run(
            ["vercel"] + command.split(),
            check=check
        )
    except subprocess.CalledProcessError as e:
        if RICH_AVAILABLE:
            console.print(f"[red]✗ Error running 'vercel {command}'[/red]")
        else:
            click.echo(click.style(f"✗ Error running 'vercel {command}'", fg='red'), err=True)
        sys.exit(e.returncode)
    except FileNotFoundError:
        if RICH_AVAILABLE:
            console.print("[red]✗ Error: 'vercel' command not found. Run: npm install -g vercel[/red]")
        else:
            click.echo(click.style("✗ Error: 'vercel' command not found. Run: npm install -g vercel", fg='red'), err=True)
        sys.exit(1)


def success(message: str):
    """Print success message."""
    if RICH_AVAILABLE:
        console.print(f"[green]✓ {message}[/green]")
    else:
        click.echo(click.style(f"✓ {message}", fg='green'))


def info(message: str):
    """Print info message."""
    if RICH_AVAILABLE:
        console.print(f"[cyan]ℹ {message}[/cyan]")
    else:
        click.echo(click.style(f"ℹ {message}", fg='cyan'))


def warning(message: str):
    """Print warning message."""
    if RICH_AVAILABLE:
        console.print(f"[yellow]⚠ {message}[/yellow]")
    else:
        click.echo(click.style(f"⚠ {message}", fg='yellow'))


@click.group()
@click.version_option(version="2.0.0", prog_name="agency-os")
def cli():
    """
    Agency OS - Vercel-Native RAG Platform CLI

    Manage your Next.js application, Vercel deployments, database, and more.
    """
    pass


# ============================================================================
# Development Commands
# ============================================================================

@cli.command()
def dev():
    """Start Next.js development server (http://localhost:3000)."""
    info("Starting Next.js development server...")
    run_npm("dev")


@cli.command()
def build():
    """Build Next.js application for production."""
    info("Building Next.js application...")
    run_npm("build")
    success("Build complete!")


@cli.command()
def start():
    """Start Next.js production server."""
    info("Starting production server...")
    run_npm("start")


@cli.command()
def lint():
    """Run ESLint on the codebase."""
    info("Running linter...")
    run_npm("lint")
    success("Linting complete!")


@cli.command()
def format():
    """Format code with Prettier (if configured)."""
    info("Formatting code...")
    try:
        run_npm("format")
        success("Code formatted!")
    except:
        warning("No format script found. Install Prettier and add 'format' script to package.json")


# ============================================================================
# Testing Commands
# ============================================================================

@cli.group()
def test():
    """Testing commands (Jest + Playwright)."""
    pass


@test.command()
def unit():
    """Run Jest unit tests."""
    info("Running unit tests...")
    run_npm("test")


@test.command()
def watch():
    """Run Jest tests in watch mode."""
    info("Starting test watcher...")
    run_npm("test:watch")


@test.command()
def e2e():
    """Run Playwright E2E tests."""
    info("Running E2E tests...")
    run_npm("test:e2e")


@test.command()
def ui():
    """Open Playwright test UI."""
    info("Opening Playwright UI...")
    run_npm("test:ui")


@test.command()
def coverage():
    """Run tests with coverage report."""
    info("Running tests with coverage...")
    run_npm("test:coverage")


@test.command()
def all():
    """Run all tests (unit + E2E)."""
    info("Running all tests...")
    run_npm("test")
    run_npm("test:e2e")
    success("All tests complete!")


# ============================================================================
# Deployment Commands
# ============================================================================

@cli.group()
def deploy():
    """Vercel deployment commands."""
    pass


@deploy.command()
def preview():
    """Deploy to Vercel preview environment."""
    info("Deploying to preview...")
    run_npm("deploy")
    success("Preview deployment complete!")


@deploy.command()
def prod():
    """Deploy to Vercel production."""
    if click.confirm('⚠️  Deploy to PRODUCTION?', abort=True):
        info("Deploying to production...")
        run_npm("deploy:prod")
        success("Production deployment complete!")


@deploy.command()
def link():
    """Link local project to Vercel project."""
    info("Linking to Vercel project...")
    run_vercel("link")
    success("Project linked!")


@deploy.command()
def status():
    """Check deployment status."""
    run_vercel("inspect")


# ============================================================================
# Environment Management
# ============================================================================

@cli.group()
def env():
    """Environment variable management."""
    pass


@env.command()
def pull():
    """Pull environment variables from Vercel."""
    info("Pulling environment variables...")
    run_npm("vercel:env")
    success("Environment variables updated!")


@env.command()
def push():
    """Push local .env to Vercel."""
    if click.confirm('⚠️  Push local environment to Vercel?', abort=True):
        run_vercel("env add")


@env.command()
def list():
    """List Vercel environment variables."""
    run_vercel("env ls")


# ============================================================================
# Database Commands
# ============================================================================

@cli.group()
def db():
    """Database management (Vercel Postgres)."""
    pass


@db.command()
def migrate():
    """Run database migrations."""
    info("Running database migrations...")
    warning("Migrations not yet configured. Add migration tool (e.g., Drizzle, Prisma)")


@db.command()
def seed():
    """Seed database with sample data."""
    info("Seeding database...")
    warning("Seed script not yet configured. Create db/seed.ts script")


@db.command()
def studio():
    """Open database studio (if using Drizzle/Prisma)."""
    info("Opening database studio...")
    warning("Studio not configured. Install Drizzle Studio or Prisma Studio")


@db.command()
def console():
    """Open Vercel Postgres console."""
    info("Opening Vercel console...")
    click.echo("Visit: https://vercel.com/dashboard → Storage → Postgres")


# ============================================================================
# Logs & Monitoring
# ============================================================================

@cli.group()
def logs():
    """View deployment logs."""
    pass


@logs.command()
def tail():
    """Tail live logs from Vercel."""
    info("Tailing logs...")
    run_vercel("logs --follow")


@logs.command()
def latest():
    """Show latest logs."""
    run_vercel("logs")


@logs.command()
def errors():
    """Show error logs only."""
    run_vercel("logs --level error")


# ============================================================================
# Project Management
# ============================================================================

@cli.command()
def init():
    """Initialize a new Next.js project with Agency OS."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[cyan]Agency OS Project Initialization[/cyan]\n\n"
            "This will set up:\n"
            "• Next.js 14 with App Router\n"
            "• TypeScript & Tailwind CSS\n"
            "• Vercel Postgres integration\n"
            "• Upstash Vector for RAG\n"
            "• Testing setup (Jest + Playwright)\n\n"
            "[yellow]Run this in an empty directory[/yellow]",
            title="🚀 Initialize Project",
            border_style="cyan"
        ))

    if click.confirm('Continue?', abort=True):
        info("Creating Next.js app...")
        subprocess.run(["npx", "create-next-app@latest", ".", "--typescript", "--tailwind", "--app"])
        info("Installing dependencies...")
        subprocess.run(["npm", "install", "@vercel/postgres", "@upstash/vector"])
        success("Project initialized! Run 'agency-os dev' to start")


@cli.command()
def clean():
    """Clean build artifacts and caches."""
    if click.confirm('⚠️  Clean .next, node_modules/.cache, and build artifacts?'):
        info("Cleaning build artifacts...")
        work_dir = FRONTEND_DIR if not IS_IN_FRONTEND else Path.cwd()

        paths_to_clean = [
            work_dir / ".next",
            work_dir / "node_modules" / ".cache",
            work_dir / ".swc",
        ]

        for path in paths_to_clean:
            if path.exists():
                import shutil
                shutil.rmtree(path)
                click.echo(f"Removed: {path.name}")

        success("Cleanup complete!")


@cli.command()
def check():
    """Run type checking and linting."""
    info("Running type check...")
    try:
        subprocess.run(["npx", "tsc", "--noEmit"], cwd=FRONTEND_DIR if not IS_IN_FRONTEND else Path.cwd(), check=True)
        success("No type errors!")
    except subprocess.CalledProcessError:
        warning("Type errors found")

    info("Running linter...")
    run_npm("lint")


# ============================================================================
# Quick Start
# ============================================================================

@cli.command()
def quickstart():
    """
    Complete quickstart for new developers.

    Installs dependencies, pulls env vars, and starts dev server.
    """
    info("Starting quickstart sequence...")

    work_dir = FRONTEND_DIR if not IS_IN_FRONTEND else Path.cwd()

    # Install dependencies
    info("Installing dependencies...")
    subprocess.run(["npm", "install"], cwd=work_dir, check=True)

    # Pull environment variables
    info("Pulling environment variables...")
    try:
        run_npm("vercel:env")
    except:
        warning("Couldn't pull env vars. Create .env.local manually or run: vercel env pull")

    # Start dev server
    info("Starting development server...")

    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[green]Quickstart Complete![/green]\n\n"
            "[cyan]Development server starting at:[/cyan]\n"
            "  • http://localhost:3000\n\n"
            "[cyan]Useful commands:[/cyan]\n"
            "  • agency-os test unit    - Run unit tests\n"
            "  • agency-os test e2e     - Run E2E tests\n"
            "  • agency-os check        - Type check + lint\n"
            "  • agency-os deploy preview - Deploy preview\n\n"
            "[yellow]Press Ctrl+C to stop the server[/yellow]",
            title="🚀 Agency OS Ready",
            border_style="green"
        ))
    else:
        success("Quickstart complete!")
        click.echo("\nDevelopment server starting at: http://localhost:3000")
        click.echo("\nUseful commands:")
        click.echo("  • agency-os test unit")
        click.echo("  • agency-os test e2e")
        click.echo("  • agency-os deploy preview")

    run_npm("dev")


# ============================================================================
# Shell Completion
# ============================================================================

@cli.command()
@click.argument('shell', type=click.Choice(['bash', 'zsh', 'fish']))
def completion(shell: str):
    """
    Generate shell completion script.

    SHELL: Shell type (bash, zsh, or fish)

    \b
    Usage:
        # Bash - add to ~/.bashrc
        eval "$(agency-os completion bash)"

        # Zsh - add to ~/.zshrc
        eval "$(agency-os completion zsh)"

        # Fish - save to completions
        agency-os completion fish > ~/.config/fish/completions/agency-os.fish
    """
    if RICH_AVAILABLE:
        console.print(f"[cyan]# {shell.upper()} completion for agency-os[/cyan]")
        console.print(f"[yellow]# Add this to your ~/.{shell}rc file:[/yellow]")

        if shell == 'bash':
            console.print('[green]eval "$(agency-os completion bash)"[/green]')
        elif shell == 'zsh':
            console.print('[green]eval "$(agency-os completion zsh)"[/green]')
        elif shell == 'fish':
            console.print('[green]agency-os completion fish > ~/.config/fish/completions/agency-os.fish[/green]')

        console.print()

    # Generate completion using Click's native support
    click.echo(f'_AGENCY_OS_COMPLETE={shell}_source agency-os')


if __name__ == "__main__":
    cli()
