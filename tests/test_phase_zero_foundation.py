from __future__ import annotations

from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.unit
def test_shared_libraries_structure():
    """Ensure foundational shared libraries exist for event-driven architecture."""
    required_packages = {
        ROOT / "libs" / "eventbus": {"producer.py", "consumer.py", "dlq.py"},
        ROOT / "libs" / "schemas": set(),
        ROOT / "libs" / "clients": {"base.py", "command_api.py"},
        ROOT / "shared": {"exceptions.py", "logging_config.py", "middleware.py"},
    }

    missing_packages: list[str] = []
    missing_files: list[str] = []

    for package_path, required_files in required_packages.items():
        if not package_path.exists():
            missing_packages.append(str(package_path.relative_to(ROOT)))
            continue

        for filename in required_files:
            if filename and not (package_path / filename).exists():
                missing_files.append(f"{package_path.relative_to(ROOT)}/{filename}")

    errors: list[str] = []
    if missing_packages:
        errors.append(f"Missing foundational packages: {', '.join(missing_packages)}")
    if missing_files:
        errors.append(f"Missing foundational files: {', '.join(missing_files)}")

    assert not errors, "; ".join(errors)


@pytest.mark.unit
def test_observability_stack_present():
    """Confirm observability services/configurations are in place."""
    compose_file = ROOT / "docker-compose.yml"
    compose_content = compose_file.read_text(encoding="utf-8")

    required_services = {"prometheus", "grafana", "loki", "promtail"}
    missing_services = {service for service in required_services if f"{service}:" not in compose_content}

    assert not missing_services, f"Missing observability services in docker-compose.yml: {', '.join(sorted(missing_services))}"

    required_configs = [
        ROOT / "infra" / "prometheus" / "prometheus.yml",
        ROOT / "infra" / "grafana" / "datasources",
        ROOT / "infra" / "loki" / "loki-config.yml",
        ROOT / "infra" / "loki" / "promtail-config.yml",
        ROOT / "infra" / "OBSERVABILITY_QUICKSTART.md",
    ]

    missing_configs = [str(path.relative_to(ROOT)) for path in required_configs if not path.exists()]
    assert not missing_configs, f"Missing observability config files: {', '.join(missing_configs)}"


@pytest.mark.unit
def test_phase_zero_documentation_and_workflow():
    """Ensure documentation structure and developer workflow references are available."""
    required_docs = [
        ROOT / "docs" / "v2-ops-README.md",
        ROOT / "docs" / "v2-ops-project-plan.md",
        ROOT / "docs" / "v2-ops-sprint-zero-testing.md",
        ROOT / "docs" / "v2-ops-version.md",
        ROOT / "infra" / "README.md",
    ]

    missing_docs = [str(doc.relative_to(ROOT)) for doc in required_docs if not doc.exists()]
    assert not missing_docs, f"Missing foundational documentation: {', '.join(missing_docs)}"

    makefile_content = (ROOT / "Makefile").read_text(encoding="utf-8")
    required_targets = {"up:", "down:", "lint:", "test:"}

    missing_targets = {target for target in required_targets if target not in makefile_content}
    assert not missing_targets, f"Makefile missing developer workflow targets: {', '.join(sorted(missing_targets))}"

    onboarding_phrase = "Local Setup"
    docs_readme_content = (ROOT / "docs" / "v2-ops-README.md").read_text(encoding="utf-8")
    assert onboarding_phrase in docs_readme_content, "Developer quick start section missing in docs/v2-ops-README.md"
