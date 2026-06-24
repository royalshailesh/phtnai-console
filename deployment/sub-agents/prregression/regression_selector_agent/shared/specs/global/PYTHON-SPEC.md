# Python Engineering Specification

**Version:** 1.1.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** Software Engineering
**Last Updated:** 2026-04-01

---

## 1. Purpose

This specification defines Python-specific engineering standards for Dutch Bros projects. It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) with Python tooling, patterns, and best practices.

**Applies to:** All Python projects including FastAPI, Django, AWS Lambda, CLI tools, data science, and libraries.

---

## 2. Tooling Requirements

| ID | Requirement | Level | Tool |
|----|-------------|-------|------|
| PY-TOOL-001 | Projects MUST use UV for package management | MUST | [uv](https://github.com/astral-sh/uv) |
| PY-TOOL-002 | Projects MUST use Ruff for linting and formatting | MUST | [ruff](https://github.com/astral-sh/ruff) |
| PY-TOOL-003 | Projects MUST use mypy for type checking | MUST | [mypy](https://mypy.readthedocs.io/) |
| PY-TOOL-004 | Projects MUST target Python 3.12+ | MUST | - |
| PY-TOOL-005 | Projects SHOULD use pytest for testing | SHOULD | [pytest](https://pytest.org/) |
| PY-TOOL-006 | Projects SHOULD use pre-commit hooks | SHOULD | [pre-commit](https://pre-commit.com/) |

### 2.1 UV Configuration

All projects must use UV for dependency management:

```bash
# Initialize new project
uv init my-project
cd my-project

# Add dependencies
uv add fastapi pydantic

# Add dev dependencies
uv add --dev pytest ruff mypy

# Run commands
uv run pytest
uv run ruff check .
```

### 2.2 pyproject.toml Structure

```toml
[project]
name = "my-project"
version = "0.1.0"
description = "Project description"
readme = "README.md"
requires-python = ">=3.12"
dependencies = [
    # Production dependencies
]

[project.scripts]
my-cli = "my_project.cli:main"

[dependency-groups]
dev = [
    "pytest>=8.0.0",
    "pytest-cov>=4.0.0",
    "ruff>=0.4.0",
    "mypy>=1.10.0",
    "pre-commit>=3.0.0",
]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W", "UP", "B", "C4", "SIM"]

[tool.mypy]
python_version = "3.12"
strict = true
warn_return_any = true
warn_unused_configs = true

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v --cov=src --cov-report=term-missing"
```

---

## 3. Code Style Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-STYLE-001 | All functions MUST have type hints | MUST | Type safety |
| PY-STYLE-002 | All public APIs MUST have docstrings | MUST | Documentation |
| PY-STYLE-003 | Line length MUST NOT exceed 100 characters | MUST | Readability |
| PY-STYLE-004 | Imports MUST be sorted (isort via Ruff) | MUST | Consistency |
| PY-STYLE-005 | f-strings SHOULD be preferred over .format() | SHOULD | Performance |
| PY-STYLE-006 | Walrus operator MAY be used for assignment expressions | MAY | Conciseness |

### 3.1 Type Hints

```python
# Good - fully typed
def calculate_total(items: list[Item], tax_rate: float = 0.08) -> Decimal:
    """Calculate total price including tax."""
    subtotal = sum(item.price for item in items)
    return subtotal * Decimal(1 + tax_rate)

# Bad - no types
def calculate_total(items, tax_rate=0.08):
    subtotal = sum(item.price for item in items)
    return subtotal * (1 + tax_rate)
```

### 3.2 Docstrings

Use Google-style docstrings:

```python
def process_order(order: Order, notify: bool = True) -> OrderResult:
    """Process a customer order.

    Args:
        order: The order to process.
        notify: Whether to send customer notification.

    Returns:
        The result of order processing.

    Raises:
        ValidationError: If order data is invalid.
        PaymentError: If payment processing fails.
    """
```

---

## 4. Data Validation Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-DATA-001 | External data MUST be validated with Pydantic | MUST | Type safety |
| PY-DATA-002 | API request/response models MUST use Pydantic | MUST | Serialization |
| PY-DATA-003 | Configuration SHOULD use pydantic-settings | SHOULD | Validation |
| PY-DATA-004 | Database models SHOULD use SQLModel or SQLAlchemy | SHOULD | ORM consistency |

### 4.1 Pydantic Models

```python
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime

class CustomerCreate(BaseModel):
    """Request model for creating a customer."""

    email: EmailStr
    name: str = Field(..., min_length=1, max_length=100)
    phone: str | None = None

class Customer(CustomerCreate):
    """Response model for a customer."""

    id: int
    created_at: datetime

    model_config = {"from_attributes": True}
```

### 4.2 Settings Management

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Application settings loaded from environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )

    database_url: str
    redis_url: str = "redis://localhost:6379"
    debug: bool = False

settings = Settings()
```

---

## 5. Framework-Specific Requirements

### 5.1 FastAPI

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-FAST-001 | Endpoints MUST use dependency injection | MUST | Testability |
| PY-FAST-002 | Endpoints MUST define response models | MUST | Documentation |
| PY-FAST-003 | Routers SHOULD be organized by domain | SHOULD | Maintainability |
| PY-FAST-004 | Background tasks SHOULD use FastAPI BackgroundTasks or Celery | SHOULD | Async processing |

```python
from fastapi import FastAPI, Depends, HTTPException, status
from typing import Annotated

app = FastAPI(title="Loyalty API", version="1.0.0")

# Dependency injection
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        yield session

DbSession = Annotated[AsyncSession, Depends(get_db)]

@app.get("/customers/{customer_id}", response_model=Customer)
async def get_customer(customer_id: int, db: DbSession) -> Customer:
    """Retrieve a customer by ID."""
    customer = await db.get(CustomerModel, customer_id)
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return customer
```

### 5.2 Django

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-DJ-001 | Views MUST use class-based views for CRUD | MUST | Consistency |
| PY-DJ-002 | Models MUST define `__str__` method | MUST | Admin usability |
| PY-DJ-003 | Queries SHOULD use `select_related`/`prefetch_related` | SHOULD | N+1 prevention |
| PY-DJ-004 | Settings SHOULD be split by environment | SHOULD | Configuration |

### 5.3 Data Science / Jupyter

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-DS-001 | Notebooks MUST be cleared of outputs before commit | MUST | Repo size |
| PY-DS-002 | Reusable code MUST be extracted to src/ modules | MUST | Testability |
| PY-DS-003 | Data sources MUST be documented | MUST | Reproducibility |
| PY-DS-004 | Notebooks SHOULD use nbval for testing | SHOULD | Validation |

```bash
# Use nbstripout to auto-clear outputs
uv add --dev nbstripout
nbstripout --install
```

### 5.4 AWS Lambda

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-LAMBDA-001 | WHEN building a Python Lambda container image THE SYSTEM SHALL include `opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http`, and `opentelemetry-instrumentation-aws-lambda` as production dependencies | MUST | OpenTelemetry instrumentation per OBSERVABILITY-SPEC OBS-008 |
| PY-LAMBDA-002 | WHEN instrumenting a Python Lambda handler THE SYSTEM SHALL use the `AwsLambdaInstrumentor` from the OpenTelemetry AWS Lambda instrumentation package and SHALL configure the OTel SDK to export traces via OTLP to the Datadog Lambda Extension | MUST | OTel-native instrumentation; Extension acts as OTLP collector |
| PY-LAMBDA-003 | WHEN structuring a Python Lambda project THE SYSTEM SHOULD follow the project layout defined in Section 5.4.2 | SHOULD | Consistency |

> **Existing services:** Services using `ddtrace` with `datadog_lambda.handler.handler` remain compliant per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) OBS-008 migration guidance, but SHOULD plan migration to OpenTelemetry SDK.

#### 5.4.1 Python Lambda Dockerfile

```dockerfile
# --------------- builder stage ---------------
FROM python:3.13-slim AS builder
WORKDIR /build
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen --no-dev
COPY src/ ./src/

# --------------- runtime stage ---------------
FROM public.ecr.aws/lambda/python:3.13

# Datadog Lambda Extension -- acts as OTLP collector for OpenTelemetry traces
COPY --from=public.ecr.aws/datadog/lambda-extension:<version> /opt/extensions/ /opt/extensions/

# Application code and dependencies
COPY --from=builder /build/.venv/lib/python3.13/site-packages/ ${LAMBDA_TASK_ROOT}/
COPY --from=builder /build/src/ ${LAMBDA_TASK_ROOT}/src/

CMD ["src.handler.handler"]
```

> **Cross-references:** The generic Lambda Dockerfile skeleton is in [CONTAINER-SPEC.md](./CONTAINER-SPEC.md) Section 6.2. Terraform environment variables and IAM configuration are in [TERRAFORM-SPEC.md](./TERRAFORM-SPEC.md) Section 10.4.5.

#### 5.4.2 Python Lambda Project Structure

```text
my-lambda/
├── src/
│   └── handler.py         # Lambda handler module
├── tests/
│   ├── conftest.py
│   └── test_handler.py
├── infra/                 # Terraform (see TERRAFORM-SPEC.md)
├── Dockerfile
├── pyproject.toml
└── README.md
```

#### 5.4.3 Dependencies

```toml
# In pyproject.toml
dependencies = [
    "opentelemetry-api",
    "opentelemetry-sdk",
    "opentelemetry-exporter-otlp-proto-http",
    "opentelemetry-instrumentation-aws-lambda",
    # ... application dependencies
]
```

---

## 6. Testing Requirements

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-TEST-001 | Tests MUST use pytest | MUST | Standard tooling |
| PY-TEST-002 | Tests MUST use fixtures for setup/teardown | MUST | Clean tests |
| PY-TEST-003 | Async code MUST use pytest-asyncio | MUST | Async testing |
| PY-TEST-004 | HTTP clients SHOULD use httpx for testing | SHOULD | Async support |
| PY-TEST-005 | Mocks SHOULD use pytest-mock or unittest.mock | SHOULD | Isolation |

### 6.1 Test Structure

```python
# tests/conftest.py
import pytest
from httpx import AsyncClient, ASGITransport
from my_app.main import app

@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as client:
        yield client

# tests/test_customers.py
import pytest

@pytest.mark.asyncio
async def test_create_customer_success(client):
    response = await client.post("/customers", json={
        "email": "test@example.com",
        "name": "Test User"
    })
    assert response.status_code == 201
    assert response.json()["email"] == "test@example.com"
```

---

## 7. Error Handling

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-ERR-001 | Custom exceptions MUST inherit from a base exception | MUST | Consistency |
| PY-ERR-002 | Exceptions MUST NOT expose internal details to clients | MUST | Security |
| PY-ERR-003 | All exceptions SHOULD be logged with context | SHOULD | Debugging |

### 7.1 Exception Hierarchy

```python
class AppError(Exception):
    """Base exception for application errors."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)

class ValidationError(AppError):
    """Raised when input validation fails."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message, code="VALIDATION_ERROR")
        self.field = field

class NotFoundError(AppError):
    """Raised when a resource is not found."""

    def __init__(self, resource: str, identifier: str | int):
        super().__init__(f"{resource} not found: {identifier}", code="NOT_FOUND")
```

---

## 8. Logging

| ID | Requirement | Level | Rationale |
|----|-------------|-------|-----------|
| PY-LOG-001 | Logging MUST use structlog for structured output | MUST | Observability |
| PY-LOG-002 | Log levels MUST be used appropriately | MUST | Signal/noise |
| PY-LOG-003 | Sensitive data MUST NOT be logged | MUST | Security |

### 8.1 Structlog Configuration

```python
import structlog

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
)

logger = structlog.get_logger()

# Usage
logger.info("order_processed", order_id=12345, total=99.99)
```

---

## 9. Project Structure

```
my-project/
├── src/
│   └── my_project/
│       ├── __init__.py
│       ├── main.py           # Application entry point
│       ├── config.py         # Settings
│       ├── models/           # Pydantic/DB models
│       ├── routers/          # API routes (FastAPI)
│       ├── services/         # Business logic
│       ├── repositories/     # Data access
│       └── utils/            # Shared utilities
├── tests/
│   ├── conftest.py
│   ├── unit/
│   └── integration/
├── pyproject.toml
├── README.md
└── .env.example
```

---

## 10. Pre-commit Configuration

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.4.0
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.10.0
    hooks:
      - id: mypy
        additional_dependencies: [pydantic]
```

---

## Appendix A: Ruff Rules

Recommended rule selection:

| Rule Set | Description |
|----------|-------------|
| E | pycodestyle errors |
| F | Pyflakes |
| I | isort |
| N | pep8-naming |
| W | pycodestyle warnings |
| UP | pyupgrade |
| B | flake8-bugbear |
| C4 | flake8-comprehensions |
| SIM | flake8-simplify |

---

## Appendix B: Changelog

| Version | Date | Changes |
|---------|------|---------|
| 1.1.0 | 2026-04-01 | Added Section 5.4 (AWS Lambda) with PY-LAMBDA-001/002/003 prescribing OpenTelemetry SDK instrumentation (per OBS-008), Python Lambda Dockerfile with Datadog Extension as OTLP collector, project structure, and OTel dependency guidance. Updated "Applies to" scope to include AWS Lambda. |
| 1.0.0 | 2026-01-21 | Initial release |
