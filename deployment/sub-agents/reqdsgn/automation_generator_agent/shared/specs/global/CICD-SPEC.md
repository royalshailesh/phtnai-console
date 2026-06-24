# CI/CD Engineering Specification

**Version:** 1.5.0
**Status:** Active
**Parent Spec:** [DUTCHSPEC.md](./DUTCHSPEC.md)
**Owner:** DevOps / Platform Engineering
**Last Updated:** 2026-03-25

---

## 1. Purpose

This specification defines CI/CD standards for Dutch Bros projects. It supplements the core [Dutch Engineering Spec](./DUTCHSPEC.md) Section 9 with pipeline architecture, CI Catalog component usage, and component development conventions.

**Applies to:** All GitLab CI/CD pipelines and CI Catalog components.

**Audiences:**
- **Component consumers** (all engineering teams) — Sections 3, 4, 8, 9
- **Component authors** (DevOps / Platform Engineering) — Sections 5, 6, 7

---

## 2. Requirement Levels

Requirements use RFC 2119 terminology:

| Level | Meaning |
|-------|---------|
| **MUST** | Mandatory requirement. Cannot ship without compliance. |
| **SHOULD** | Important requirement. Can be deferred with documented justification. |
| **MAY** | Optional enhancement. Implement if beneficial. |

---

## 3. Pipeline Architecture

| ID            | Requirement                                                                  | Level  | Rationale         |
| ------------- | ---------------------------------------------------------------------------- | ------ | ----------------- |
| CICD-PIPE-001 | WHEN defining pipeline job ordering THE SYSTEM SHALL use DAG-based execution via `needs` over sequential stages | MUST   | Parallelism       |
| CICD-PIPE-002 | WHEN a project delivery pipeline consumes CI Catalog components THE SYSTEM SHALL declare exactly two stages: `test` and `DutchLine` | MUST   | Consistency       |
| CICD-PIPE-003 | WHEN a delivery pipeline is defined THE SYSTEM SHALL include the `security/scanners` component | MUST   | Supply chain      |
| CICD-PIPE-004 | WHEN reusable component inputs are defined THE SYSTEM SHALL extract common inputs into YAML anchors | MUST   | DRY               |
| CICD-PIPE-005 | WHEN referencing CI Catalog components THE SYSTEM SHOULD use `$CI_SERVER_FQDN` over hard-coded domains | SHOULD | Portability       |
| CICD-PIPE-006 | WHEN running merge request feedback jobs THE SYSTEM SHOULD complete them within 10 minutes | SHOULD | Developer velocity |
| CICD-PIPE-007 | WHEN a shared-repository pipeline contains both shared infrastructure and service stacks THE SYSTEM SHALL declare the shared infrastructure apply job as an optional dependency of each service stack's apply job for the same environment | MUST | Ensures shared infrastructure deploys first when both change in the same pipeline, while allowing independent service deploys when shared infrastructure is unchanged |

### 3.1 Stage Definitions

Project delivery pipelines declare two stages. Security scanning and linting run in `test`. Build, deploy, and approval-gate jobs run in `DutchLine` and use `needs` to form a directed acyclic graph.

```yaml
stages:
  - test
  - DutchLine
```

> **Why two stages?** DAG execution via `needs` controls job ordering. Stages exist only to separate pre-merge feedback (`test`) from post-merge delivery (`DutchLine`). Adding stages beyond these two is unnecessary and breaks catalog component defaults for consumer pipelines.
>
> **Scope note:** CI Catalog component author repos and supporting image repos MAY use different internal stages such as `validate`, `release`, or `build`. `CICD-PIPE-002` applies to delivery pipelines that consume the catalog, not to the catalog repos themselves.

### 3.2 YAML Anchor Patterns

Extract shared inputs into anchors at the top of `.gitlab-ci.yml`. Merge anchors into component `inputs` blocks with `<<: *anchor`.

```yaml
.base: &base
  runner-tags: [aws-build]
  project: "loyalty-api"

.terraform-base-inputs: &terraform-base-inputs
  <<: *base
  tf-root: "./infra"

.build-container-inputs: &build-container-inputs
  <<: *base
  ecr-repo: "111111111111.dkr.ecr.us-west-2.amazonaws.com"
  commit-hash: $CI_COMMIT_SHORT_SHA
```

### 3.3 Trigger Rule Conventions

Standard trigger rules control when jobs execute. Components accept these via the `pipeline-trigger-rules` input.

| Context | Rule |
|---------|------|
| MR feedback (plan, lint, test) | `if: '$CI_PIPELINE_SOURCE == "merge_request_event"'` |
| Default-branch delivery (build, deploy dev, optional stage) | `if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"` |
| Tag delivery (prod or release-only environments) | `if: "$CI_COMMIT_TAG"` |
| Manual gate | `when: manual` added to the relevant rule |
| Skip on tags (security scanners) | `if: $CI_COMMIT_TAG` + `when: never` |

### 3.4 Parent/Child Semantics

[DUTCHSPEC.md](./DUTCHSPEC.md) defines the logical CI functions and release-governance outcomes that every project must satisfy. This specification defines how GitLab pipelines and CI Catalog components implement those controls in practice.

The two-stage consumer pipeline model in this specification is a GitLab layout convention, not a replacement for the parent spec's logical CI functions. Likewise, approval-gate jobs are implementation controls inside the pipeline. They enforce promotion flow, but they do not replace DutchSpec Gate 5 acceptance evidence or Gate 6 release approval.

### 3.5 Shared Infrastructure Ordering

In shared repositories where a `infrastructure/` (or equivalent shared) Terraform root coexists with per-service Terraform roots, the shared infrastructure establishes resources (VPC, clusters, shared secrets, ALBs) that service stacks consume via `terraform_remote_state`.

When both shared infrastructure and a service stack change in the same pipeline:
- Shared infrastructure MUST deploy before any service stack that depends on it.
- Service stacks MUST declare the shared infrastructure apply job as a DAG dependency.

When only a service stack changes:
- The shared infrastructure apply job will not exist in the pipeline.
- The dependency MUST be marked `optional: true` so the service stack can proceed independently.

```yaml
# Component invocation -- shared infra apply is a dependency
- component: .../terraform/apply@2.0.6
  inputs:
    <<: *service-tf
    environment: dev
    deploy-terraform-dependencies: [tf-service-plan-dev, tf-infra-deploy-dev, build-service-image]

# DAG override -- shared infra is optional when unchanged
tf-service-deploy-dev:
  needs:
    - job: tf-service-plan-dev
    - job: tf-infra-deploy-dev
      optional: true
    - job: build-service-image
```

For production environments using independent tag-based promotion, shared infrastructure changes that are prerequisites for a service release MUST be tagged, deployed, and verified before the service tag is created.

---

## 4. Component Usage

| ID           | Requirement                                                                         | Level  | Rationale       |
| ------------ | ----------------------------------------------------------------------------------- | ------ | --------------- |
| CICD-USE-001 | WHEN implementing delivery jobs in a project pipeline THE SYSTEM SHALL use CI Catalog components and SHALL NOT reimplement those jobs inline | MUST   | Standardization |
| CICD-USE-002 | WHEN referencing a CI Catalog component THE SYSTEM SHALL pin the version to an exact semver tag | MUST   | Reproducibility |
| CICD-USE-003 | WHEN including a CI Catalog component THE SYSTEM SHALL reference it via `$CI_SERVER_FQDN` include syntax | MUST   | Portability     |
| CICD-USE-004 | WHEN wiring component jobs into a pipeline DAG THE SYSTEM SHALL set dependency inputs explicitly | MUST   | Correctness     |
| CICD-USE-005 | WHEN a new component release is available THE SYSTEM SHOULD update the component version within 30 days | SHOULD | Security        |
| CICD-USE-006 | WHEN the default `pipeline-trigger-rules` do not fit pipeline needs THE SYSTEM MAY permit overrides via `pipeline-trigger-rules` | MAY    | Flexibility     |
| CICD-USE-007 | WHEN configuring CI component inputs THE SYSTEM SHALL derive input mappings from the selected component's `template.yml` `spec.inputs` for the exact pinned version in use | MUST   | Correctness     |
| CICD-USE-008 | WHEN the component contract supports artifact promotion THE SYSTEM SHOULD reuse previously built immutable artifacts instead of rebuilding them during release promotion | SHOULD | Reproducibility |
| CICD-USE-009 | WHEN a pipeline implements Lambda rollout via CodeDeploy THE SYSTEM SHALL use the `deploy/lambda-codedeploy` CI Catalog component rather than reimplementing that job inline | MUST   | Safe standardized rollout |

### 4.1 Include Syntax

```yaml
include:
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/<domain>/<component>@<version>
    inputs:
      <<: *base
      # component-specific inputs
```

```text
# Bad — hard-coded domain
- component: gitlab.com/dutchbros/dutch-tooling/ci-catalog/build/container@2.0.4

# Good — portable
- component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/build/container@2.0.4

# Bad — unpinned
- component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/build/container@latest

# Good — exact semver
- component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/build/container@2.0.4
```

For CI component usage, the authoritative input contract is the selected component's `template.yml` `spec.inputs` for the exact pinned version. The generated README is a supporting reference and MUST match that contract. Component input mappings MUST align to that contract. Examples in this specification are illustrative only and MUST NOT be used as a substitute for reading that contract.

### 4.2 Available Components

Each domain is a separate Git repository versioned independently. The **Latest** column shows the most recent tag at time of writing; always verify against the repository before pinning.

| Domain | Component | Latest | Purpose |
|--------|-----------|--------|---------|
| `build` | `container` | 2.0.4 | Build and push Docker images to ECR |
| `build` | `packer` | 2.0.4 | Build AMIs with Packer |
| `build` | `openapi-docs` | 2.0.4 | Extract OpenAPI specs from FastAPI/Starlette apps and publish to S3 |
| `build` | `pypi-publish` | 2.0.4 | Build and publish Python packages to GitLab PyPI registry |
| `deploy` | `cloudflare` | 2.0.8 | Deploy to Cloudflare Pages or Workers via Wrangler |
| `deploy` | `ecs-service` | 2.0.8 | Deploy to ECS via task definition update |
| `deploy` | `ecs-codedeploy` | 2.0.8 | Blue/green ECS deploy via CodeDeploy |
| `deploy` | `ecs-run-task` | 2.0.8 | Run one-off ECS tasks (migrations, seeds) |
| `deploy` | `lambda` | 2.0.8 | Direct Lambda deploy for documented simple-service exceptions |
| `deploy` | `lambda-codedeploy` | 2.0.8 | Deploy Lambda aliases via CodeDeploy traffic shifting |
| `deploy` | `update-parameter-store` | 2.0.8 | Update SSM Parameter Store values |
| `terraform` | `validate` | 2.0.6 | `terraform validate` + workspace init |
| `terraform` | `plan` | 2.0.6 | `terraform plan` with artifact output |
| `terraform` | `apply` | 2.0.6 | `terraform apply` against the target workspace and tfvars (fresh apply, not saved-plan consumption) |
| `security` | `scanners` | 2.0.7 | SAST, IaC SAST, secret detection, dependency scanning |
| `security` | `approval-gate` | 2.0.7 | Manual approval gate for environment promotion |
| `security` | `secure-code-training` | 2.0.7 | Verify developers have completed required secure coding training via SecureFlag |
| `testing` | `pytest` | 2.0.4 | Run pytest with uv or pip dependency management |
| `testing` | `flake8` | 2.0.4 | Run flake8 linting |
| `testing` | `python-script` | 2.0.4 | Run arbitrary Python commands (ruff, mypy, pytest) in uv-managed projects |
| `testing` | `node-script` | 2.0.4 | Run arbitrary Node.js commands (build, lint, check) in pnpm-managed projects |

### 4.3 Dependency Wiring

Each component exposes a `*-dependencies` input that maps to `needs`. Wire these to form the DAG.

```yaml
# Terraform plan depends on validate
- component: .../terraform/plan@2.0.3
  inputs:
    <<: *terraform-base-inputs
    environment: dev
    terraform-plan-dependencies: [terraform-validate-dev]

# Apply depends on plan + approval gate
- component: .../terraform/apply@2.0.3
  inputs:
    <<: *terraform-base-inputs
    environment: stage
    deploy-terraform-dependencies: [terraform-plan-stage, stage-approval-gate]
```

When a dependency job only runs in certain pipeline contexts (e.g., `terraform-validate-dev` does not run on tag pipelines), override the generated job to mark the need as optional:

```yaml
terraform-plan-dev:
  needs:
    - job: terraform-validate-dev
      optional: true
```

### 4.4 Supported Promotion Archetypes

| Archetype | Non-Prod Trigger | Prod Trigger | Approval Gates | Typical Use |
|-----------|------------------|--------------|----------------|-------------|
| `dev -> stage -> prod` | Default branch | Tag or release policy | Stage + prod manual gates | Application delivery with a formal stage environment |
| `dev -> prod` | Default branch | Tag | Prod manual gate | Repos without a stage environment |
| `lambda alias + CodeDeploy` | Default branch | Tag | Stage + prod manual gates | Promoted Lambda services that use stable aliases and controlled traffic shifting |
| `fan-out terraform mono-repo` | MR plans + default-branch non-prod applies | Tag for prod-class roots | Aggregated prod manual gate | Multi-root infrastructure delivery |

When a pipeline includes a stage environment, stage promotion MUST remain explicit and manually gated. Production promotion SHOULD use version tags to create an auditable release artifact.

Direct `deploy/lambda` usage remains acceptable only for documented simple-service exceptions, such as narrowly scoped utility Lambdas or Lambda@Edge-style constraints recorded in the feature `design.md`.

### 4.5 Immutable Artifact Promotion

Some promotion pipelines intentionally reuse artifacts built earlier on the default branch:

- Container images may be built and pushed once with an immutable commit SHA tag.
- Release pipelines MAY promote that existing artifact into stage or prod without rebuilding it.
- This pattern is valid when the deploy component contract references a previously built immutable artifact and the promotion gate remains explicit.

### 4.6 Multi-Root Terraform Delivery

Terraform mono-repos MAY fan out validate, plan, and apply jobs across many roots in the same pipeline. When multiple roots reuse workspace names like `dev`, `stage`, and `prod`, use component `job-name-prefix` inputs and stack-specific state prefixes to avoid job and state collisions.

---

## 5. Component Development

| ID           | Requirement                                                                              | Level  | Rationale       |
| ------------ | ---------------------------------------------------------------------------------------- | ------ | --------------- |
| CICD-DEV-001 | WHEN defining a CI Catalog component THE SYSTEM SHALL store it in `templates/<component-name>/template.yml` | MUST | Catalog format  |
| CICD-DEV-002 | WHEN declaring `spec.inputs` THE SYSTEM SHALL include a `description` for every input | MUST | Documentation   |
| CICD-DEV-003 | WHEN declaring `spec.inputs` THE SYSTEM SHALL include a `type` for every input | MUST | Validation      |
| CICD-DEV-004 | WHEN defining a component template THE SYSTEM SHALL include the `---` separator between `spec` and job definitions | MUST | GitLab requirement |
| CICD-DEV-005 | WHEN managing a component repository THE SYSTEM SHALL include the `gitlab-ci-component-tooling` submodule | MUST | Shared tooling  |
| CICD-DEV-006 | WHEN managing a component repository THE SYSTEM SHALL enable pre-commit hooks via `setup-git-hook.sh` | MUST | Quality gate    |
| CICD-DEV-007 | WHEN managing component documentation THE SYSTEM SHALL auto-generate component READMEs via `generate-readme.sh` | MUST | Consistency     |
| CICD-DEV-008 | WHEN naming generated jobs THE SYSTEM SHALL interpolate at least one input to guarantee uniqueness | MUST | Multi-include   |
| CICD-DEV-009 | WHEN defining reusable component contracts THE SYSTEM SHALL expose `pipeline-trigger-rules`, component-specific `*-dependencies`, and `stage` inputs | MUST | Composability   |
| CICD-DEV-010 | WHEN defining a `stage` input THE SYSTEM SHOULD default it to `"DutchLine"` | SHOULD | Convention      |
| CICD-DEV-011 | WHEN defining a `*-dependencies` input THE SYSTEM SHOULD default it to `[]` | SHOULD | Zero-config     |
| CICD-DEV-012 | WHEN selecting component base images THE SYSTEM SHOULD use base images from `ci-catalog/containers` | SHOULD | Supply chain    |

### 5.1 Repository Structure

Each CI Catalog domain is a separate Git repository containing one or more components:

```
<domain>/
├── .gitlab-ci.yml              # Validate + release pipeline
├── .gitmodules                 # Tooling submodule reference
├── .pre-commit-config.yaml     # Symlink to tooling config
├── README.md                   # Domain overview, setup, contributing
├── tooling/                    # gitlab-ci-component-tooling submodule
└── templates/
    └── <component-name>/
        ├── template.yml        # Component definition
        └── README.md           # Auto-generated from spec.inputs
```

### 5.2 Component Template Format

A `template.yml` has two sections separated by `---`:

1. **`spec.inputs`** — typed input declarations with descriptions and optional defaults
2. **Job definitions** — use `$[[ inputs.<name> ]]` for interpolation

```yaml
spec:
  inputs:
    container-name:
      type: string
      description: Name of the container, used to name the Docker image and job.
    pipeline-trigger-rules:
      type: array
      description: Rules controlling when this job runs.
      default:
        - if: '$CI_COMMIT_BRANCH == "main"'
    build-container-dependencies:
      type: array
      description: List of jobs this job depends on via needs.
      default: []
    stage:
      type: string
      description: Pipeline stage this job runs in.
      default: "DutchLine"
---
build-$[[ inputs.container-name ]]-image:
  stage: $[[ inputs.stage ]]
  needs: $[[ inputs.build-container-dependencies ]]
  rules: $[[ inputs.pipeline-trigger-rules ]]
  image: $CI_REGISTRY/dutchbros/dutch-tooling/ci-catalog/containers/dockerbuild-baseline:latest
  script:
    - echo "Build logic here"
```

### 5.3 Shared Input Patterns

These inputs MUST appear on every component to ensure consistent composability:

| Input | Type | Default | Purpose |
|-------|------|---------|---------|
| `pipeline-trigger-rules` | array | Domain-appropriate default | Controls when the job runs |
| `*-dependencies` | array | `[]` | Wires `needs` for DAG execution |
| `stage` | string | `"DutchLine"` | Pipeline stage assignment |
| `runner-tags` | array | *(required)* | Runner selection |

### 5.4 Job Naming

Job names MUST include at least one interpolated input to guarantee uniqueness when a component is included multiple times (e.g., per-environment plans):

```yaml
# Good — unique per environment
$[[ inputs.job-name-prefix ]]$[[ inputs.environment ]]:
  stage: $[[ inputs.stage ]]

# Good — unique per container
build-$[[ inputs.container-name ]]-image:
  stage: $[[ inputs.stage ]]

# Bad — collides on multi-include
build-image:
  stage: $[[ inputs.stage ]]
```

---

## 6. Versioning and Release

| ID           | Requirement                                                              | Level  | Rationale       |
| ------------ | ------------------------------------------------------------------------ | ------ | --------------- |
| CICD-VER-001 | WHEN versioning a component repository THE SYSTEM SHALL use semantic versioning | MUST | Predictability  |
| CICD-VER-002 | WHEN creating a release THE SYSTEM SHALL use Git tags matching `v?X.Y.Z` | MUST | Automation      |
| CICD-VER-003 | WHEN a breaking input change is introduced THE SYSTEM SHALL increment the major version | MUST | Consumer safety |
| CICD-VER-004 | WHEN versioning components in a repository THE SYSTEM SHALL version all components in that repository together | MUST | Simplicity      |
| CICD-VER-005 | WHEN creating a release tag THE SYSTEM SHOULD include a description of changes | SHOULD | Traceability    |

### 6.1 What Constitutes a Breaking Change

- Removing or renaming an input
- Changing an input's type
- Removing a default value (making a previously optional input required)
- Changing job name interpolation (breaks consumer `needs` references)

### 6.2 Release Workflow

```bash
# Tag and push
git tag 2.1.0
git push origin 2.1.0
```

The `release-component` CI job creates a GitLab Release automatically when a tag matching `v?X.Y.Z` is pushed.

---

## 7. Component Validation

| ID           | Requirement                                                                          | Level | Rationale   |
| ------------ | ------------------------------------------------------------------------------------ | ----- | ----------- |
| CICD-VAL-001 | WHEN a merge request is opened THE SYSTEM SHALL ensure `validate-component-structure` passes | MUST | Quality     |
| CICD-VAL-002 | WHEN a merge request is opened THE SYSTEM SHALL ensure `validate-readme-sync` passes | MUST | Accuracy    |
| CICD-VAL-003 | WHEN publishing a component template THE SYSTEM SHALL ensure the YAML is valid and parseable | MUST | Correctness |
| CICD-VAL-004 | WHEN declaring component inputs THE SYSTEM SHALL ensure all inputs have descriptions and types | MUST | Usability   |

### 7.1 Validation Checks

The component repo `.gitlab-ci.yml` runs two validation jobs on merge requests:

| Job | Checks |
|-----|--------|
| `validate-component-structure` | `templates/*/template.yml` exists, valid YAML, `spec.inputs` present, `---` separator, all inputs have descriptions and types |
| `validate-readme-sync` | Auto-generated READMEs match current `template.yml` state |

### 7.2 Component Repo Pipeline

```yaml
stages:
  - validate
  - release

validate-readme-sync:
  stage: validate
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
  script:
    - bash ./tooling/scripts/generate-readme.sh
    - git diff --exit-code templates/*/README.md

validate-component-structure:
  stage: validate
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
  script:
    - # Validates YAML, spec.inputs, separator, descriptions, and types

release-component:
  stage: release
  rules:
    - if: $CI_COMMIT_TAG =~ /^v?\d+\.\d+\.\d+$/
  release:
    tag_name: $CI_COMMIT_TAG
    description: "Release $CI_COMMIT_TAG"
```

---

## 8. Base Images

| ID           | Requirement                                                                  | Level  | Rationale      |
| ------------ | ---------------------------------------------------------------------------- | ------ | -------------- |
| CICD-IMG-001 | WHEN running CI jobs THE SYSTEM SHALL use base images from `ci-catalog/containers` | MUST | Supply chain   |
| CICD-IMG-002 | WHEN referencing CI images THE SYSTEM SHALL use the `$CI_REGISTRY` path | MUST | Portability    |
| CICD-IMG-003 | WHEN introducing a new base image THE SYSTEM SHALL add it to the `containers` repository | MUST | Centralization |
| CICD-IMG-004 | WHEN building base images THE SYSTEM SHOULD keep them minimal and purpose-built | SHOULD | Security       |

### 8.1 Image Hierarchy

| Layer | Image | Contents |
|-------|-------|----------|
| Baseline | `alpine-baseline` | Alpine Linux, curl, git, jq, yq, make |
| Baseline | `python-baseline` | Python 3.13, DevOps tools, PostgreSQL client |
| Baseline | `python-lambda-baseline` | AWS Lambda Python 3.13 base |
| Operations | `dockerbuild-baseline` | Docker CLI, Buildx, AWS CLI (on alpine-baseline) |
| Operations | `terraform-baseline` | Terraform with GPG verification (on alpine-baseline) |
| Operations | `pytest-baseline` | pytest, pipenv, uv (on python-baseline) |

### 8.2 Image Reference Format

```yaml
# Good
image: $CI_REGISTRY/dutchbros/dutch-tooling/ci-catalog/containers/terraform-baseline:latest

# Bad — hard-coded registry
image: registry.gitlab.com/dutchbros/dutch-tooling/ci-catalog/containers/terraform-baseline:latest
```

---

## 9. Security and Approval Gates

| ID           | Requirement                                                                   | Level  | Rationale       |
| ------------ | ----------------------------------------------------------------------------- | ------ | --------------- |
| CICD-SEC-001 | WHEN defining a delivery pipeline THE SYSTEM SHALL include the `security/scanners` component | MUST | Compliance      |
| CICD-SEC-002 | WHEN a pipeline deploys to a stage environment THE SYSTEM SHALL require a manual approval gate for that deployment | MUST | Change control  |
| CICD-SEC-003 | WHEN a pipeline deploys to production THE SYSTEM SHALL require a manual approval gate | MUST | Change control  |
| CICD-SEC-004 | WHEN defining an approval gate THE SYSTEM SHALL make it depend on the plan or build jobs for the gated environment | MUST | Informed review |
| CICD-SEC-005 | WHEN security scanners fail THE SYSTEM SHOULD block merge | SHOULD | Shift left      |
| CICD-SEC-006 | WHEN a delivery pipeline uses approval-gate jobs THE SYSTEM SHALL treat those jobs as pipeline controls and SHALL NOT treat them as substitutes for DutchSpec Gate 5 acceptance or Gate 6 release approval | MUST | Governance alignment |
| CICD-SEC-007 | WHEN a pipeline promotes work governed by full DutchSpec to production THE SYSTEM SHALL require QA validation and Product acceptance before release promotion | MUST | Gate 5 alignment |
| CICD-SEC-008 | WHEN a pipeline promotes work to production THE SYSTEM SHALL require active monitoring and a documented recovery procedure aligned to Release Governance before Gate 6 approval | MUST | Release readiness |

### 9.1 Scanner Configuration

The scanners component wraps GitLab's built-in SAST, IaC SAST, Secret Detection, and Dependency Scanning templates. It runs in the `test` stage by default and skips tag pipelines.

```yaml
include:
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/scanners@2.0.7
```

### 9.2 Approval Gate Pattern

```yaml
# Stage gate — manual, depends on dev deploy + stage plan
- component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
  inputs:
    gate-name: stage-deployment-approval
    environment: stage-approval
    approval-gate-dependencies: [terraform-deploy-dev, terraform-plan-stage]
    pipeline-trigger-rules:
      - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"
        when: manual

# Prod gate — manual, depends on prod plan
- component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
  inputs:
    gate-name: prod-deployment-approval
    environment: prod-approval
    approval-gate-dependencies: [terraform-plan-prod]
    pipeline-trigger-rules:
      - if: "$CI_COMMIT_TAG"
        when: manual
```

### 9.3 DutchSpec Gate Mapping

- **Gate 5 (Acceptance -> Release):** For work following full DutchSpec, release promotion depends on signed [QA Validation](../templates/qa-validation.template.md) and Product acceptance in addition to pipeline success.
- **Gate 6 (Release -> Post-Launch):** The release approver confirms monitoring is active, the documented recovery procedure is ready, and rollout is being intentionally initiated per [Release Governance](../docs/06-release-governance.md).
- **Approval-gate jobs:** These jobs enforce the pipeline decision point and its dependencies. They do not, by themselves, satisfy the required acceptance or release artifacts.
- **Operational tasks:** For standalone operational work that does not use the full DutchSpec feature flow, the required approval evidence comes from the approved operational task or change record plus the applicable release checks.

---

## Appendix A: Reference Pipeline — Terraform Only

This reference pipeline is illustrative only. Validate every component input against the selected component contract before copying it into a project pipeline.

This example uses the current Terraform CI contract: `terraform/apply` performs a fresh apply for the target workspace and tfvars file after approval. It does not consume a saved plan artifact.

A project with only Terraform infrastructure and no application build/deploy:

```yaml
stages:
  - test
  - DutchLine

.base: &base
  runner-tags: [aws-build]
  project: "<project-name>"

.terraform-base-inputs: &terraform-base-inputs
  <<: *base
  tf-root: "./infra"

include:
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/scanners@2.0.7

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/validate@2.0.6
    inputs:
      <<: *terraform-base-inputs
      environment: dev

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.6
    inputs:
      <<: *terraform-base-inputs
      environment: dev
      terraform-plan-dependencies: [terraform-validate-dev]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.6
    inputs:
      <<: *terraform-base-inputs
      environment: stage
      terraform-plan-dependencies: [terraform-validate-dev]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.6
    inputs:
      <<: *terraform-base-inputs
      environment: prod
      terraform-plan-dependencies: [terraform-validate-dev]
      pipeline-trigger-rules:
        - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        - if: "$CI_COMMIT_TAG"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.6
    inputs:
      <<: *terraform-base-inputs
      environment: dev
      deploy-terraform-dependencies: [terraform-plan-dev]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
    inputs:
      gate-name: stage-deployment-approval
      environment: stage-approval
      approval-gate-dependencies: [terraform-deploy-dev, terraform-plan-stage]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"
          when: manual

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.6
    inputs:
      <<: *terraform-base-inputs
      environment: stage
      deploy-terraform-dependencies: [terraform-plan-stage, stage-approval-gate]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
    inputs:
      gate-name: prod-deployment-approval
      environment: prod-approval
      approval-gate-dependencies: [terraform-plan-prod]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.6
    inputs:
      <<: *terraform-base-inputs
      environment: prod
      deploy-terraform-dependencies: [terraform-plan-prod, prod-approval-gate]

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

---

## Appendix B: Reference Pipeline — ECS Service

This reference pipeline is illustrative only. Validate every component input against the selected component contract before copying it into a project pipeline.

A project that builds a container image and deploys to ECS with Terraform-managed infrastructure:

```yaml
stages:
  - test
  - DutchLine

.base: &base
  runner-tags: [aws-build]
  project: "loyalty-api"

.terraform-base-inputs: &terraform-base-inputs
  <<: *base
  tf-root: "./infra"

.build-container-inputs: &build-container-inputs
  <<: *base
  ecr-repo: "111111111111.dkr.ecr.us-west-2.amazonaws.com"
  commit-hash: $CI_COMMIT_SHORT_SHA
  dockerfile: ./Dockerfile

.deploy-ecs-inputs: &deploy-ecs-inputs
  <<: *base
  ecr-account-id: "111111111111"
  ecr-repo: "111111111111.dkr.ecr.us-west-2.amazonaws.com"
  aws-region: us-west-2
  image-name: loyalty-api
  image-tag: $CI_COMMIT_SHORT_SHA
  cluster-name: loyalty

include:
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/scanners@2.0.7

  # Terraform validate, plan, apply (dev/stage/prod) ...
  # (same pattern as Appendix A)

  # Container build
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/build/container@2.0.4
    inputs:
      <<: *build-container-inputs
      container-name: loyalty-api
      aws-region: us-west-2
      build-container-dependencies: [terraform-deploy-dev]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  # ECS deploy per environment
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/deploy/ecs-service@2.0.8
    inputs:
      <<: *deploy-ecs-inputs
      environment: dev
      account-id: "222222222222"
      service-name: loyalty-api
      service-names: "loyalty-api"
      deploy-ecs-dependencies: [build-loyalty-api-image]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
    inputs:
      gate-name: stage-deployment-approval
      environment: stage-approval
      approval-gate-dependencies: [deploy-loyalty-api-dev]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"
          when: manual

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/deploy/ecs-service@2.0.8
    inputs:
      <<: *deploy-ecs-inputs
      environment: stage
      account-id: "333333333333"
      service-name: loyalty-api
      service-names: "loyalty-api"
      deploy-ecs-dependencies: [stage-approval-gate]
```

---

## Appendix C: Reference Pipeline — Lambda

This reference pipeline is illustrative only. Validate every component input against the selected component contract before copying it into a project pipeline.

A promoted Lambda service that builds a container image once, deploys through a stable alias in dev and stage from the default branch, and promotes prod from a tag without rebuilding:

```yaml
stages:
  - test
  - DutchLine

.base: &base
  runner-tags: [aws-build]
  project: "procurement-reconciliation"

.aws: &aws
  aws-region: us-west-2
  ecr-repo: "111111111111.dkr.ecr.us-west-2.amazonaws.com"
  commit-hash: $CI_COMMIT_SHORT_SHA

.terraform-base-inputs: &terraform-base-inputs
  <<: *base
  tf-root: "./infra"

.lambda-inputs: &lambda-inputs
  <<: *aws
  runner-tags: [aws-build]
  container-name: "procurement-reconciliation"
  dockerfile: "Dockerfile"

.deploy-inputs: &deploy-inputs
  project: "procurement-reconciliation"
  runner-tags: [aws-build]
  <<: *aws
  lambda-name: "procurement-reconciliation"
  function-name: "procurement-reconciliation"
  ecr-account-id: "111111111111"
  alias-name: "live"

include:
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/scanners@2.0.7

  # Terraform validate, plan, apply (dev/stage/prod) ...

  # Container build
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/build/container@2.0.4
    inputs:
      <<: *lambda-inputs
      container-name: procurement-reconciliation
      build-container-dependencies: [terraform-validate-dev]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  # Dev deployment via stable alias + CodeDeploy
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/deploy/lambda-codedeploy@2.0.8
    inputs:
      <<: *deploy-inputs
      environment: dev
      account-id: "222222222222"
      dependencies: [terraform-deploy-dev, build-procurement-reconciliation-image]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  # Stage approval + deploy
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
    inputs:
      gate-name: stage-deployment-approval
      environment: stage-approval
      approval-gate-dependencies:
        [build-procurement-reconciliation-image, terraform-deploy-dev, deploy-procurement-reconciliation-dev-lambda-codedeploy, terraform-plan-stage]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"
          when: manual

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/deploy/lambda-codedeploy@2.0.8
    inputs:
      <<: *deploy-inputs
      environment: stage
      account-id: "333333333333"
      dependencies:
        [build-procurement-reconciliation-image, terraform-deploy-stage, stage-approval-gate]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  # Prod approval + deploy promotes the existing immutable artifact by tag without rebuilding
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
    inputs:
      gate-name: prod-deployment-approval
      environment: prod-approval
      approval-gate-dependencies: [terraform-plan-prod]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_TAG"
          when: manual

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/deploy/lambda-codedeploy@2.0.8
    inputs:
      <<: *deploy-inputs
      environment: prod
      account-id: "444444444444"
      deployment-config: "CodeDeployDefault.LambdaCanary10Percent5Minutes"
      dependencies: [terraform-deploy-prod, prod-approval-gate]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_TAG"
```

Use direct `deploy/lambda` only for approved simple-service exceptions documented in the feature `design.md`. Those cases still use container-image packaging by default unless the Terraform spec exception criteria apply.

---

## Appendix D: Reference Pipeline — Terraform Mono-Repo

This reference pipeline is illustrative only. Use `job-name-prefix` and stack-specific state prefixes when multiple Terraform roots reuse the same workspace names.

```yaml
.base: &base
  runner-tags: [aws-build]
  project: "terraform-infrastructure"

.terraform-base-inputs: &terraform-base-inputs
  <<: *base
  tf-root: "./"

include:
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/validate@2.0.6
    inputs:
      <<: *terraform-base-inputs
      tf-root: "portal"
      environment: dev
      job-name-prefix: "terraform-validate-portal-"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.6
    inputs:
      <<: *terraform-base-inputs
      tf-root: "portal"
      environment: prod
      job-name-prefix: "terraform-plan-portal-"
      terraform-plan-dependencies: [terraform-validate-portal-dev]
      pipeline-trigger-rules:
        - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
        - if: "$CI_COMMIT_TAG"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/approval-gate@2.0.7
    inputs:
      gate-name: prod-deployment-approval
      environment: prod-approval
      approval-gate-dependencies: [terraform-plan-portal-prod, terraform-plan-loyalty-prod, terraform-plan-prod]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_TAG"
          when: manual
```

---

## Appendix E: Reference Pipeline — Shared Repo (Multi-Service + Shared Infra)

This reference pipeline is illustrative only. Validate every component input against the selected component contract before copying it into a project pipeline.

A shared repository containing shared infrastructure (`infrastructure/`) and one or more services, each with its own Terraform root, container build, and ECS deployment. Shared infrastructure deploys before service stacks per CICD-PIPE-007.

```yaml
stages:
  - test
  - DutchLine

.base: &base
  runner-tags: [aws-build]
  project: "experience"

.infra-tf: &infra-tf
  <<: *base
  tf-root: "./infrastructure"
  job-name-prefix: "tf-infra-"

.service-tf: &service-tf
  <<: *base
  tf-root: "./services/ecs-template/infra"
  job-name-prefix: "tf-ecs-template-"

.build-container-inputs: &build-container-inputs
  <<: *base
  ecr-repo: "111111111111.dkr.ecr.us-west-2.amazonaws.com"
  commit-hash: $CI_COMMIT_SHORT_SHA
  dockerfile: ./services/ecs-template/Dockerfile

.deploy-ecs-inputs: &deploy-ecs-inputs
  <<: *base
  ecr-account-id: "111111111111"
  ecr-repo: "111111111111.dkr.ecr.us-west-2.amazonaws.com"
  aws-region: us-west-2
  image-name: ecs-template
  image-tag: $CI_COMMIT_SHORT_SHA
  cluster-name: experience

include:
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/security/scanners@2.0.7

  # --- Shared infrastructure ---
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/validate@2.0.6
    inputs:
      <<: *infra-tf
      environment: dev

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.6
    inputs:
      <<: *infra-tf
      environment: dev
      terraform-plan-dependencies: [tf-infra-validate-dev]
      pipeline-trigger-rules:
        - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
          changes: [infrastructure/**/*]
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"
          changes: [infrastructure/**/*]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.6
    inputs:
      <<: *infra-tf
      environment: dev
      deploy-terraform-dependencies: [tf-infra-plan-dev]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"
          changes: [infrastructure/**/*]

  # --- Service: ecs-template ---
  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/validate@2.0.6
    inputs:
      <<: *service-tf
      environment: dev

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/plan@2.0.6
    inputs:
      <<: *service-tf
      environment: dev
      terraform-plan-dependencies: [tf-ecs-template-validate-dev]

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/build/container@2.0.4
    inputs:
      <<: *build-container-inputs
      container-name: ecs-template
      aws-region: us-west-2
      build-container-dependencies: [tf-ecs-template-validate-dev]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/terraform/apply@2.0.6
    inputs:
      <<: *service-tf
      environment: dev
      deploy-terraform-dependencies: [tf-ecs-template-plan-dev, tf-infra-deploy-dev, build-ecs-template-image]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

  - component: $CI_SERVER_FQDN/dutchbros/dutch-tooling/ci-catalog/deploy/ecs-codedeploy@2.0.8
    inputs:
      <<: *deploy-ecs-inputs
      environment: dev
      account-id: "222222222222"
      service-name: ecs-template
      deploy-ecs-dependencies: [tf-ecs-template-deploy-dev, build-ecs-template-image]
      pipeline-trigger-rules:
        - if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH"

# DAG overrides -- shared infra is optional when unchanged
tf-infra-plan-dev:
  needs:
    - job: tf-infra-validate-dev
      optional: true

tf-ecs-template-deploy-dev:
  needs:
    - job: tf-ecs-template-plan-dev
    - job: tf-infra-deploy-dev
      optional: true
    - job: build-ecs-template-image
```

> **Key pattern:** The service deploy job (`tf-ecs-template-deploy-dev`) declares `tf-infra-deploy-dev` as an `optional: true` dependency. When shared infrastructure changes in the same pipeline, it deploys first. When only the service changes, the infra job does not exist and the service proceeds independently.
>
> **Production promotion:** For tag-based production promotion, shared infrastructure changes that are prerequisites for a service release MUST be tagged, deployed, and verified before the service tag is created.

---

## Appendix F: Changelog

| Version | Date       | Changes         |
| ------- | ---------- | --------------- |
| 1.5.0   | 2026-03-25 | Added 6 new components to the Available Components table: `build/openapi-docs`, `build/pypi-publish`, `deploy/cloudflare`, `security/secure-code-training`, `testing/python-script`, `testing/node-script`. Added Latest version column to the components table. Updated all reference pipeline examples to latest component tags (build@2.0.4, deploy@2.0.8, security@2.0.7, terraform@2.0.6). |
| 1.4.1   | 2026-03-25 | Updated parent spec section reference from Section 10 to Section 9 following DUTCHSPEC v1.3.0 renumbering. |
| 1.4.0   | 2026-03-17 | Added Lambda CodeDeploy component guidance (CICD-USE-009), documented `deploy/lambda-codedeploy` in available components, expanded promotion archetypes for alias-backed Lambda rollout, and rewrote the Appendix C Lambda reference pipeline around stable aliases and CodeDeploy-managed promotion. |
| 1.3.0   | 2026-03-16 | Added shared infrastructure ordering requirement (CICD-PIPE-007) with subsection 3.5 and Appendix E reference pipeline for shared-repo multi-service pipelines with optional infra dependencies. |
| 1.2.4   | 2026-03-13 | Added explicit tag-only trigger rules to the Appendix C production Lambda deploy example so the reference pipeline matches the documented tag-promotion behavior. |
| 1.2.3   | 2026-03-13 | Added parent/child CI semantics and explicit Gate 5 / Gate 6 governance linkage so approval-gate jobs are treated as pipeline controls rather than substitutes for DutchSpec acceptance and release evidence. |
| 1.2.2   | 2026-03-13 | Aligned conditional requirement statements with RFC 2119 levels so `SHOULD` and `MAY` rows now use matching modal verbs while preserving the DutchSpec conditional requirement format. |
| 1.2.1   | 2026-03-13 | Rewrote CI/CD requirement table statements to follow DutchSpec's conditional requirement format and removed RFC 2119 priority terms from requirement text. |
| 1.2.0   | 2026-03-13 | Added supported promotion archetypes, immutable artifact promotion guidance, multi-root Terraform pipeline guidance, corrected Terraform apply semantics, and tightened CI Catalog component development/validation contracts. |
| 1.1.0   | 2026-03-12 | Added authoritative component input requirements for consumers and clarified that spec examples are illustrative only. |
| 1.0.0   | 2026-03-09 | Initial release |
