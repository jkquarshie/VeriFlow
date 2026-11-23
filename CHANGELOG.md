# Changelog

All notable changes to the VeriFlow project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-23

### Added
- **Engine Auto-Selection**: Automatic detection and routing for Stata, R, and Python estimation scripts.
- **EViews Bridge**: Compatibility stub (`bridge_eviews.py`) and target (`vf estimate-eviews`).
- **Security Hardening**:
  - Command whitelisting in `vf` wrapper to prevent command injection.
  - Path and credential masking in `doctor.py`.
  - Comprehensive `.gitignore` to prevent credential exposure.
- **Automated Test Suite**: Unit tests covering environment detection, figure generation, and wrapper validation (`make test`).
- **CI/CD Integration**: GitHub Actions workflow testing Python 3.9, 3.10, and 3.11 with linting (`ruff`) and dependency vulnerability checks (`pip-audit`).
- **Structured Logging & Caching**: JSON-formatted log rotation and local request caching with throttles for OpenAlex searches.
- **Containerization**: Base `Dockerfile` and `.dockerignore` for consistent environments.
