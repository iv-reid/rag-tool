#!/usr/bin/env python3
"""
Comprehensive test coverage analysis script.
Analyzes source files vs test files and identifies gaps.
"""
import os
from pathlib import Path
from typing import Dict, List, Set, Tuple
import re

# Define layer patterns
LAYERS = {
    'domain': ['domain/', 'aggregates/'],
    'application': ['usecases/', 'services/', 'commands/'],
    'infrastructure': ['adapters/', 'infra/'],
    'ports': ['ports/'],
    'handlers': ['handlers/'],
}

def find_python_files(root: Path, exclude_patterns: List[str] = None) -> List[Path]:
    """Find all Python files excluding test and config files."""
    if exclude_patterns is None:
        exclude_patterns = ['__pycache__', '.venv', 'tests/', 'conftest.py', '__init__.py']

    python_files = []
    for py_file in root.rglob('*.py'):
        # Skip if matches any exclude pattern
        if any(pattern in str(py_file) for pattern in exclude_patterns):
            continue
        python_files.append(py_file)

    return python_files

def find_test_files(root: Path) -> List[Path]:
    """Find all test files."""
    test_files = []
    for py_file in root.rglob('test_*.py'):
        test_files.append(py_file)
    return test_files

def get_layer(file_path: Path) -> str:
    """Determine which layer a file belongs to."""
    path_str = str(file_path)
    for layer_name, patterns in LAYERS.items():
        for pattern in patterns:
            if pattern in path_str:
                return layer_name
    return 'other'

def find_placeholders_in_file(file_path: Path) -> List[Tuple[int, str]]:
    """Find TODO, FIXME, NotImplementedError, and empty pass statements."""
    placeholders = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f, 1):
                line_stripped = line.strip()
                # Check for placeholders
                if any(marker in line for marker in ['TODO', 'FIXME', 'XXX', 'HACK']):
                    placeholders.append((i, line.strip()))
                elif 'NotImplementedError' in line or 'raise NotImplemented' in line:
                    placeholders.append((i, line.strip()))
                elif re.match(r'^\s*pass\s*$', line) and 'class' not in line:
                    placeholders.append((i, line.strip()))
    except Exception as e:
        print(f"Error reading {file_path}: {e}")

    return placeholders

def analyze_module_coverage():
    """Analyze test coverage across all modules."""
    root = Path('.')

    # Find all services/modules
    modules = {}

    # Scan major directories
    for directory in ['api', 'embedder', 'rag', 'services', 'libs', 'utils', 'shared']:
        if Path(directory).exists():
            modules[directory] = {
                'source_files': find_python_files(Path(directory)),
                'test_files': find_test_files(Path(directory)),
            }

    # Analyze each module
    results = {}
    for module_name, files in modules.items():
        source_files = files['source_files']
        test_files = files['test_files']

        # Categorize by layer
        by_layer = {}
        for layer in list(LAYERS.keys()) + ['other']:
            by_layer[layer] = {
                'source_files': [],
                'test_files': [],
            }

        for src_file in source_files:
            layer = get_layer(src_file)
            by_layer[layer]['source_files'].append(src_file)

        for test_file in test_files:
            layer = get_layer(test_file)
            by_layer[layer]['test_files'].append(test_file)

        results[module_name] = {
            'total_source': len(source_files),
            'total_tests': len(test_files),
            'by_layer': by_layer,
            'source_files': source_files,
            'test_files': test_files,
        }

    return results

def find_untested_files(results: Dict) -> Dict[str, List[Path]]:
    """Identify source files without corresponding tests."""
    untested = {}

    for module_name, data in results.items():
        source_files = data['source_files']
        test_files = data['test_files']

        # Extract base names from test files (remove test_ prefix)
        test_basenames = set()
        for test_file in test_files:
            # Extract the module being tested
            name = test_file.stem.replace('test_', '')
            test_basenames.add(name)

        # Check which source files lack tests
        module_untested = []
        for src_file in source_files:
            # Skip special files
            if src_file.stem in ['__main__', 'worker', 'main', 'app', 'config', 'setup']:
                continue

            # Check if there's a corresponding test
            if src_file.stem not in test_basenames:
                module_untested.append(src_file)

        if module_untested:
            untested[module_name] = module_untested

    return untested

def main():
    """Main analysis function."""
    print("=" * 80)
    print("COMPREHENSIVE TEST COVERAGE ANALYSIS")
    print("=" * 80)
    print()

    # 1. Analyze module coverage
    print("1. MODULE COVERAGE ANALYSIS")
    print("-" * 80)
    results = analyze_module_coverage()

    total_source = 0
    total_tests = 0

    for module_name, data in sorted(results.items()):
        print(f"\n{module_name.upper()}:")
        print(f"  Source files: {data['total_source']}")
        print(f"  Test files: {data['total_tests']}")

        if data['total_source'] > 0:
            coverage_pct = (data['total_tests'] / data['total_source']) * 100
            print(f"  Coverage ratio: {coverage_pct:.1f}%")

        # Layer breakdown
        print(f"\n  By Layer:")
        for layer in ['domain', 'application', 'infrastructure', 'ports', 'handlers', 'other']:
            layer_data = data['by_layer'][layer]
            src_count = len(layer_data['source_files'])
            test_count = len(layer_data['test_files'])
            if src_count > 0 or test_count > 0:
                print(f"    {layer:15s}: {src_count:2d} source | {test_count:2d} tests")

        total_source += data['total_source']
        total_tests += data['total_tests']

    print(f"\n{'TOTALS':15s}: {total_source} source files | {total_tests} test files")
    if total_source > 0:
        overall_coverage = (total_tests / total_source) * 100
        print(f"{'Overall ratio':15s}: {overall_coverage:.1f}%")

    # 2. Find untested files
    print("\n\n2. UNTESTED SOURCE FILES")
    print("-" * 80)
    untested = find_untested_files(results)

    if not untested:
        print("✅ All source files have corresponding tests!")
    else:
        for module_name, files in sorted(untested.items()):
            print(f"\n{module_name.upper()} ({len(files)} untested files):")
            for file_path in sorted(files):
                rel_path = file_path.relative_to('.')
                layer = get_layer(file_path)
                print(f"  [{layer:15s}] {rel_path}")

    # 3. Find placeholders
    print("\n\n3. PLACEHOLDER FUNCTIONALITY ANALYSIS")
    print("-" * 80)

    all_placeholders = {}
    for module_name, data in results.items():
        for src_file in data['source_files']:
            placeholders = find_placeholders_in_file(src_file)
            if placeholders:
                rel_path = src_file.relative_to('.')
                all_placeholders[rel_path] = placeholders

    if not all_placeholders:
        print("✅ No placeholders found!")
    else:
        print(f"Found placeholders in {len(all_placeholders)} files:\n")
        for file_path, placeholders in sorted(all_placeholders.items()):
            print(f"\n{file_path} ({len(placeholders)} items):")
            for line_num, line_content in placeholders:
                print(f"  Line {line_num:4d}: {line_content[:80]}")

    # 4. Summary
    print("\n\n4. SUMMARY")
    print("-" * 80)

    untested_count = sum(len(files) for files in untested.values())
    placeholder_count = sum(len(p) for p in all_placeholders.values())

    print(f"Total source files: {total_source}")
    print(f"Total test files: {total_tests}")
    print(f"Untested source files: {untested_count}")
    print(f"Placeholder items found: {placeholder_count}")

    if untested_count == 0 and placeholder_count == 0:
        print("\n[OK] EXCELLENT: Full test coverage with no placeholders!")
    elif untested_count == 0:
        print(f"\n[WARNING] GOOD: Full test coverage, but {placeholder_count} placeholders to address")
    elif placeholder_count == 0:
        print(f"\n[WARNING] GOOD: No placeholders, but {untested_count} files need tests")
    else:
        print(f"\n[ACTION REQUIRED]:")
        print(f"   - Add tests for {untested_count} untested files")
        print(f"   - Implement {placeholder_count} placeholder items")

if __name__ == '__main__':
    main()
