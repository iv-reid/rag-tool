from pathlib import Path

import pytest


@pytest.mark.unit
def test_expected_directories_present():
    required_dirs = [
        Path("apps"),
        Path("services"),
        Path("libs"),
        Path("infra"),
        Path("docs"),
    ]

    missing = [str(directory) for directory in required_dirs if not directory.is_dir()]
    assert not missing, f"Missing expected directories: {', '.join(missing)}"


@pytest.mark.unit
@pytest.mark.parametrize(
    "doc_path, forbidden_snippets",
    [
        (
            Path("docs/v2-ops-version.md"),
            {
                "../MIGRATION_GUIDE.md",
                "../V2_RELEASE_SUMMARY.md",
                "pip install -r services/api/requirements.txt",
            },
        ),
        (
            Path("docs/v2-ops-architecture.md"),
            {"requirements.txt"},
        ),
        (
            Path("docs/v2-ops-execution-plan.md"),
            {"pip install -e ./libs/eventbus"},
        ),
    ],
)
def test_ops_docs_do_not_reference_legacy_tooling(doc_path: Path, forbidden_snippets: set[str]):
    content = doc_path.read_text(encoding="utf-8")

    offenders = {snippet for snippet in forbidden_snippets if snippet in content}
    assert not offenders, (
        f"Legacy tooling references present in {doc_path}: "
        f"{', '.join(sorted(offenders))}"
    )


@pytest.mark.unit
def test_primary_ops_docs_recommend_pyproject_install():
    doc_paths = [
        Path("docs/v2-ops-version.md"),
        Path("docs/v2-ops-execution-plan.md"),
        Path("docs/v2-ops-README.md"),
    ]

    expected_phrase = "pip install -e \".[dev]\""
    missing = [str(path) for path in doc_paths if expected_phrase not in path.read_text(encoding="utf-8")]
    assert not missing, (
        "Docs should reference the repo-level pyproject installation command: "
        f"{', '.join(missing)}"
    )


@pytest.mark.unit
def test_all_sprint_testing_docs_present_with_core_sections():
    sprint_docs = [
        Path("docs/v2-ops-sprint-zero-testing.md"),
        Path("docs/v2-ops-sprint-one-testing.md"),
        Path("docs/v2-ops-sprint-two-testing.md"),
        Path("docs/v2-ops-sprint-three-testing.md"),
        Path("docs/v2-ops-sprint-four-testing.md"),
        Path("docs/v2-ops-sprint-five-testing.md"),
    ]

    missing_files = [str(doc) for doc in sprint_docs if not doc.is_file()]
    assert not missing_files, f"Missing sprint testing docs: {', '.join(missing_files)}"

    required_sections = ["Scope Recap", "Testing Objectives", "Quality Gates", "Test Inventory"]
    docs_missing_sections: list[str] = []

    for doc in sprint_docs:
        content = doc.read_text(encoding="utf-8")
        if any(section not in content for section in required_sections):
            docs_missing_sections.append(str(doc))

    assert not docs_missing_sections, (
        "Sprint testing docs must include core sections (Scope Recap, Testing Objectives, "
        "Quality Gates, Test Inventory): " + ", ".join(docs_missing_sections)
    )
