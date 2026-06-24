# Terraform Engineering Specification

**Version:** 1.6.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** DevOps / Platform Engineering
**Last Updated:** 2026-04-01

---

## 1. Purpose

This specification defines Terraform and Infrastructure as Code (IaC) standards for Dutch Bros projects. It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) with Terraform patterns, security requirements, and AWS best practices.

**Applies to:** All infrastructure code including AWS, GCP, Azure, and multi-cloud deployments.

---

## 2. Tooling Requirements

| ID          | Requirement                                        | Level  | Tool                                                  |
| ----------- | -------------------------------------------------- | ------ | ----------------------------------------------------- |
| TF-TOOL-001 | WHEN defining the Terraform toolchain THE SYSTEM SHALL use Terraform >= 1.14.0 | MUST   | [terraform](https://terraform.io/)                    |
| TF-TOOL-002 | WHEN defining Terraform linting THE SYSTEM SHALL use tflint | MUST   | [tflint](https://github.com/terraform-linters/tflint) |
| TF-TOOL-003 | WHEN defining Terraform security scanning THE SYSTEM SHALL use checkov | MUST   | [checkov](https://www.checkov.io/)                    |
| TF-TOOL-004 | WHEN defining Terraform documentation generation THE SYSTEM SHALL use terraform-docs | MUST   | [terraform-docs](https://terraform-docs.io/)          |
| TF-TOOL-005 | WHEN defining Terraform developer workflows THE SYSTEM SHOULD use pre-commit hooks | SHOULD | [pre-commit](https://pre-commit.com/)                 |
| TF-TOOL-006 | WHEN defining Terraform test strategy THE SYSTEM SHOULD use Terratest | SHOULD | [terratest](https://terratest.gruntwork.io/)          |
| TF-TOOL-007 | WHEN defining Terraform resource or data source blocks THE SYSTEM SHALL derive those definitions from the authoritative provider documentation for the exact resource or data source and provider version in use | MUST   | Provider documentation                                |

### 2.1 Version Constraints

```hcl
terraform {
  required_version = ">= 1.14.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}
```

### 2.2 Authoritative Provider Documentation

For Terraform resources and data sources, the authoritative contract is the provider documentation for the exact resource or data source and provider version in use. Definitions MUST align required arguments, optional arguments, computed attributes, and behavioral constraints to that documentation before merge.

---

## 3. State Management

| ID           | Requirement                                                                     | Level  | Rationale          |
| ------------ | ------------------------------------------------------------------------------- | ------ | ------------------ |
| TF-STATE-001 | WHEN storing Terraform state THE SYSTEM SHALL store it remotely | MUST   | Collaboration                 |
| TF-STATE-002 | WHEN configuring S3 state locking THE SYSTEM SHALL use `use_lockfile = true` | MUST   | Prevent corruption            |
| TF-STATE-003 | WHEN storing Terraform state THE SYSTEM SHALL encrypt it at rest | MUST   | Security                      |
| TF-STATE-004 | WHEN storing Terraform state THE SYSTEM SHOULD version it | SHOULD | Recovery                      |
| TF-STATE-005 | WHEN storing Terraform state THE SYSTEM SHALL ensure it does not contain secrets | MUST   | Security                      |
| TF-STATE-006 | WHEN configuring Terraform state storage THE SYSTEM SHALL use the centralized state bucket (`dutchbros-org-tfstate`) | MUST   | Standardization               |
| TF-STATE-007 | WHEN configuring backend state paths THE SYSTEM SHALL use a stable `workspace_key_prefix` derived from the repository or stack identity | MUST   | Organization                  |
| TF-STATE-008 | WHEN configuring an S3 backend THE SYSTEM SHALL set `assume_role.role_arn` to the build-account `state-bucket-role` ARN and SHALL set `assume_role.session_name` to `readonly-state` | MUST   | Standardized read-only access |

### 3.1 AWS Backend Configuration

```hcl
# backend.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  backend "s3" {
    bucket               = "dutchbros-org-tfstate"
    workspace_key_prefix = "<repository-name>"
    key                  = "terraform.tfstate"
    region               = "us-west-2"
    use_lockfile         = true
    assume_role = {
      role_arn     = "arn:aws:iam::<build-account-id>:role/state-bucket-role"
      session_name = "readonly-state"
    }
  }
}
```

> **Note:** For single-stack repositories, the `workspace_key_prefix` SHOULD match the repository name. Combined with workspace selection, this produces state paths like `<repository-name>/dev/terraform.tfstate`.
>
> **Backend role requirement:** Backend state access always uses the build account `state-bucket-role` with `session_name = "readonly-state"`. Do NOT substitute workload roles or alternate session names.
>
> **Execution context split:** Checked-in backend configuration defaults to `readonly-state` so developers can initialize and plan without write-oriented state permissions. CI workflows MAY override backend session behavior at runtime when privileged GitLab runners require elevated state operations. That override MUST be runtime-only and MUST NOT be committed back into Terraform source files.

### 3.2 State Bucket Setup

```hcl
# Bootstrap module for state infrastructure
resource "aws_s3_bucket" "terraform_state" {
  bucket = "dutchbros-org-tfstate"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}
```

### 3.3 State Prefix Strategy

Use a state prefix that reflects how stacks are organized:

- **Single-stack repository:** use the repository name as the prefix.
- **Multi-stack repository:** use a stable service or domain sub-prefix to avoid workspace collisions when multiple roots target the same account.

```text
# Single-stack repo
workspace_key_prefix = "procurement-reconciliation"

# Multi-stack repo
workspace_key_prefix = "platform-services/feature-flags"
workspace_key_prefix = "terraform-infrastructure/portal"
```

### 3.4 Remote State Consumption

When consuming remote state, read from the same centralized backend and declare the producer workspace explicitly:

```hcl
data "terraform_remote_state" "build" {
  backend = "s3"

  config = {
    bucket               = "dutchbros-org-tfstate"
    workspace_key_prefix = "terraform-infrastructure"
    key                  = "terraform.tfstate"
    region               = "us-west-2"
    use_lockfile         = true
    assume_role = {
      role_arn     = "arn:aws:iam::<build-account-id>:role/state-bucket-role"
      session_name = "readonly-state"
    }
  }

  workspace = "build"
}
```

---

## 4. Project Structure

| ID            | Requirement                                                    | Level  | Rationale     |
| ------------- | -------------------------------------------------------------- | ------ | ------------- |
| TF-STRUCT-001 | WHEN defining environments within a Terraform root THE SYSTEM SHALL use separate workspaces for those environments | MUST   | Isolation     |
| TF-STRUCT-002 | WHEN reusable Terraform logic is identified THE SYSTEM SHOULD place it in modules | SHOULD | DRY           |
| TF-STRUCT-003 | WHEN managing state within a Terraform root THE SYSTEM SHALL keep separate state for each workspace | MUST   | Safety        |
| TF-STRUCT-004 | WHEN declaring Terraform variables THE SYSTEM SHALL include descriptions | MUST   | Documentation |
| TF-STRUCT-005 | WHEN defining environment tfvars THE SYSTEM SHALL store them in `<workspace>/<workspace>.tfvars` | MUST   | Convention    |
| TF-STRUCT-006 | WHEN stacks share ownership, lifecycle, or delivery tooling THE SYSTEM MAY permit multiple Terraform roots in a repository | MAY    | Flexibility   |
| TF-STRUCT-007 | WHEN a repository contains multiple Terraform roots THE SYSTEM SHALL define a backend, provider configuration, and workspace/tfvars layout for each root | MUST   | Isolation     |

### 4.1 Single-Root Repository Structure

A single Terraform root directory uses workspaces for environment separation. Workspace-specific variable files live in subdirectories named after their workspace. This remains the default pattern for application repositories with one stack.

```
infra/
├── backend.tf              # Backend and required_providers
├── provider.tf             # AWS provider with assume_role
├── variables.tf            # Input variables
├── locals.tf               # Local values
├── data.tf                 # Data sources
├── outputs.tf              # Output values
├── main.tf                 # Primary resources (or split by concern)
├── dev/
│   └── dev.tfvars          # Dev workspace variables
├── stage/
│   └── stage.tfvars        # Stage workspace variables
├── prod/
│   └── prod.tfvars         # Prod workspace variables
├── .tflint.hcl
└── .pre-commit-config.yaml
```

> **Key principle:** One Terraform configuration, multiple workspaces. Environment-specific values are driven entirely through tfvars files. Do NOT duplicate `.tf` files per environment.

### 4.2 Multi-Root Terraform Monorepo

Pure Terraform mono-repos MAY contain multiple Terraform roots. Each root behaves like an independent stack with its own backend, providers, workspaces, and tfvars:

```text
terraform-infrastructure/
├── dev/
│   ├── backend.tf
│   ├── provider.tf
│   └── dev/dev.tfvars
├── stage/
│   ├── backend.tf
│   ├── provider.tf
│   └── stage/stage.tfvars
├── portal/
│   ├── backend.tf
│   ├── provider.tf
│   ├── dev/dev.tfvars
│   ├── stage/stage.tfvars
│   └── prod/prod.tfvars
└── loyalty/
    ├── backend.tf
    ├── provider.tf
    ├── dev/dev.tfvars
    ├── stage/stage.tfvars
    └── prod/prod.tfvars
```

### 4.3 Application Repository `infra/` Layout

Application repositories MAY also contain multiple Terraform roots under `infra/` when a single repo deploys multiple stacks:

```text
application-repo/
├── src/
├── Dockerfile
└── infra/
    ├── platform/
    │   ├── backend.tf
    │   ├── provider.tf
    │   └── dev/dev.tfvars
    └── data/
        ├── backend.tf
        ├── provider.tf
        └── dev/dev.tfvars
```

Use service or domain sub-prefixes in `workspace_key_prefix` when these roots target the same account and would otherwise collide on workspace names.

### 4.4 Provider Configuration

The provider uses workspace-driven role assumption to target the correct AWS account:

```hcl
# provider.tf
provider "aws" {
  region = "us-west-2"

  assume_role {
    role_arn     = "arn:aws:iam::${local.account_ids[terraform.workspace]}:role/terraform"
    session_name = var.session_name
  }
}
```

```hcl
# locals.tf
locals {
  account_ids = {
    "dev"   = "<dev-account-id>"
    "stage" = "<stage-account-id>"
    "prod"  = "<prod-account-id>"
  }
}
```

### 4.5 Workspace Usage

```bash
# Select workspace
terraform workspace select dev

# Plan with workspace-matched tfvars
terraform plan -var-file=dev/dev.tfvars

# Apply with workspace-matched tfvars
terraform apply -var-file=dev/dev.tfvars
```

---

## 5. Naming Conventions

| ID          | Requirement                                 | Level | Rationale     |
| ----------- | ------------------------------------------- | ----- | ------------- |
| TF-NAME-001 | WHEN naming Terraform resources THE SYSTEM SHALL use snake_case | MUST  | Consistency   |
| TF-NAME-002 | WHEN naming Terraform resources THE SYSTEM SHALL use descriptive names | MUST  | Readability   |
| TF-NAME-003 | WHEN tagging AWS resources THE SYSTEM SHALL follow tagging standards | MUST  | Cost tracking |
| TF-NAME-004 | WHEN a Terraform root publishes outputs consumed by CI for container image references THE SYSTEM SHALL name the output to match the service identity it represents | MUST  | Unambiguous CI wiring |

### 5.1 Resource Naming

```hcl
# Good - descriptive names
resource "aws_security_group" "web_server" {
  name = "${terraform.workspace}-web-server-sg"
  # ...
}

resource "aws_ecs_service" "loyalty_api" {
  name = "${terraform.workspace}-loyalty-api"
  # ...
}

# Bad - generic names
resource "aws_security_group" "sg1" { }  # Don't do this
```

### 5.2 Required Tags

All AWS resources MUST include the following tags. The `Environment` tag MUST match `terraform.workspace`.

| Tag Key | Value Source | Required |
|---------|-------------|----------|
| `Environment` | `terraform.workspace` | MUST |
| `Project` | Repository path or project identifier | MUST |
| `Team` | Owning team name | MUST |
| `CreatedBy` | `"terraform"` for IaC-managed resources | MUST |
| `CostCenter` | Cost allocation identifier | MUST |

Additional tags (e.g., `Version`, `Name`) MAY be added via `merge()`.

```hcl
locals {
  common_tags = {
    Environment = terraform.workspace
    Project     = var.project_name
    Team        = var.team
    CreatedBy   = "terraform"
    CostCenter  = var.cost_center
  }
}

resource "aws_instance" "example" {
  # ...
  tags = merge(local.common_tags, {
    Name = "${terraform.workspace}-example-instance"
  })
}
```

### 5.3 ECR Output Naming

When a Terraform root publishes ECR image URIs as outputs, the output name MUST clearly identify the service. For single-service roots, use the service name directly:

```hcl
output "ecs_template_ecr_image" {
  value       = "${local.ecr_url}/${local.service_name}"
  description = "ECR image URI for ecs-template (without tag)"
}
```

For multi-service roots, prefix or suffix with the service identity to avoid ambiguity:

```hcl
output "http_api_ecr_image" { ... }
output "events_ecr_image" { ... }
```

Generic names like `ecr_image` or `ecr_url` SHOULD be avoided when the output represents a specific service image.

---

## 6. Security Requirements

| ID         | Requirement                                                              | Level | Rationale         |
| ---------- | ------------------------------------------------------------------------ | ----- | ----------------- |
| TF-SEC-001 | WHEN provisioning S3 buckets THE SYSTEM SHALL block public access | MUST  | Data protection   |
| TF-SEC-002 | WHEN provisioning RDS instances THE SYSTEM SHALL ensure they are not publicly accessible | MUST  | Data protection   |
| TF-SEC-003 | WHEN provisioning ALBs THE SYSTEM SHALL keep them internal and SHALL NOT expose them publicly | MUST  | Least privilege   |
| TF-SEC-004 | WHEN storing data at rest THE SYSTEM SHALL encrypt it | MUST  | Compliance        |
| TF-SEC-005 | WHEN defining IAM policies THE SYSTEM SHALL follow least privilege | MUST  | Security          |
| TF-SEC-006 | WHEN managing secrets THE SYSTEM SHALL use AWS Secrets Manager or SSM Parameter Store | MUST  | Secret management |
| TF-SEC-007 | WHEN an NLB serves as a public entry point THE SYSTEM MAY permit `0.0.0.0/0` ingress | MAY   | Network design    |
| TF-SEC-008 | WHEN creating AWS Secrets Manager secrets THE SYSTEM SHALL follow the hierarchical naming convention `/<environment>/<layer>/<domain>/<secret-name>` | MUST  | Discoverability and access policy scoping |

> **Load balancer policy:** ALBs are always internal and routable only within the VPC or from an NLB. When public internet ingress is required, an NLB serves as the public entry point and forwards traffic to internal ALBs or backend services.

### 6.1 S3 Security

```hcl
resource "aws_s3_bucket" "data" {
  bucket = "${terraform.workspace}-data-bucket"
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket = aws_s3_bucket.data.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.data.arn
    }
  }
}
```

### 6.2 RDS Security

```hcl
resource "aws_db_instance" "main" {
  # ...
  publicly_accessible    = false
  storage_encrypted      = true
  kms_key_id            = aws_kms_key.rds.arn
  deletion_protection   = terraform.workspace == "prod" ? true : false

  vpc_security_group_ids = [aws_security_group.rds.id]
  db_subnet_group_name   = aws_db_subnet_group.main.name
}
```

### 6.3 Secret Naming Convention

Secrets Manager secret names MUST follow this hierarchical pattern:

```
/<environment>/<layer>/<domain>/<secret-name>
```

| Segment | Description | Examples |
|---------|-------------|----------|
| `<environment>` | Deployment environment, matching `terraform.workspace` | `dev`, `stage`, `prod` |
| `<layer>` | Organizational layer or product area | `experience`, `platform`, `loyalty` |
| `<domain>` | Service, integration, or functional domain | `observability`, `external-services`, `ecs-template` |
| `<secret-name>` | The specific secret identifier | `datadog-api-key`, `paytronix`, `db-credentials` |

Examples from shared infrastructure:

```hcl
# Shared observability secret
name = "/${local.environment}/experience/observability/datadog-api-key"

# External service credentials
name = "/${local.environment}/experience/external-services/paytronix"

# Service-specific secret
name = "/${local.environment}/experience/ecs-template/example-secret"
```

This convention enables IAM policies scoped by path prefix (e.g., granting a service read access to `/<env>/<layer>/<service>/*`).

---

## 7. Variable Management

| ID         | Requirement                                  | Level  | Rationale     |
| ---------- | -------------------------------------------- | ------ | ------------- |
| TF-VAR-001 | WHEN declaring variables THE SYSTEM SHALL include descriptions | MUST   | Documentation |
| TF-VAR-002 | WHEN declaring sensitive variables THE SYSTEM SHALL mark them as sensitive | MUST   | Security      |
| TF-VAR-003 | WHEN declaring variables THE SYSTEM SHOULD include validation rules | SHOULD | Early failure |
| TF-VAR-004 | WHEN defining default values THE SYSTEM SHOULD make them production-safe | SHOULD | Safety        |
| TF-VAR-005 | WHEN a Terraform root configures runtime parameters for compute resources THE SYSTEM SHALL extract those parameters into named `locals` blocks that can be reviewed and modified without navigating resource internals | MUST | Developer ergonomics |

### 7.1 Variable Definitions

```hcl
variable "session_name" {
  description = "Session name for terraform role assumption. Defaults to readonly. Set to admin-<name> for full access."
  type        = string
  default     = "readonly-local"
}

variable "database_password" {
  description = "Password for the RDS instance"
  type        = string
  sensitive   = true
}

variable "instance_count" {
  description = "Number of ECS tasks to run"
  type        = number
  default     = 2

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "Instance count must be between 1 and 10."
  }
}

variable "tags" {
  description = "Standard tagging map applied to all resources"
  type        = map(string)
}
```

### 7.2 Runtime Configuration Surfaces

When Terraform manages compute resources (ECS tasks, Lambda functions, RDS instances, etc.), runtime configuration -- environment variables, secrets references, resource sizing, feature flags -- MUST be extracted into `locals` blocks that provide a single pane of glass for operators.

Use a layered merge pattern when a stack contains multiple services or functions that share common configuration:

```hcl
# locals.tf -- single pane of glass for all runtime knobs
locals {
  # Common to all services in this stack
  common_env = {
    ENVIRONMENT = local.environment
    LOG_LEVEL   = "INFO"
  }

  # Service-specific overrides
  api_env = merge(local.common_env, {
    SERVICE_NAME = "experience-http-api"
    TIMEOUT_MS   = "5000"
  })

  events_env = merge(local.common_env, {
    SERVICE_NAME = "experience-events"
    BATCH_SIZE   = "10"
  })
}
```

For single-service stacks, a flat locals block is sufficient:

```hcl
locals {
  service_env = {
    ENVIRONMENT      = local.environment
    SERVICE_NAME     = local.service_name
    LOG_LEVEL        = "INFO"
    APP_VERSION      = local.git_current_tag
    OTEL_SERVICE_NAME = local.service_name
  }
}
```

Resource definitions then reference these locals instead of embedding inline maps:

```hcl
container_definitions = jsonencode([{
  environment = [for k, v in local.service_env : { name = k, value = v }]
  # ...
}])
```

---

## 8. Module Design

| ID         | Requirement                                                                                    | Level  | Rationale       |
| ---------- | ---------------------------------------------------------------------------------------------- | ------ | --------------- |
| TF-MOD-001 | WHEN authoring modules THE SYSTEM SHALL keep them self-contained | MUST   | Reusability     |
| TF-MOD-002 | WHEN authoring modules THE SYSTEM SHALL provide README documentation | MUST   | Usability       |
| TF-MOD-003 | WHEN authoring modules THE SYSTEM SHOULD expose useful outputs | SHOULD | Composability   |
| TF-MOD-004 | WHEN authoring modules THE SYSTEM SHOULD include examples | SHOULD | Onboarding      |
| TF-MOD-005 | WHEN creating in-house modules THE SYSTEM SHALL centralize them in the `terraform-modules` repository | MUST   | Standardization |
| TF-MOD-006 | WHEN selecting modules THE SYSTEM SHOULD prefer AWS-provided modules, then well-maintained community modules, then in-house modules | SHOULD | Maintainability |
| TF-MOD-007 | WHEN configuring Terraform module inputs THE SYSTEM SHALL derive input mappings from the authoritative module documentation for the exact pinned module version or git ref in use | MUST   | Correctness     |

### 8.1 Module Sourcing Priority

When selecting modules, follow this priority order:

1. **AWS-provided modules** (e.g., official AWS Terraform modules)
2. **Well-maintained community modules** (e.g., `terraform-aws-modules/*`, modules with active maintenance and wide adoption)
3. **In-house modules** from the centralized `terraform-modules` repository — build in-house only as a last resort

> **Do NOT** place modules alongside implementation code in project repositories. All in-house modules are developed and versioned in the centralized `terraform-modules` repository.

### 8.2 Module Usage

For module usage, the authoritative input contract is the documentation for the exact module source and pinned version or git ref being used. The pinned module source is a supporting reference for implementation details and behaviors not fully specified by the documentation. Module input mappings MUST align to that contract. The examples below illustrate patterns only and MUST NOT be copied without validating module inputs, outputs, and behavioral constraints against that contract.

**Community module** — sourced from the Terraform Registry with a pinned version:

```hcl
module "s3_bucket_sftp_backend" {
  source  = "terraform-aws-modules/s3-bucket/aws"
  version = "4.6.0"

  bucket = "${terraform.workspace}-db-sftp"

  object_ownership = "BucketOwnerEnforced"

  versioning = {
    enabled = false
  }

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true

  tags = local.merged_tags
}
```

**In-house module** — sourced from the centralized `terraform-modules` GitLab repository with a pinned git ref:

```hcl
module "sftp" {
  source = "git@gitlab.com:dutchbros/platform-development/devops/terraform-modules.git//transfer-family/transfer-server?ref=1.1.18"

  transfer_name = "${terraform.workspace}-sftp"
  sftp_users    = local.sftp_users
  bucket_arn    = module.s3_bucket_sftp_backend.s3_bucket_arn

  tags = local.merged_tags
}

module "sftp_cloudflare_record" {
  source = "git@gitlab.com:dutchbros/platform-development/devops/terraform-modules.git//cloudflare/cloudflare-record?ref=1.1.18"

  record_hostname = "${terraform.workspace}-db-sftp"
  record_value    = module.sftp.transfer_server_endpoint
  record_type     = "CNAME"
  root_domain     = "dutchbros.io"
  proxied         = false
}
```

### 8.3 Module Structure (for terraform-modules repo)

```
terraform-modules/
├── s3/
│   └── s3-bucket/
│       ├── main.tf
│       ├── variables.tf
│       ├── outputs.tf
│       ├── versions.tf
│       └── README.md
├── transfer-family/
│   └── transfer-server/
│       └── ...
├── cloudflare/
│   └── cloudflare-record/
│       └── ...
├── IAM/
│   ├── iam-role/
│   │   └── ...
│   └── iam-policy/
│       └── ...
└── README.md
```

---

## 9. Testing Requirements

| ID          | Requirement                         | Level  | Rationale      |
| ----------- | ----------------------------------- | ------ | -------------- |
| TF-TEST-001 | WHEN validating Terraform configuration THE SYSTEM SHALL ensure `terraform validate` passes | MUST   | Syntax         |
| TF-TEST-002 | WHEN validating Terraform in CI THE SYSTEM SHALL ensure `terraform plan` succeeds | MUST   | Validation     |
| TF-TEST-003 | WHEN running Terraform lint validation THE SYSTEM SHALL ensure tflint passes with zero errors | MUST   | Best practices |
| TF-TEST-004 | WHEN running Terraform security validation THE SYSTEM SHALL ensure checkov passes security checks | MUST   | Security       |
| TF-TEST-005 | WHEN authoring modules THE SYSTEM SHOULD provide Terratest coverage | SHOULD | Confidence     |

### 9.1 tflint Configuration

```hcl
# .tflint.hcl
plugin "aws" {
  enabled = true
  version = "0.30.0"
  source  = "github.com/terraform-linters/tflint-ruleset-aws"
}

rule "terraform_naming_convention" {
  enabled = true
}

rule "terraform_documented_variables" {
  enabled = true
}

rule "terraform_documented_outputs" {
  enabled = true
}
```

### 9.2 Pre-commit Configuration

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/antonbabenko/pre-commit-terraform
    rev: v1.88.0
    hooks:
      - id: terraform_fmt
      - id: terraform_validate
      - id: terraform_tflint
      - id: terraform_docs
        args:
          - --hook-config=--path-to-file=README.md
          - --hook-config=--add-to-existing-file=true
          - --hook-config=--create-file-if-not-exist=true
      - id: terraform_checkov
        args:
          - --args=--quiet
          - --args=--skip-check CKV_AWS_18,CKV_AWS_21
```

### 9.3 CI Enforcement Paths

The `TF-TOOL-*` and `TF-TEST-*` requirements in this specification remain mandatory even when centralized CI Catalog enforcement is still evolving.

Projects MUST satisfy these controls through one or more of the following:

- repo-local CI jobs
- pre-commit hooks executed in CI
- CI Catalog components when platform support is available

Until centralized enforcement exists for every Terraform control, projects MUST provide equivalent CI evidence that `tflint`, `checkov`, and `terraform-docs` requirements are being enforced.

---

## 10. CI/CD Pipeline

| ID         | Requirement                                                                                                                                                | Level | Rationale     |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- | ------------- |
| TF-CI-001  | WHEN defining Terraform delivery pipelines THE SYSTEM SHALL use **CI Components** from the [`ci-catalog`](https://gitlab.com/dutchbros/dutch-tooling/ci-catalog) repository | MUST  | Standardization |
| TF-CI-002  | WHEN documenting Terraform apply behavior THE SYSTEM SHALL describe the current `terraform/apply` component as a fresh apply against the target workspace and tfvars, not as applying a saved plan artifact | MUST  | Correctness   |
| TF-CI-003  | WHEN CI manages runtime artifact rollout while Terraform manages infrastructure shape THE SYSTEM SHALL avoid conflicting with CI-managed artifact fields in Terraform configuration | MUST  | Drift prevention |
| TF-CI-004  | WHEN Terraform changes are promoted as part of feature work governed by full DutchSpec THE SYSTEM SHALL require signed QA validation and Product acceptance before production apply | MUST  | Gate 5 alignment |
| TF-CI-005  | WHEN promoting Terraform-managed changes beyond planning THE SYSTEM SHALL require a documented recovery procedure aligned to DutchSpec release governance before apply | MUST  | Release readiness |
| TF-CI-006  | WHEN a Terraform change is not safely reversible THE SYSTEM SHALL use a documented fix-forward recovery strategy over destructive rollback | MUST  | Infrastructure safety |
| TF-CI-007  | WHEN executing Terraform changes in stage or production THE SYSTEM SHALL verify post-apply health, monitoring, and the selected recovery path before continuing promotion or declaring release readiness | MUST  | Gate 6 alignment |
| TF-CI-008  | WHEN an ECS service uses a CodeDeploy deployment controller THE SYSTEM SHALL apply `lifecycle { ignore_changes = [task_definition, load_balancer] }` to the `aws_ecs_service` resource and SHALL NOT apply `ignore_changes` to `container_definitions` on the `aws_ecs_task_definition` resource | MUST  | Allows Terraform to update env vars/secrets in task definitions while preventing conflicts with CodeDeploy-managed service state |
| TF-CI-009  | WHEN defining an ECS task definition THE SYSTEM SHALL include a FireLens log router sidecar using the `dutch-fluentbit` image and SHALL configure the application container's `logConfiguration` to use the `awsfirelens` log driver | MUST  | Centralized log pipeline to Datadog and CloudWatch |
| TF-CI-010  | WHEN an ECS service requires Datadog APM or tracing THE SYSTEM SHALL include a Datadog Agent sidecar container in the task definition | MUST  | Trace collection from application containers |
| TF-CI-011  | WHEN defining deployable AWS Lambda application services THE SYSTEM SHALL use AWS Lambda container-image packaging (`package_type = "Image"`) unless a feature `design.md` exception documents why a simpler or constrained Lambda pattern is required | MUST  | Standardized artifact model |
| TF-CI-012  | WHEN defining a promoted AWS Lambda service THE SYSTEM SHALL provision a stable deployment alias for each promoted environment | MUST  | Consistent promotion target |
| TF-CI-013  | WHEN alias-based traffic shifting is available and operationally appropriate THE SYSTEM SHOULD provision CodeDeploy application and deployment-group resources to manage rollout; any simpler deployment path MUST be documented in feature `design.md` | SHOULD  | Safer traffic shifting |
| TF-CI-014  | WHEN packaging Lambda services as container images and using Datadog as the observability backend THE SYSTEM SHALL include the Datadog Lambda Extension in the container image and SHALL configure the required `DD_*` environment variables on the `aws_lambda_function` resource unless a feature `design.md` exception documents why a simpler observability path is more appropriate | MUST  | Consistent Lambda observability |
| TF-CI-015  | WHEN a Lambda function uses the Datadog Lambda Extension THE SYSTEM SHALL grant the Lambda execution role `secretsmanager:GetSecretValue` on the Datadog API key secret | MUST  | Extension reads the API key at cold start |

All CI component inputs in this section MUST be validated against the authoritative component contract defined in [CICD-SPEC.md](./CICD-SPEC.md) and the selected component's `template.yml` `spec.inputs` and generated README. The examples below are illustrative only.

### 10.1 Execution Model

The current CI Catalog Terraform flow is:

1. `terraform/validate` initializes the backend and validates the target workspace.
2. `terraform/plan` generates review evidence for the target workspace.
3. `terraform/apply` re-initializes the backend, selects the target workspace, and runs `terraform apply -var-file=<workspace>/<workspace>.tfvars`.

The reviewed plan output remains valuable approval evidence, but it is not a binding apply artifact unless the CI Catalog introduces a true saved-plan apply contract in the future.

### 10.2 Release Governance and Recovery Model

Terraform delivery pipelines inherit their governance obligations from [DUTCHSPEC.md](./DUTCHSPEC.md), [CICD-SPEC.md](./CICD-SPEC.md), and [Release Governance](../docs/06-release-governance.md). Pipeline success and reviewed plan output are necessary evidence, but they do not by themselves satisfy Gate 5 or Gate 6.

- **Feature work using Terraform:** Gate 5 evidence comes from signed [QA Validation](../templates/qa-validation.template.md) and Product acceptance of the parent feature before production apply.
- **Standalone operational Terraform work:** The required approval evidence comes from the approved operational task or change record plus the applicable release checks.
- **Gate 6 release readiness:** Before declaring release readiness, confirm monitoring is active, post-apply verification is complete, and the documented recovery path is ready to execute.

For Terraform-managed infrastructure, recovery is often a controlled fix-forward rather than destructive rollback. Use rollback only when the change is safely reversible. When reversal could delete resources in active use, trigger provider recovery windows, orphan dependencies, or create name collisions on reapply, document the corrective fix-forward path instead.

### 10.3 GitLab CI Example

```yaml
# .gitlab-ci.yml
stages:
  - test
  - DutchLine

# Common input patterns
.base: &base
  runner-tags: [aws-build]
  project: "<project-name>"

.terraform-base-inputs: &terraform-base-inputs
  <<: *base
  tf-root: "./infra"

include:
  # Security scanning
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/scanners@2.0.0

  # Terraform validation (runs against dev workspace)
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/validate@2.0.3
    inputs:
      <<: *terraform-base-inputs
      environment: dev

  # Terraform plan per environment
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.3
    inputs:
      <<: *terraform-base-inputs
      environment: dev
      terraform-plan-dependencies: [terraform-validate-dev]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.3
    inputs:
      <<: *terraform-base-inputs
      environment: stage
      terraform-plan-dependencies: [terraform-validate-dev]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.3
    inputs:
      <<: *terraform-base-inputs
      environment: prod
      terraform-plan-dependencies: [terraform-validate-dev]
      pipeline-trigger-rules:
        - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        - if: "$CI_COMMIT_TAG"

  # Dev deployment (auto-deploys from main)
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.3
    inputs:
      <<: *terraform-base-inputs
      environment: dev
      deploy-terraform-dependencies: [terraform-plan-dev]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  # Stage approval gate & deployment
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.0
    inputs:
      gate-name: stage-deployment-approval
      environment: stage-approval
      approval-gate-dependencies: [terraform-deploy-dev, terraform-plan-stage]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"
          when: manual

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.3
    inputs:
      <<: *terraform-base-inputs
      environment: stage
      deploy-terraform-dependencies: [terraform-plan-stage, stage-approval-gate]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  # Prod approval gate & deployment
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.0
    inputs:
      gate-name: prod-deployment-approval
      environment: prod-approval
      approval-gate-dependencies: [terraform-plan-prod]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.3
    inputs:
      <<: *terraform-base-inputs
      environment: prod
      deploy-terraform-dependencies: [terraform-plan-prod, prod-approval-gate]

# Make terraform-validate-dev optional for parallel plan jobs
terraform-plan-dev:
  needs:
    - job: terraform-validate-dev
      optional: true

terraform-plan-stage:
  needs:
    - job: terraform-validate-dev
      optional: true

terraform-plan-prod:
  needs:
    - job: terraform-validate-dev
      optional: true
```

> **Pipeline flow:** Validate → Plan (all envs in parallel) → Dev auto-deploy from main → Manual approval gate for stage → Stage deploy → Manual approval gate for prod → Prod deploy.
>
> **Apply behavior:** The `terraform/apply` component currently performs a fresh apply for the selected workspace and tfvars file. It does not consume a saved `plan.cache` artifact.

### 10.4 CI-Managed Runtime Rollout

Some stacks intentionally split responsibility between Terraform and CI:

- Terraform owns the infrastructure shape, IAM, networking, target groups, base task definitions, Lambda functions, and environment configuration.
- CI owns runtime artifact rollout, such as ECS task definition image updates, CodeDeploy traffic shifts, or Lambda image promotion.

When using that pattern, Terraform configuration MUST avoid fighting CI-managed artifact fields. Common examples include `ignore_changes` on ECS task definitions or listener actions that are intentionally updated by deployment automation.

#### 10.4.1 ECS + CodeDeploy Lifecycle Pattern

When ECS services use a CodeDeploy deployment controller, the ownership split is:

- **Terraform owns:** task definition contents (environment variables, secrets, CPU/memory, log configuration, IAM roles), target groups, CodeDeploy application/deployment group, and all other infrastructure shape.
- **CI owns:** registering a new task definition revision with an updated image tag and creating the CodeDeploy deployment.

The deployment cycle works as follows:
1. Terraform apply creates or updates the task definition (new revision) with the latest environment variables, secrets, and configuration.
2. The CI `deploy/ecs-codedeploy` component reads the latest task definition revision, updates the container image, registers a new revision, and triggers a CodeDeploy deployment.
3. CodeDeploy shifts traffic to the new task set.

To support this model:

- The **`aws_ecs_service`** resource MUST ignore `task_definition` and `load_balancer` so Terraform does not revert CodeDeploy-managed state.
- The **`aws_ecs_task_definition`** resource MUST NOT ignore `container_definitions`, because doing so prevents Terraform from updating environment variables, secrets, and log configuration.

```hcl
resource "aws_ecs_task_definition" "this" {
  # ... container_definitions with env vars, secrets, log config ...
  # NO lifecycle ignore_changes on container_definitions
}

resource "aws_ecs_service" "this" {
  deployment_controller { type = "CODE_DEPLOY" }
  lifecycle { ignore_changes = [task_definition, load_balancer] }
}
```

#### 10.4.2 ECS Observability Sidecars

ECS task definitions MUST include observability sidecar containers managed by Terraform:

**1. FireLens log router (required for all ECS tasks):**
The task definition MUST include a `log_router` container using the `dutch-fluentbit` image from the build account ECR (`dutch_fluentbit_ecr_url` output). The container MUST use `firelensConfiguration` with type `fluentbit`. The application container's `logConfiguration` MUST use the `awsfirelens` log driver to route logs to Datadog Logs intake instead of `awslogs`.

The application container emits structured JSON logs to stdout (per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) OBS-001); the FireLens sidecar parses and routes them to Datadog.

```hcl
# Log router sidecar -- required in every ECS task definition
{
  name      = "log_router"
  image     = "${data.terraform_remote_state.build.outputs.dutch_fluentbit_ecr_url}:latest"
  essential = true
  firelensConfiguration = {
    type = "fluentbit"
    options = {
      enable-ecs-log-metadata = "true"
      config-file-type        = "file"
      config-file-value       = "/fluent-bit/configs/extra.conf"
    }
  }
  healthCheck = {
    command     = ["CMD-SHELL", "pgrep fluent-bit || exit 1"]
    interval    = 30
    timeout     = 5
    retries     = 3
    startPeriod = 30
  }
  logConfiguration = {
    logDriver = "awslogs"
    options = {
      awslogs-group         = "<cloudwatch-log-group>"
      awslogs-region        = "<region>"
      awslogs-stream-prefix = "firelens-<service-name>"
    }
  }
}

# Application container -- uses awsfirelens, NOT awslogs
{
  name = "<service-name>"
  environment = [
    # ... application env vars ...
    { name = "OTEL_SERVICE_NAME",           value = "<service-name>" },
    { name = "OTEL_RESOURCE_ATTRIBUTES",    value = "deployment.environment=${local.environment},service.version=${local.git_current_tag}" },
    { name = "OTEL_EXPORTER_OTLP_ENDPOINT", value = "http://localhost:4318" },
    { name = "OTEL_TRACES_EXPORTER",        value = "otlp" },
    { name = "OTEL_METRICS_EXPORTER",       value = "otlp" },
  ]
  logConfiguration = {
    logDriver = "awsfirelens"
    options = {
      Name       = "datadog"
      Host       = "http-intake.logs.datadoghq.com"
      TLS        = "on"
      dd_service = "<service-name>"
      dd_source  = "<language>"
      dd_tags    = "env:${local.environment},project:<project>,version:${local.git_current_tag}"
      provider   = "ecs"
      compress   = "gzip"
    }
    secretOptions = [{
      name      = "apikey"
      valueFrom = "<datadog-api-key-secret-arn>"
    }]
  }
  dependsOn = [{
    containerName = "log_router"
    condition     = "START"
  }]
}
```

The application container's `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` provide service identity and environment context to the OpenTelemetry SDK (per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) OBS-008). `OTEL_EXPORTER_OTLP_ENDPOINT` points the SDK at the Datadog Agent sidecar's OTLP receiver on `localhost:4318` (ECS Fargate containers share a network namespace). Log-trace correlation is handled by the OTel SDK's logging integration (language-specific — see language specs).

> **Existing services:** Services using `ddtrace` may retain `DD_SERVICE`, `DD_ENV`, `DD_VERSION`, and `DD_LOGS_INJECTION` per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) OBS-008 migration guidance. Do not set both `DD_*` and `OTEL_*` service tagging variables on the same container to avoid duplicate tags in Datadog.

**2. Datadog Agent sidecar (required when APM/tracing is enabled):**
When the service uses Datadog APM or distributed tracing (per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) OBS-006), the task definition MUST include a Datadog Agent sidecar container. The agent receives traces from the application container via localhost and forwards them to the Datadog intake.

```hcl
# Datadog Agent sidecar -- required when APM/tracing is enabled
{
  name      = "datadog-agent"
  image     = "public.ecr.aws/datadog/agent:<version>"
  essential = false

  portMappings = [
    { name = "datadog-apm",      containerPort = 8126, protocol = "tcp" },
    { name = "datadog-dogstatsd", containerPort = 8125, protocol = "udp" },
    { name = "datadog-otlp",     containerPort = 4318, protocol = "tcp" },
  ]

  environment = [
    { name = "DD_SITE",                        value = "datadoghq.com" },
    { name = "DD_APM_ENABLED",                 value = "true" },
    { name = "DD_LOGS_ENABLED",                value = "false" },
    { name = "DD_APM_NON_LOCAL_TRAFFIC",       value = "true" },
    { name = "DD_DOGSTATSD_NON_LOCAL_TRAFFIC", value = "true" },
    { name = "DD_ENV",                         value = local.environment },
    { name = "ECS_FARGATE",                    value = "true" },
    { name = "DD_CONTAINER_EXCLUDE",           value = "name:datadog-agent name:log_router" },
    { name = "DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT", value = "0.0.0.0:4318" },
  ]

  secrets = [{
    name      = "DD_API_KEY"
    valueFrom = "<datadog-api-key-secret-arn>"
  }]

  healthCheck = {
    command     = ["CMD-SHELL", "agent health"]
    interval    = 30
    timeout     = 10
    retries     = 3
    startPeriod = 60
  }

  logConfiguration = {
    logDriver = "awslogs"
    options = {
      awslogs-group         = "<cloudwatch-log-group>"
      awslogs-region        = "<region>"
      awslogs-stream-prefix = "<service-name>-datadog-agent"
    }
  }
}
```

Key configuration notes:

- `DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT = "0.0.0.0:4318"` — enables the agent's OTLP receiver (disabled by default). Use `0.0.0.0` (not `localhost`) so sibling containers can reach it. This is a bind address; no `http://` prefix.
- `DD_LOGS_ENABLED = "false"` — logs are routed via FireLens/dutch-fluentbit, not the Datadog Agent.
- `DD_APM_ENABLED = "true"` — keep enabled; the OTLP trace pipeline routes through the trace-agent component.
- `DD_APM_NON_LOCAL_TRAFFIC = "true"` — allows the agent to accept traces from sibling containers in the same task.
- `DD_DOGSTATSD_NON_LOCAL_TRAFFIC = "true"` — allows the agent to accept custom metrics from sibling containers.
- `DD_CONTAINER_EXCLUDE` — prevents the agent from monitoring itself and the log router.
- The agent image tag MUST be pinned to a specific version (per [CONTAINER-SPEC.md](./CONTAINER-SPEC.md) `CONT-002`), not `latest`.
- `essential = false` — the agent is non-critical; the application continues to serve traffic if the agent is unhealthy.

Both sidecar container definitions are part of the `container_definitions` block and are therefore managed by Terraform alongside the application container's environment variables, secrets, and configuration. The `ignore_changes` rules from 10.4.1 apply to the full set of containers.

Reference implementations: `feature-flags`, `portal`, `mafia-docs` in their respective `infra/` directories.

#### 10.4.3 Lambda Container Packaging Pattern

Promoted Lambda application services follow the same split-responsibility model as ECS services:

- **Terraform owns:** the Lambda function definition, package type, IAM role, environment configuration, stable deployment aliases, and supporting deployment resources.
- **CI owns:** building the container image, publishing immutable tags, and promoting the selected image into the target environment.

Container-image packaging is the default pattern for DutchSpec Lambda services. Narrow exceptions MAY be used for extremely simple or utility Lambdas when that choice is documented in the feature `design.md`.

Approved exception examples include:

- Cognito service Lambdas or similar trigger-style utility functions
- Lambda@Edge services or other platform-constrained Lambda patterns

```hcl
resource "aws_lambda_function" "this" {
  package_type = "Image"
  image_uri    = "${local.ecr_url}:${var.image_tag}"
}
```

#### 10.4.4 Lambda Alias And Traffic-Shifting Pattern

When a Lambda service participates in environment promotion, provision a stable alias for every promoted environment. The alias provides a consistent deployment target for CI and a stable traffic endpoint for downstream integrations.

When controlled traffic shifting is available and operationally appropriate, prefer a CodeDeploy-managed rollout. Simpler direct-deploy paths MAY still be used for approved exceptions, but that decision MUST be documented in the feature `design.md`.

The rollout ownership split is:

- **Terraform owns:** the Lambda function shape, alias resources, CodeDeploy application, and CodeDeploy deployment group.
- **CI owns:** selecting the image tag to promote and creating the deployment through the appropriate CI Catalog component.

The preferred rollout cycle is:

1. Terraform apply creates or updates the function, alias, and rollout resources.
2. CI builds and publishes the immutable image artifact.
3. CI promotes the artifact via the stable alias, preferably through CodeDeploy-managed traffic shifting.

#### 10.4.5 Lambda Observability Runtime Pattern

Lambda container images MUST include the Datadog Lambda Extension binary (per [CONTAINER-SPEC.md](./CONTAINER-SPEC.md) `CONT-008`). The Extension acts as an OTLP collector — it receives traces from the OpenTelemetry SDK running in application code and forwards them to Datadog. The Terraform-managed function definition MUST configure both `DD_*` variables (for the Extension) and `OTEL_*` variables (for the OTel SDK). The Lambda MUST also emit structured JSON logs to stdout per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) `OBS-001`. Capture the Lambda runtime observability pattern explicitly in the feature `design.md`.

**1. Required environment variables:**

Extract the Extension and OTel SDK configuration into `locals` blocks following the layered-merge pattern from Section 7.2:

```hcl
# locals.tf -- Datadog Extension + OpenTelemetry SDK environment variables
locals {
  # Datadog Extension configuration (collector)
  dd_env = {
    DD_SITE                                         = "datadoghq.com"
    DD_API_KEY_SECRET_ARN                           = data.aws_secretsmanager_secret.datadog_api_key.arn
    DD_SERVICE                                      = local.service_name
    DD_ENV                                          = local.environment
    DD_VERSION                                      = local.git_current_tag
    DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT = "localhost:4318"
  }

  # OpenTelemetry SDK configuration (instrumentation)
  otel_env = {
    OTEL_SERVICE_NAME           = local.service_name
    OTEL_RESOURCE_ATTRIBUTES    = "deployment.environment=${local.environment},service.version=${local.git_current_tag}"
    OTEL_EXPORTER_OTLP_ENDPOINT = "http://localhost:4318"
    OTEL_TRACES_EXPORTER        = "otlp"
    OTEL_METRICS_EXPORTER       = "none"
    OTEL_LOGS_EXPORTER          = "none"
  }

  # Merge into the function environment
  function_env = merge(local.common_env, local.dd_env, local.otel_env)
}
```

Key configuration notes:

- `DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT` — enables the Extension's OTLP receiver on port 4318 (disabled by default). This is a bind address; no `http://` prefix.
- `DD_API_KEY_SECRET_ARN` — the Extension reads the API key directly from Secrets Manager at cold start; the plaintext key never appears in environment variables.
- `DD_SERVICE`, `DD_ENV`, `DD_VERSION` — remain for the Extension's own tagging of logs, cold start metrics, and infrastructure data.
- `OTEL_EXPORTER_OTLP_ENDPOINT` — the OTel SDK exports to the Extension's OTLP receiver. This is a URL; include the `http://` prefix. The SDK auto-appends `/v1/traces`.
- `OTEL_METRICS_EXPORTER = "none"` — OTLP metrics are not supported via the Lambda Extension.
- `OTEL_LOGS_EXPORTER = "none"` — Lambda logs go to stdout; the Extension forwards them to Datadog.

Language-specific OTel SDK instrumentation patterns are in the corresponding language spec (e.g., [PYTHON-SPEC.md](./PYTHON-SPEC.md) Section 5.4).

> **Existing services:** Services using Datadog `ddtrace` with the `datadog_lambda.handler.handler` wrapper pattern remain compliant per [OBSERVABILITY-SPEC.md](./OBSERVABILITY-SPEC.md) OBS-008 migration guidance, but SHOULD plan migration to OpenTelemetry SDK.

**2. Secrets Manager and IAM:**

The Lambda execution role MUST have `secretsmanager:GetSecretValue` on the Datadog API key secret (TF-CI-015):

```hcl
data "aws_secretsmanager_secret" "datadog_api_key" {
  name = "<datadog-api-key-secret-name>"
}

resource "aws_iam_role_policy" "lambda_datadog_secret" {
  name   = "${local.service_name}-datadog-secret"
  role   = aws_iam_role.lambda_exec.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "secretsmanager:GetSecretValue"
      Resource = data.aws_secretsmanager_secret.datadog_api_key.arn
    }]
  })
}
```

**3. Lambda function resource:**

```hcl
resource "aws_lambda_function" "this" {
  function_name = "${local.service_name}-${local.environment}"
  package_type  = "Image"
  image_uri     = "${local.ecr_url}:${var.image_tag}"
  role          = aws_iam_role.lambda_exec.arn

  environment {
    variables = local.function_env
  }
}
```

If a Lambda service intentionally uses a simpler observability path, document the reason in the feature `design.md`.

### 10.5 Multi-Root Terraform Delivery

Terraform mono-repos MAY fan out validate/plan/apply jobs across many roots in the same pipeline. When multiple roots reuse workspace names like `dev`, `stage`, and `prod`, use component `job-name-prefix` inputs and stack-specific state prefixes to avoid collisions.

---

## 11. Drift Detection

| ID           | Requirement                         | Level  | Rationale  |
| ------------ | ----------------------------------- | ------ | ---------- |
| TF-DRIFT-001 | WHEN managing deployed Terraform infrastructure THE SYSTEM SHOULD run drift detection weekly | SHOULD | Compliance |
| TF-DRIFT-002 | WHEN drift is detected THE SYSTEM SHOULD notify the owning team | SHOULD | Awareness  |

---

## Appendix A: Checkov Skip Justifications

When skipping checkov rules, document the justification:

```hcl
# checkov:skip=CKV_AWS_18: Access logging handled by centralized logging
resource "aws_s3_bucket" "example" {
  # ...
}
```

---

## Appendix B: Changelog

| Version | Date       | Changes                                                                                                                                                                                                                                                                                |
| ------- | ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.6.0   | 2026-04-01 | Fixed dutch-fluentbit config path in Section 10.4.2 (`parse-json.conf` → `extra.conf`). Added full Datadog Agent sidecar HCL with OTLP receiver (`DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT`), health checks, `dependsOn`, and `compress` to ECS observability guidance. Updated ECS app container env vars from `DD_*` to `OTEL_*` per OBS-008 (OpenTelemetry SDK for new services). Upgraded TF-CI-014 to MUST. Added TF-CI-015 (Lambda Datadog secret IAM). Expanded Section 10.4.5 with prescriptive HCL for Lambda Extension OTLP configuration (`DD_*` + `OTEL_*` env vars), Secrets Manager integration, and IAM policy. |
| 1.5.1   | 2026-03-25 | Updated observability cross-references from DUTCHSPEC OBS-001/003 to OBSERVABILITY-SPEC OBS-001/006 following DUTCHSPEC v1.3.0 refactoring. |
| 1.5.0   | 2026-03-17 | Added Lambda container packaging, stable alias, CodeDeploy rollout, and runtime-agnostic Datadog observability guidance (TF-CI-011/012/013/014), including new Lambda rollout subsections under CI-managed runtime delivery. |
| 1.4.0   | 2026-03-16 | Added ECS + CodeDeploy lifecycle pattern (TF-CI-008), ECS observability sidecars with FireLens and Datadog Agent (TF-CI-009/010), runtime configuration surfaces (TF-VAR-005), ECR output naming convention (TF-NAME-004), secret naming convention (TF-SEC-008), and normative tagging baseline with CreatedBy replacing ManagedBy. |
| 1.3.3   | 2026-03-13 | Added explicit Gate 5 / Gate 6 governance linkage for Terraform delivery and documented fix-forward recovery as the default response when destructive rollback is unsafe for Terraform-managed infrastructure. |
| 1.3.2   | 2026-03-13 | Aligned conditional requirement statements with RFC 2119 levels so `SHOULD` and `MAY` rows now use matching modal verbs while preserving the DutchSpec conditional requirement format. |
| 1.3.1   | 2026-03-13 | Rewrote Terraform requirement table statements to follow DutchSpec's conditional requirement format and removed RFC 2119 priority terms from requirement text. |
| 1.3.0   | 2026-03-13 | Added first-class mono-repo and multi-stack Terraform guidance, clarified backend prefix strategy and developer-vs-CI backend behavior, documented remote-state and CI-managed rollout patterns, and corrected Terraform apply semantics to match the current CI Catalog contract. |
| 1.2.0   | 2026-03-12 | Added authoritative documentation requirements for provider resources, data sources, modules, and embedded CI component examples. Made S3 backend `assume_role` requirements explicit for the build-account `state-bucket-role` and `readonly-state` session name. |
| 1.1.0   | 2026-03-08 | Terraform >= 1.14.0, AWS provider ~> 6.0. S3 file locking replaces DynamoDB. Centralized state bucket (`dutchbros-org-tfstate`). Workspaces over directories. Module sourcing priority (AWS > community > in-house). Centralized terraform-modules repo. ALB/NLB security policy. CI Components pipeline pattern. |
| 1.0.0   | 2026-01-21 | Initial release                                                                                                                                                                                                                                                                        |
