"""
Test runner script for stream-lakehouse-rag project.

This script helps run tests for each service independently or all together.
It handles path configuration and provides helpful error messages.

Usage:
    python run_tests.py                    # Run all tests
    python run_tests.py api                # Run API tests only
    python run_tests.py rag                # Run RAG tests only
    python run_tests.py embedder           # Run Embedder tests only
    python run_tests.py utils              # Run Utils tests only
    python run_tests.py --install-deps     # Install test dependencies first
"""

import argparse
import subprocess
import sys
from pathlib import Path

# Project root
ROOT_DIR = Path(__file__).parent

# Service directories
SERVICES = {
    "api": ROOT_DIR / "api",
    "rag": ROOT_DIR / "rag",
    "embedder": ROOT_DIR / "embedder",
    "utils": ROOT_DIR / "utils",
}


def install_dependencies(service_name: str) -> None:
    """Install dependencies for a service."""
    service_dir = SERVICES[service_name]
    requirements_file = service_dir / "requirements.txt"

    if not requirements_file.exists():
        print(f"Warning: No requirements.txt found for {service_name}")
        return

    print(f"\n{'='*60}")
    print(f"Installing dependencies for {service_name}...")
    print(f"{'='*60}")

    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(requirements_file)],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print(f"Error installing dependencies for {service_name}:")
        print(result.stderr)
    else:
        print(f"Dependencies installed successfully for {service_name}")


def run_tests(service_name: str, verbose: bool = True) -> int:
    """Run tests for a specific service."""
    service_dir = SERVICES[service_name]
    tests_dir = service_dir / "tests"

    if not tests_dir.exists():
        print(f"Warning: No tests directory found for {service_name}")
        return 0

    print(f"\n{'='*60}")
    print(f"Running tests for {service_name}...")
    print(f"{'='*60}")

    # Override pyproject.toml coverage settings if pytest-cov is not installed
    pytest_args = [
        "-m", "pytest",
        "--override-ini=addopts=",
        "-v" if verbose else "-q",
        "--tb=short",
        str(tests_dir),
    ]

    result = subprocess.run(
        [sys.executable] + pytest_args,
        cwd=str(service_dir),
        capture_output=False,
    )

    return result.returncode


def main():
    parser = argparse.ArgumentParser(
        description="Run tests for stream-lakehouse-rag services"
    )
    parser.add_argument(
        "service",
        nargs="?",
        choices=["all", "api", "rag", "embedder", "utils"],
        default="all",
        help="Service to test (default: all)",
    )
    parser.add_argument(
        "--install-deps",
        action="store_true",
        help="Install dependencies before running tests",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Run tests in quiet mode",
    )

    args = parser.parse_args()

    # Determine which services to test
    services_to_test = list(SERVICES.keys()) if args.service == "all" else [args.service]

    # Install dependencies if requested
    if args.install_deps:
        for service in services_to_test:
            install_dependencies(service)

    # Run tests
    total_failures = 0
    results = {}

    for service in services_to_test:
        return_code = run_tests(service, verbose=not args.quiet)
        results[service] = "PASSED" if return_code == 0 else "FAILED"
        if return_code != 0:
            total_failures += 1

    # Summary
    print(f"\n{'='*60}")
    print("TEST SUMMARY")
    print(f"{'='*60}")
    for service, status in results.items():
        status_icon = "✓" if status == "PASSED" else "✗"
        print(f"{status_icon} {service.upper()}: {status}")

    print(f"\nTotal: {len(results)} services, {len(results) - total_failures} passed, {total_failures} failed")

    return 1 if total_failures > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
