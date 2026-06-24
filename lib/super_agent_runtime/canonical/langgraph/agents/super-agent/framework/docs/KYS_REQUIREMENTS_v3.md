# KYS-AUTOMATION: Requirements Specification
## User Persona-Based Requirements - v3
### Aligned with Multi-Agent Architecture & Customer Proposal

---

## 1. User Personas

### 1.1 Persona Overview

| Persona | Role | Description | Primary Interaction |
|---------|------|-------------|---------------------|
| **Requestor** | KYS Request Initiator | Business stakeholders (procurement, sourcing teams) who submit KYS assessment requests for new or existing suppliers | Submit requests, track progress, receive outcomes |
| **KYS Analyst** | KYS Case Worker | Operational analysts who process KYS cases day-to-day, interact with the AI assistant, review AI outputs, and handle routine decisions | Chat interface, case processing, data validation |
| **KYS Reviewer** | Senior KYS Analyst | Experienced analysts who handle escalated cases, resolve complex findings (ownership gaps, entity matching), and validate analyst work | Escalation review, complex case resolution |
| **Compliance Reviewer** | Compliance Officer | Compliance team members who sign off on screening results, approve risk reports, and make materiality decisions for sanctions/PEP/NN hits | Compliance sign-off, materiality decisions |
| **Team Lead / Manager** | Operations Manager | Manages KYS team workload, monitors SLAs, reviews team performance, and handles resource allocation | Dashboard, reporting, team management |
| **System Administrator** | Platform Admin | Configures the KYS platform, manages user access, maintains integrations, and monitors system health | Configuration, access control, monitoring |

---

## 2. Requestor Requirements

### 2.1 Overview
The Requestor is a business stakeholder (typically from procurement or sourcing) who needs a supplier assessed for compliance before onboarding or contract renewal. They interact minimally with the system but need clear visibility into request status and outcomes.

### 2.2 Functional Requirements

| ID | Requirement | Priority | Agent(s) Involved | Description |
|----|-------------|----------|-------------------|-------------|
| REQ-R-001 | Submit KYS Request | Must Have | Agent 1 | Requestor shall be able to submit a KYS request by providing supplier name, country, business unit, spend amount, spend currency, and supply category |
| REQ-R-002 | Request via Multiple Channels | Must Have | Agent 1 | System shall accept requests originating from CREW, Sourcing Hub, or directly via the KYS AI Assistant chat interface |
| REQ-R-003 | Receive Case Confirmation | Must Have | Agent 1 | Requestor shall receive confirmation with case ID, assigned analyst, case type, due diligence level (SDD/EDD), and estimated SLA |
| REQ-R-004 | Track Request Status | Must Have | All Agents | Requestor shall be able to check the current status of their KYS request, including which agent is currently processing and any pending actions |
| REQ-R-005 | Receive Outreach Notifications | Should Have | Agent 4 | Requestor shall be notified when outreach to the supplier is initiated and when responses are received or overdue |
| REQ-R-006 | CSR Exclusion Decision | Must Have | Agent 6 | When a supplier is found on the CSR exclusion list, Requestor shall be asked whether to continue or stop the KYS assessment |
| REQ-R-007 | Materiality Decision Input | Should Have | Agent 6 | Requestor shall be asked to provide input on negative news materiality decisions when applicable |
| REQ-R-008 | Receive Completion Notification | Must Have | Agent 7 | Requestor shall receive notification when the KYS assessment is complete, including the final risk rating (Green/Amber/Red/Critical) |
| REQ-R-009 | Access KYS Report | Should Have | Agent 7 | Requestor shall be able to access the final KYS report and risk rating via Sourcing Hub |
| REQ-R-010 | Cancellation Notification | Must Have | Agent 4 | Requestor shall be notified if a KYS case is cancelled due to non-response from supplier after maximum follow-ups |

### 2.3 Non-Functional Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-R-NF-001 | Simple Submission | Must Have | Request submission shall require no more than 6 data fields and be completable within 2 minutes |
| REQ-R-NF-002 | Status Visibility | Must Have | Request status shall be available in real-time via Sourcing Hub, CREW, or the KYS AI Assistant |
| REQ-R-NF-003 | Notification Timeliness | Should Have | All notifications to the Requestor shall be delivered within 5 minutes of the triggering event |

---

## 3. KYS Analyst Requirements

### 3.1 Overview
The KYS Analyst is the primary user of the KYS AI Assistant. They process cases end-to-end, interacting with the chat interface to guide the AI through each agent, reviewing AI-generated outputs, validating extracted data, and making routine decisions. The AI assistant augments their work rather than replacing them.

### 3.2 Functional Requirements

#### 3.2.1 Chat Interface & Case Management

| ID | Requirement | Priority | Agent(s) Involved | Description |
|----|-------------|----------|-------------------|-------------|
| REQ-A-001 | Initiate KYS via Chat | Must Have | Agent 1 | Analyst shall be able to initiate a KYS case through natural language conversation with the KYS AI Assistant |
| REQ-A-002 | View Case Queue | Must Have | Agent 1 | Analyst shall see their assigned case queue with priority ordering based on SLA urgency and case complexity |
| REQ-A-003 | Case Context Summary | Must Have | All Agents | AI Assistant shall provide a summary of the current case state including supplier details, current agent, completed steps, and pending actions |
| REQ-A-004 | Step-by-Step Progress | Must Have | All Agents | AI Assistant shall guide the analyst through each agent's sub-tasks, showing progress and outcomes at each step |
| REQ-A-005 | Resume In-Progress Cases | Must Have | All Agents | Analyst shall be able to resume any in-progress case from the exact point where processing was paused |
| REQ-A-006 | Multi-Case Management | Should Have | All Agents | Analyst shall be able to switch between multiple active cases within the chat interface |

#### 3.2.2 Agent 1: Work Allocation & Request Intake

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-010 | Auto-Create Case | Must Have | System shall automatically create the KYS case in Sourcing Hub and display the case ID to the analyst |
| REQ-A-011 | Risk Triage Display | Must Have | AI shall display the triage results including case type (e.g., Medium-High), due diligence level (SDD/EDD), and SLA (e.g., 6 days) |
| REQ-A-012 | Override Triage | Should Have | Analyst shall be able to override AI-suggested case type or DD level with justification logged to audit trail |
| REQ-A-013 | Workload Visibility | Should Have | Analyst shall see their current workload and pending case count |

#### 3.2.3 Agent 2: Preliminary Checks & Triage

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-020 | Company Identity Verification | Must Have | AI shall perform entity resolution against registries (e.g., Infogreffe) and display match results with confidence scores |
| REQ-A-021 | Duplicate Detection | Must Have | System shall check for existing KYS cases for the same supplier and alert the analyst if duplicates are found |
| REQ-A-022 | Previous KYS Validation | Must Have | System shall check if a valid (non-expired) KYS report already exists and display its validity period |
| REQ-A-023 | SDD/EDD Classification Display | Must Have | AI shall display the SDD/EDD decision with supporting rationale (AOP threshold, TPIGN status, PEP indicators) |
| REQ-A-024 | Data Mismatch Alert | Must Have | AI shall flag data mismatches between sources (e.g., registry name vs. Sourcing Hub name) and recommend outreach if needed |
| REQ-A-025 | Company Status Check | Must Have | AI shall verify that the company is active (not liquidated, dissolved, or inactive) before proceeding |

#### 3.2.4 Agent 3: Data & Document Collection

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-030 | Automated Document Retrieval | Must Have | System shall automatically retrieve available documents from Infogreffe, D&B, Ellipro, Provigis based on supplier country |
| REQ-A-031 | FR/Non-FR Routing | Must Have | System shall automatically determine the appropriate collection workflow based on supplier country (French vs. Non-French) |
| REQ-A-032 | Missing Data Identification | Must Have | AI shall identify which mandatory data points are missing after automated collection and list them clearly |
| REQ-A-033 | UBO Data Collection (EDD) | Must Have | For EDD cases, system shall collect UBO data from INPI and D&B |
| REQ-A-034 | Financial Data Retrieval | Should Have | System shall retrieve financial data from Power BI and display key metrics (turnover, dependency ratio) |
| REQ-A-035 | Outreach Trigger | Must Have | When data is incomplete, system shall recommend or automatically trigger outreach (Agent 4) with a summary of missing items |

#### 3.2.5 Agent 4: Outreach & Evidence Gathering

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-040 | AI-Generated Outreach | Must Have | AI shall generate outreach communication drafts for analyst review before sending |
| REQ-A-041 | Outreach Approval | Must Have | Analyst shall be able to review, edit, and approve outreach communications before they are sent |
| REQ-A-042 | Follow-up Scheduling | Must Have | System shall automatically schedule follow-ups at 7-day intervals, up to a maximum of 4 follow-ups |
| REQ-A-043 | Response Monitoring | Must Have | System shall monitor for supplier responses and notify the analyst when a response is received |
| REQ-A-044 | Response Interpretation | Should Have | AI shall interpret supplier responses and extracted documents, highlighting key information and gaps |
| REQ-A-045 | SLA Pause Management | Must Have | System shall support SLA pause when outreach is in progress and resume SLA tracking when outreach is resolved |
| REQ-A-046 | Auto-Cancel on Non-Response | Must Have | If supplier does not respond after 4 follow-ups and has no active contract, system shall recommend KYS cancellation |

#### 3.2.6 Agent 5: Data & Document Analysis

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-050 | Document Analysis with Confidence | Must Have | AI shall analyze all collected documents and display extracted data with confidence scores (e.g., Registry Match: 92%, LR: 86%) |
| REQ-A-051 | Legal Representative Identification | Must Have | AI shall identify legal representatives with recursive resolution (if LR is an entity, resolve to individuals) |
| REQ-A-052 | Ownership Chain Visualization | Should Have | AI shall display the ownership chain / shareholder structure in a clear hierarchical format |
| REQ-A-053 | Turnover & Dependency Analysis | Must Have | AI shall calculate and flag abnormal dependency ratios and turnover patterns |
| REQ-A-054 | UBO Identification (EDD) | Must Have | For EDD cases, AI shall extract UBO information from documents and validate against trusted registries |
| REQ-A-055 | Low-Confidence Alert | Must Have | AI shall highlight any extraction results below a configurable confidence threshold (default: 70%) for manual review |
| REQ-A-056 | Unresolved Ownership Flag | Must Have | AI shall flag unresolved ownership percentages and escalate to human review if ownership chain is incomplete |
| REQ-A-057 | Override AI Extraction | Must Have | Analyst shall be able to manually correct or override any AI-extracted data point with justification logged |

#### 3.2.7 Agent 6: Screening, Mitigation & Exception Handling

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-060 | Automated Screening Execution | Must Have | System shall automatically execute CSR exclusion, sanctions (SRM), PEP (Dow Jones), negative news, and E&S screenings |
| REQ-A-061 | Screening Results Display | Must Have | AI shall display screening results for each entity (supplier, LRs, UBOs) with match/no-match status and supporting details |
| REQ-A-062 | Hit Summarization | Must Have | For any screening hits, AI shall provide a narrative summary explaining the hit, its source, relevance, and recommended action |
| REQ-A-063 | False Positive Identification | Should Have | AI shall assess likelihood of false positive for each screening hit and provide reasoning |
| REQ-A-064 | Sanctions Hit Escalation | Must Have | Any sanctions hit shall be automatically escalated to the Compliance Reviewer with full context |
| REQ-A-065 | Negative News Materiality | Must Have | AI shall apply materiality thresholds to negative news results and provide a reasoning narrative for the analyst |
| REQ-A-066 | Screening Scope by DD Level | Must Have | System shall execute PEP screening only for EDD cases; CSR and sanctions screening for all cases |

#### 3.2.8 Agent 7: Risk Calculation, Reporting & Closure

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-070 | SRSM Auto-Population | Must Have | AI shall automatically populate the SRSM Excel template with all collected data points and screening results |
| REQ-A-071 | Risk Score Calculation | Must Have | AI shall calculate the risk score and display the final rating (Green/Amber/Red/Critical) with key contributing factors |
| REQ-A-072 | Anomaly Detection | Should Have | AI shall flag any anomalies or inconsistencies in the risk score calculation for analyst review |
| REQ-A-073 | Report Generation | Must Have | System shall generate the complete KYS report with all evidence, screening results, and risk assessment |
| REQ-A-074 | System Updates | Must Have | System shall automatically update Sourcing Hub risk rating, CREW status, and upload SRSM to SharePoint |
| REQ-A-075 | Validity Period | Must Have | System shall mark the KYS report as valid for 2 years from completion date |
| REQ-A-076 | Completion Notification | Must Have | System shall send completion notification to the Requestor and relevant stakeholders |

### 3.3 Non-Functional Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-A-NF-001 | Response Time | Must Have | AI Assistant shall respond to analyst queries within 5 seconds for conversational interactions |
| REQ-A-NF-002 | Document Processing Time | Should Have | Document analysis (Agent 5) shall complete within 10 minutes per document for standard PDFs |
| REQ-A-NF-003 | Screening Response Time | Should Have | All screening checks (Agent 6) shall complete within 5 minutes per entity |
| REQ-A-NF-004 | Audit Trail | Must Have | Every AI action and analyst decision shall be logged with timestamp, actor, action, and outcome |
| REQ-A-NF-005 | Data Provenance | Must Have | All extracted data shall be traceable to its source document and data source |
| REQ-A-NF-006 | Confidence Thresholds | Must Have | System shall support configurable confidence thresholds per data type (default: 70%) |
| REQ-A-NF-007 | Session Persistence | Must Have | Chat sessions shall persist across browser refreshes and support resumption of in-progress conversations |

---

## 4. KYS Reviewer Requirements

### 4.1 Overview
The KYS Reviewer is a senior analyst who handles escalated cases that exceed the routine decision-making scope of the KYS Analyst. They resolve complex entity matching, ownership gaps, data inconsistencies, and validate analyst work on high-risk cases.

### 4.2 Functional Requirements

| ID | Requirement | Priority | Agent(s) Involved | Description |
|----|-------------|----------|-------------------|-------------|
| REQ-RV-001 | Escalation Queue | Must Have | All Agents | Reviewer shall have a dedicated escalation queue showing cases requiring their attention, sorted by priority and SLA urgency |
| REQ-RV-002 | Full Case Context | Must Have | All Agents | When reviewing an escalated case, Reviewer shall see the complete case history including all AI actions, analyst decisions, and data collected |
| REQ-RV-003 | Ownership Resolution | Must Have | Agent 5 | Reviewer shall be able to manually resolve unresolved ownership chains by adding, editing, or confirming ownership data |
| REQ-RV-004 | Entity Matching Override | Must Have | Agent 2, 5 | Reviewer shall be able to confirm or reject AI entity matching results and provide the correct match with justification |
| REQ-RV-005 | Data Inconsistency Resolution | Must Have | Agent 2, 3, 5 | Reviewer shall be able to resolve data inconsistencies between sources by selecting the authoritative source and providing reasoning |
| REQ-RV-006 | Escalation Response | Must Have | All Agents | After resolving an escalation, Reviewer shall be able to return the case to automated processing with resolution notes |
| REQ-RV-007 | Bulk Case Review | Should Have | All Agents | Reviewer shall be able to review and approve multiple cases in batch when they share similar characteristics |
| REQ-RV-008 | Quality Audit | Should Have | All Agents | Reviewer shall be able to perform spot-check quality audits on completed cases processed by analysts |

### 4.3 Non-Functional Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-RV-NF-001 | Escalation SLA | Must Have | Escalated cases shall include SLA remaining time and visual urgency indicators |
| REQ-RV-NF-002 | Resolution Tracking | Must Have | All reviewer resolutions shall be logged with reasoning for compliance audit purposes |

---

## 5. Compliance Reviewer Requirements

### 5.1 Overview
The Compliance Reviewer (e.g., Sofia) is responsible for compliance-critical decisions including sanctions hit review, materiality assessments for negative news, risk report sign-off, and CSR exclusion override approvals. Their decisions carry regulatory weight and require complete audit trails.

### 5.2 Functional Requirements

| ID | Requirement | Priority | Agent(s) Involved | Description |
|----|-------------|----------|-------------------|-------------|
| REQ-CR-001 | Compliance Review Queue | Must Have | Agent 6, 7 | Compliance Reviewer shall have a dedicated queue for cases requiring compliance sign-off, clearly categorized by review type (sanctions, materiality, risk report) |
| REQ-CR-002 | Sanctions Hit Review | Must Have | Agent 6 | For any sanctions hit, Reviewer shall see full hit details including match type, source, match score, and AI-generated context summary |
| REQ-CR-003 | Sanctions Decision | Must Have | Agent 6 | Reviewer shall be able to approve (true hit) or reject (false positive) each sanctions hit with mandatory justification |
| REQ-CR-004 | Materiality Assessment | Must Have | Agent 6 | Reviewer shall be able to assess negative news materiality with access to the original articles, AI summary, and materiality threshold context |
| REQ-CR-005 | Risk Report Sign-off | Must Have | Agent 7 | Reviewer shall review and approve or reject the final risk report, SRSM score, and risk rating before case closure |
| REQ-CR-006 | Conditional Approval | Should Have | Agent 6, 7 | Reviewer shall be able to conditionally approve with additional requirements (e.g., "Approved pending UBO declaration update") |
| REQ-CR-007 | Return for Re-screening | Must Have | Agent 6 | Reviewer shall be able to return a case for re-screening if additional information changes the screening scope |
| REQ-CR-008 | Reject with Reasoning | Must Have | Agent 6, 7 | Reviewer shall be able to reject a case (stop KYS) with mandatory compliance reasoning logged to audit trail |
| REQ-CR-009 | Compliance Notes | Must Have | Agent 6, 7 | Reviewer shall be able to add compliance notes that become part of the permanent case record |
| REQ-CR-010 | Historical Decisions | Should Have | Agent 6 | Reviewer shall have access to their prior decisions on similar cases for consistency reference |

### 5.3 Non-Functional Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-CR-NF-001 | Decision Immutability | Must Have | Once a compliance decision is submitted, it shall be immutable and permanently logged |
| REQ-CR-NF-002 | Four-Eyes Principle | Should Have | System shall support four-eyes principle where high-risk compliance decisions require a second reviewer |
| REQ-CR-NF-003 | Compliance Audit Export | Must Have | All compliance decisions shall be exportable in a format suitable for regulatory audit |

---

## 6. Team Lead / Manager Requirements

### 6.1 Overview
The Team Lead / Manager oversees the KYS operations team, monitors SLA performance, manages workload distribution, and reports on team and process metrics. They need visibility across all active cases and team performance.

### 6.2 Functional Requirements

| ID | Requirement | Priority | Agent(s) Involved | Description |
|----|-------------|----------|-------------------|-------------|
| REQ-TL-001 | Operations Dashboard | Must Have | All Agents | Manager shall have a dashboard showing total open cases, cases by agent, SLA compliance rate, and automation rate |
| REQ-TL-002 | SLA Monitoring | Must Have | All Agents | Dashboard shall display real-time SLA compliance with alerts for cases approaching or exceeding SLA limits |
| REQ-TL-003 | Team Workload View | Must Have | Agent 1 | Manager shall see workload distribution across all analysts with case counts, complexity ratings, and SLA status |
| REQ-TL-004 | Case Reassignment | Must Have | Agent 1 | Manager shall be able to reassign cases between analysts to balance workload or handle absences |
| REQ-TL-005 | Backlog Monitoring | Must Have | All Agents | Dashboard shall show backlog trends (cases pending, average wait time, bottleneck identification by agent) |
| REQ-TL-006 | Performance Metrics | Should Have | All Agents | Manager shall access analyst performance metrics including cases completed, average processing time, and SLA compliance per analyst |
| REQ-TL-007 | Escalation Overview | Should Have | All Agents | Dashboard shall show pending escalations with aging, assigned reviewer, and SLA impact |
| REQ-TL-008 | Automation Effectiveness | Should Have | All Agents | Dashboard shall display automation rate per agent, showing which agents have highest/lowest automation coverage |
| REQ-TL-009 | Reporting & Export | Should Have | All Agents | Manager shall be able to generate and export periodic reports (daily, weekly, monthly) on KYS processing metrics |
| REQ-TL-010 | Alert Configuration | Should Have | All Agents | Manager shall be able to configure alert thresholds for SLA breaches, escalation delays, and system issues |

### 6.3 Dashboard KPIs

| KPI | Target | Data Source |
|-----|--------|-------------|
| Total Open Cases | Real-time visibility | All active cases |
| SLA Compliance Rate | 94%+ | Cases completed within SLA |
| Automation Rate | 65-72% | Automated vs manual steps |
| Average Processing Time | <100 min (MVP) | End-to-end case duration |
| Pending Escalations | <5 at any time | Escalation queue |
| Cases in Agent 5+6 | Monitored (bottleneck) | Agent 5 and 6 queues |

### 6.4 Non-Functional Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-TL-NF-001 | Real-Time Data | Must Have | Dashboard data shall refresh at minimum every 60 seconds |
| REQ-TL-NF-002 | Role-Based Access | Must Have | Dashboard views shall be restricted based on team lead scope (own team only vs. all teams) |
| REQ-TL-NF-003 | Export Formats | Should Have | Reports shall be exportable in PDF and Excel formats |

---

## 7. System Administrator Requirements

### 7.1 Overview
The System Administrator manages the KYS platform configuration, user access, integration health, and system monitoring. They ensure the platform operates reliably and securely.

### 7.2 Functional Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-SA-001 | User Management | Must Have | Admin shall be able to create, modify, and deactivate user accounts with role assignments (Requestor, Analyst, Reviewer, Compliance, Manager) |
| REQ-SA-002 | Role-Based Access Control | Must Have | Admin shall configure RBAC with granular permissions per role (e.g., Compliance Reviewer can only access compliance review functions) |
| REQ-SA-003 | Integration Health Monitoring | Must Have | Admin shall have a dashboard showing health status of all external integrations (Sourcing Hub, CREW, Infogreffe, D&B, Dow Jones, etc.) |
| REQ-SA-004 | Integration Configuration | Should Have | Admin shall be able to configure API endpoints, credentials, and retry policies for external integrations |
| REQ-SA-005 | Confidence Threshold Configuration | Should Have | Admin shall be able to configure confidence thresholds for AI extractions per data type |
| REQ-SA-006 | SLA Configuration | Should Have | Admin shall be able to configure SLA parameters (days, pause rules, escalation thresholds) |
| REQ-SA-007 | Decision Rules Management | Should Have | Admin shall be able to update decision rules (SDD/EDD thresholds, outreach follow-up limits, risk scoring parameters) without code changes |
| REQ-SA-008 | Audit Log Access | Must Have | Admin shall have access to complete system audit logs with search and filter capabilities |
| REQ-SA-009 | System Health Monitoring | Must Have | Admin shall monitor system health including LangGraph state, PostgreSQL, Redis, Kafka, and LangSmith |
| REQ-SA-010 | Error & Failure Management | Must Have | Admin shall be able to view, investigate, and retry failed automated actions (API calls, document processing, screening queries) |
| REQ-SA-011 | Template Management | Should Have | Admin shall manage outreach email templates, report templates, and notification templates |
| REQ-SA-012 | Data Retention Configuration | Should Have | Admin shall configure data retention policies aligned with compliance requirements (e.g., KYS reports valid for 2 years) |

### 7.3 Non-Functional Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-SA-NF-001 | Security Audit | Must Have | All admin actions shall be logged with timestamp, admin identity, and action details |
| REQ-SA-NF-002 | System Uptime | Must Have | Platform shall target 99.5% uptime during business hours |
| REQ-SA-NF-003 | Backup & Recovery | Must Have | System shall support automated daily backups and point-in-time recovery |
| REQ-SA-NF-004 | Environment Separation | Must Have | Admin shall manage separate environments (POC, UAT, Production) with controlled promotion |

---

## 8. Cross-Persona Requirements

### 8.1 Security & Access Control

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-X-001 | Authentication | Must Have | All users shall authenticate via corporate SSO (Single Sign-On) |
| REQ-X-002 | Authorization | Must Have | System shall enforce role-based access control per persona type |
| REQ-X-003 | Data Classification | Must Have | System shall handle supplier data according to SG data classification policies |
| REQ-X-004 | Encryption at Rest | Must Have | All stored data (PostgreSQL, SharePoint, Redis) shall be encrypted at rest |
| REQ-X-005 | Encryption in Transit | Must Have | All data in transit shall be encrypted via TLS 1.2+ |
| REQ-X-006 | Session Management | Must Have | Sessions shall timeout after configurable inactivity period (default: 30 minutes) |

### 8.2 Audit & Compliance

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-X-010 | Complete Audit Trail | Must Have | Every system action, AI decision, human decision, and data access shall be recorded with timestamp, actor, and outcome |
| REQ-X-011 | Audit Trail Immutability | Must Have | Audit trail entries shall be immutable and tamper-evident |
| REQ-X-012 | Regulatory Compliance | Must Have | System shall operate within existing SG Code and governance frameworks |
| REQ-X-013 | Data Provenance | Must Have | All AI-extracted data shall include source attribution and confidence scoring |
| REQ-X-014 | Decision Explainability | Must Have | All AI-assisted decisions shall include explainable reasoning accessible to human reviewers |
| REQ-X-015 | Proof Package Generation | Must Have | System shall generate PDF proof packages for each agent documenting all steps and evidence |

### 8.3 Integration Requirements

| ID | Requirement | Priority | System | Direction |
|----|-------------|----------|--------|-----------|
| REQ-X-020 | Sourcing Hub Integration | Must Have | Sourcing Hub | Read/Write |
| REQ-X-021 | CREW Integration | Must Have | CREW | Read/Write |
| REQ-X-022 | SharePoint Integration | Must Have | SharePoint | Read/Write |
| REQ-X-023 | Outlook Integration | Must Have | Outlook | Read/Write |
| REQ-X-024 | Infogreffe Integration | Must Have | Infogreffe | Read |
| REQ-X-025 | D&B Integration | Must Have | Dun & Bradstreet | Read/Write |
| REQ-X-026 | Ellipro Integration | Should Have | Ellipro | Read |
| REQ-X-027 | Provigis Integration | Should Have | Provigis | Read |
| REQ-X-028 | INPI Integration | Should Have | INPI | Read |
| REQ-X-029 | Dow Jones Integration | Must Have | Dow Jones (PEP, NN, E&S) | Read |
| REQ-X-030 | SRM Integration | Must Have | SRM (Sanctions) | Read |
| REQ-X-031 | Power BI Integration | Should Have | Power BI | Read |
| REQ-X-032 | SRSM Excel Integration | Must Have | SRSM Excel | Read/Write |

### 8.4 Performance Requirements

| ID | Requirement | Priority | Description |
|----|-------------|----------|-------------|
| REQ-X-040 | Concurrent Users | Must Have | System shall support at least 50 concurrent users across all persona types |
| REQ-X-041 | Case Processing Capacity | Must Have | System shall process at least 100 KYS cases per day |
| REQ-X-042 | Chat Response Time | Must Have | AI Assistant chat responses shall be delivered within 5 seconds for conversational queries |
| REQ-X-043 | Agent Processing Time | Should Have | Target processing times per agent shall not exceed: Agent 1 (5 min), Agent 2 (10 min), Agent 3 (10 min), Agent 5 (40 min), Agent 6 (40 min), Agent 7 (10 min) |
| REQ-X-044 | System Availability | Must Have | System shall be available during business hours (Mon-Fri 8:00-18:00 CET) with 99.5% uptime target |
| REQ-X-045 | State Recovery | Must Have | In case of system failure, all case state shall be recoverable from the last checkpoint (PostgreSQL persistence) |

---

## 9. Requirements Traceability Matrix

### 9.1 Requirements by Agent

| Agent | Requestor | KYS Analyst | KYS Reviewer | Compliance Reviewer | Team Lead | Admin |
|-------|-----------|-------------|--------------|---------------------|-----------|-------|
| Agent 1 | REQ-R-001 to 003 | REQ-A-001, 010-013 | - | - | REQ-TL-003, 004 | - |
| Agent 2 | - | REQ-A-020 to 025 | REQ-RV-004, 005 | - | - | - |
| Agent 3 | - | REQ-A-030 to 035 | REQ-RV-005 | - | - | - |
| Agent 4 | REQ-R-005, 010 | REQ-A-040 to 046 | - | - | - | REQ-SA-011 |
| Agent 5 | - | REQ-A-050 to 057 | REQ-RV-003, 004, 005 | - | - | REQ-SA-005 |
| Agent 6 | REQ-R-006, 007 | REQ-A-060 to 066 | - | REQ-CR-001 to 010 | REQ-TL-007 | - |
| Agent 7 | REQ-R-008, 009 | REQ-A-070 to 076 | - | REQ-CR-005, 006, 008 | - | - |
| Cross | REQ-R-004 | REQ-A-003 to 006 | REQ-RV-001, 002, 006 to 008 | - | REQ-TL-001 to 010 | REQ-SA-001 to 012 |

### 9.2 Requirements Priority Summary

| Priority | Count | Percentage |
|----------|-------|------------|
| Must Have | 89 | 74% |
| Should Have | 31 | 26% |
| **Total** | **120** | **100%** |

---

## 10. Acceptance Criteria

### 10.1 POC Acceptance Criteria

| Criteria | Target | Measurement |
|----------|--------|-------------|
| End-to-end case processing via chat | Functional | Complete one KYS case from request to closure via AI Assistant |
| Processing time reduction | <160 min | Measure average case duration |
| Automation rate achieved | 50% | Measure automated vs manual steps |
| Confidence scoring displayed | Functional | All AI extractions show confidence percentages |
| Human-on-exception working | Functional | Escalation to analyst and compliance reviewer demonstrated |
| Audit trail completeness | 100% | All actions and decisions logged and traceable |
| Systems of record maintained | Functional | Sourcing Hub, CREW, and Excel updated correctly |

### 10.2 MVP Acceptance Criteria

| Criteria | Target | Measurement |
|----------|--------|-------------|
| Processing time | <100 min | Average end-to-end duration |
| Automation rate | 65-72% | Automated vs manual steps |
| SLA compliance | 94%+ | Cases completed within SLA |
| Dashboard operational | Functional | Team Lead dashboard with KPIs |
| Multi-user support | 50 concurrent | Load tested |
| Compliance audit ready | Pass | External audit review of audit trails |

---

*Document Version: 3.0*  
*Last Updated: February 2026*  
*Project: KYS-AUTOMATION*  
*Aligned with: Customer Proposal Presentation (Photon Interactive UK Limited)*
