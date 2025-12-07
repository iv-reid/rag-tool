"""Setup configuration for Agency OS schemas library."""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="agency-os-schemas",
    version="1.0.0",
    author="Agency OS Team",
    description="Shared schemas for Agency OS - events, commands, and aggregates",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/your-org/agency-os-schemas",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.11",
    install_requires=[
        "pydantic>=2.5.0",
        "pydantic-settings>=2.5.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "pytest-cov>=4.1.0",
            "black>=23.7.0",
            "isort>=5.12.0",
            "mypy>=1.5.0",
            "ruff>=0.0.285",
        ],
    },
    package_data={
        "": ["py.typed"],
    },
    zip_safe=False,
)
