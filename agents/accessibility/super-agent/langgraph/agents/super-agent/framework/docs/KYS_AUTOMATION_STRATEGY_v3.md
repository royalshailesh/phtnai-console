# KYS-AUTOMATION: Know Your Supplier
## Multi-Agent Hierarchical Orchestration Strategy - v3
### Aligned with Customer Proposal & POC Specifications

---

## Executive Summary

This document outlines the strategic approach for automating the KYS (Know Your Supplier) process using a **LangGraph-based Hierarchical Multi-Agent System** delivered through the **PHTN.ai Platform**. The solution centers on a **KYS AI Assistant** - a conversational chat interface that orchestrates a **Super Agent** coordinating **7 specialized Sub-Agents** to automate supplier due diligence and compliance assessment.

**Current State:** Manual process taking ~255 minutes per supplier assessment across 7 agents  
**Target State:** <100 minutes processing time, 65% automation rate, 72% target automation coverage  
**Architecture:** LangGraph Hierarchical Graph with Human-on-Exception Oversight  
**Interface:** Chat-based KYS AI Assistant (POC/MVP) + Future State Dashboard  
**Governance:** Operating fully within existing SG Code, current tools, and governance frameworks

### POC Objective

> Validate how AI and automation can improve efficiency, consistency, and transparency of the existing KYS process, while operating fully within SG Code, current tools, and governance. The focus of the POC & MVP will be a **chat interface** to navigate the KYS process.

### POC Outcomes
- Validated feasibility of AI-enabled KYS within existing SG Code and governance
- Demonstrated reduction in manual effort and processing time for selected KYS agents
- Improved consistency and quality of risk analysis through AI-assisted support
- Confirmed human-on-exception oversight acceptable for compliance
- Clear recommendation for MVP scope and rollout

---

## 1. Current State Overview

### 1.1 Processing Time Breakdown (As-Is)

| Agent | Name | Current Duration | Key Characteristics |
|-------|------|-----------------|---------------------|
| Agent 1 | Work Allocation & Request Tracking | 13 minutes | Multiple channels (CREW, Sourcing Hub), complex request management |
| Agent 2 | Preliminary Checks | 27 minutes | Data point checks, company identification, SDD/EDD decision |
| Agent 3 | Data & Document Collection | 27 minutes | Public & paid source collection, data point analysis, missing info identification |
| Agent 4 | Outreach | 25 minutes | Fully manual, high effort, delays TAT |
| Agent 5 | Document Analysis | 80 minutes | Detailed analysis of procured documents, LR/UBO identification |
| Agent 6 | Screening & Mitigation | 83 minutes | Dependent on DJ, SRM, CSR exclusion, multiple manual actions (search, TRUE/FALSE hit ID, summarization) |
| Agent 7 | Risk Calculation & KYS Completion | 27 minutes | MANUAL activity: client risk calculation, SH/CREW/SRSM updates |
| **Total** | | **255 minutes** | |

**Key observations:**
- Outreach can be triggered by **Agents 2-7** (not just Agent 4)
- For each agent, several **PDF proofs** are created to document steps/information
- Agents 5 and 6 consume 64% of total processing time (163 minutes)
- Agent 7 is entirely manual with no automation

---

## 2. Architecture Overview

### 2.1 KYS AI Assistant Architecture

The solution is structured in three layers:

```
+---------------------------------------------------------------------+
|                        DATA SOURCES (6 Categories)                   |
|  1. Official Company Registries & Public Authorities                 |
|  2. Commercial Business & Financial Data Providers                   |
|  3. Compliance & Adverse Media Sources                               |
|  4. Internal Systems & Contractual Records                           |
|  5. Supplier-Provided & Third-party Documents                        |
|  6. Operational, Decisioning & Model Artifacts                       |
+---------------------------------------------------------------------+
                                    |
                                    v
+---------------------------------------------------------------------+
|                     SUB-AGENTS (7 Agents)                            |
|  Agent 1: Work Allocation & Request Intake                           |
|  Agent 2: Preliminary Checks & Triage                                |
|  Agent 3: Data & Document Collection                                 |
|  Agent 4: Outreach & Evidence Gathering                              |
|  Agent 5: Data & Document Analysis                                   |
|  Agent 6: Screening, Mitigation & Exception Handling                 |
|  Agent 7: Risk Calculation, Reporting & Closure                      |
+---------------------------------------------------------------------+
                                    |
                                    v
+---------------------------------------------------------------------+
|                     SUPER AGENT (4 Capabilities)                     |
|  1. Orchestrate Case Lifecycle                                       |
|  2. Data Ingestion & Evidence Synthesis                               |
|  3. Screening, Scoring & Decisioning                                 |
|  4. Human-in-the-Loop Governance & Auditability                      |
+---------------------------------------------------------------------+
```

### 2.2 Super Agent Capabilities

| Capability | Description | Value |
|-----------|-------------|-------|
| **Orchestrate Case Lifecycle** | Manages end-to-end KYS case flow, routing between agents, handling dependencies and parallel execution | Accelerated Case Throughput - reduce average processing time and meet SLAs consistently |
| **Data Ingestion & Evidence Synthesis** | Collects, correlates, and synthesizes data from internal and external sources into structured evidence | Increased Accuracy & Consistency - fewer false positives and consistent risk scoring across cases |
| **Screening, Scoring & Decisioning** | Executes compliance screenings, calculates risk scores, and provides AI-assisted decision support | Lower Operational Cost & Higher Efficiency - reduce manual hours and cost via automation |
| **Human-in-the-Loop Governance & Auditability** | Manages exception escalation, audit trails, explainability, and controlled human oversight | Stronger Compliance, Traceability & Governance - complete audit trails, explainability, and controlled human oversight |

### 2.3 Data Source Categories

#### Category 1: Official Company Registries & Public Authorities
- National registry extracts
- Official registration numbers and status
- Shareholder / incorporation filings

#### Category 2: Commercial Business & Financial Data Providers
- Dun & Bradstreet / Ellipro records
- Financial metrics
- Business classification codes (NAF / SIC)

#### Category 3: Compliance & Adverse Media Sources
- Sanctions / PEP / watchlists
- Negative news / adverse media articles and excerpts
- Sanction match metadata

#### Category 4: Internal Systems & Contractual Records
- Sourcing Hub / CREW / RCT entries
- Procurement metadata
- Prior KYS reports and SRSM Excel score files

#### Category 5: Supplier-Provided & Third-party Documents
- Uploaded PDFs and images
- Extracted document fields
- Unstructured text

#### Category 6: Operational, Decisioning & Model Artifacts
- DMN / decision tables and trigger rules
- SRSM risk scoring inputs & formulas
- Extraction & OCR logs

### 2.4 LangGraph State Schema

```python
class KYSState(TypedDict):
    # Case Information
    case_id: str                                        # e.g., "KYS-2026-0214"
    supplier_id: str
    supplier_name: str
    supplier_country: str
    supplier_registration_number: str
    request_type: Literal["onboarding", "review"]
    request_source: Literal["CREW", "Sourcing Hub"]
    business_unit: str                                  # e.g., "Romania BU"
    spend_amount: float                                 # e.g., 120000
    spend_currency: str                                 # e.g., "EUR"
    supply_category: str                                # e.g., "laptops"
    
    # Case Classification
    case_type: str                                      # e.g., "Medium-High"
    due_diligence_level: Literal["SDD", "EDD"]
    sla_days: int                                       # e.g., 6
    sla_pause_reason: Optional[str]                     # e.g., "may pause for outreach"
    
    # Agent Tracking
    current_agent: int
    agent_statuses: Dict[int, AgentStatus]
    agent_timestamps: Dict[int, Dict[str, datetime]]
    
    # Collected Data (with confidence scores)
    company_data: CompanyData
    registry_match: RegistryMatch                       # includes confidence %
    legal_representatives: List[LegalRepresentative]    # includes confidence %
    ubos: List[UBO]                                     # includes confidence %
    shareholders: List[Shareholder]                     # includes confidence %
    ownership_chain_complete: bool
    unresolved_ownership_pct: float                     # e.g., 15.0
    documents: List[Document]
    financial_data: FinancialData                       # turnover, dependency ratio
    
    # Screening Results
    screening_results: ScreeningResults
    csr_exclusion_status: Optional[str]
    sanctions_results: List[SanctionResult]
    pep_results: List[PEPResult]
    negative_news_results: List[NegativeNewsResult]
    es_results: List[ESResult]
    
    # Risk Assessment (SRSM)
    srsm_risk_score: Optional[float]
    risk_rating: Literal["Green", "Amber", "Red", "Critical"]
    risk_key_factors: List[str]
    
    # Human Interaction
    assigned_analyst: Optional[str]                     # e.g., "Luca"
    compliance_reviewer: Optional[str]                  # e.g., "Sofia"
    human_decisions: List[HumanDecision]
    escalation_rules: List[EscalationRule]
    pending_human_action: Optional[str]
    
    # Outreach State
    outreach_active: bool
    outreach_requests: List[OutreachRequest]
    follow_up_count: int
    follow_up_max: int                                  # default 4
    follow_up_interval_days: int                        # default 7
    
    # Process Control
    requires_outreach: bool
    outreach_reasons: List[str]
    human_escalation_required: bool
    escalation_reasons: List[str]
    kys_report_valid_years: int                         # e.g., 2
    
    # Audit Trail
    audit_log: List[AuditEntry]
    conversation_history: List[ChatMessage]             # chat interface messages
    actions_performed: List[ActionRecord]               # automated actions log
    data_sources_accessed: List[DataSourceAccess]       # provenance tracking
```

---

## 3. Agent Specifications with AI Enablers

### 3.1 Agent 1: Work Allocation & Request Intake

**Current Duration:** 13 minutes  
**AI Enabler:** AI (routing + task assignment, workload balancing based on complexity/SLA)

**Capabilities:**
- Receive KYS requests from CREW or Sourcing Hub via chat interface
- Create case and triage for risk level
- Set case type, due diligence level, and SLA
- Route to appropriate analyst based on workload and expertise
- Consolidate request stock to SharePoint

**Tool Integrations:**

| Sub-Task | Read From | Write To |
|----------|-----------|----------|
| Work Allocation | Sourcing Hub, CREW | SharePoint, Excel |

**Chat Interface Actions:**
1. Action: Created case and triaged for risk. Data Source: Sourcing Hub (Case creation, request tracking)
2. Action: Set case type, due diligence level, and SLA. Data Source: Sourcing Hub (Case classification, SLA)

**Automation Level:** AI - Full automation with human oversight on assignment

---

### 3.2 Agent 2: Preliminary Checks & Triage

**Current Duration:** 27 minutes  
**AI Enablers:** AI/ML + GenAI, RPA + AI

**Sub-Tasks:**

| Sub-Task | AI Enabler | Description |
|----------|------------|-------------|
| Company Identification Checks | AI/ML + GenAI | Perform entity resolution; GenAI interprets inconsistent supplier documentation |
| Mandatory Checks (BU/SU, Amount, TPIGN) | RPA + AI | Rules engine + deterministic automation; AI helps with edge-case interpretation |
| Check for Previous KYS | AI | Validates relevance based on country risk + expiry |
| Decision for SDD vs EDD | AI | Structured risk classification best handled with AI decision models |

**Tool Integrations:**

| Sub-Task | Read From | Write To |
|----------|-----------|----------|
| Company ID Checks | Sourcing Hub | Infogreffe |
| Mandatory Checks | Sourcing Hub | Infogreffe |
| Check Previous KYS | Sourcing Hub | Sourcing Hub |
| SDD vs EDD Decision | Sourcing Hub | Classification + Audit Trail |

**Chat Interface Actions:**
1. Action: Verified identity, checked for duplicates in system. Data Source: Infogreffe, Romanian Company Register, Sourcing Hub
2. Action: Verified company data and missing RCT. Ready for document collection. Data Source: Romanian Business Registry, Sourcing Hub

**Decision Logic:**
```
IF AOP < 200K EUR  -> SDD
IF AOP >= 200K EUR -> EDD
IF High/TPIGN      -> EDD
IF PEP identified  -> EDD
```

**Automation Level:** High (AI resolves entity matching; inconsistencies flagged for human review)

---

### 3.3 Agent 3: Data & Document Collection

**Current Duration:** 27 minutes  
**AI Enablers:** Deterministic, GenAI + AI

**Sub-Tasks:**

| Sub-Task | AI Enabler | Description |
|----------|------------|-------------|
| Proof of Existence Collection | Deterministic | Deterministic retrieval from known sources |
| Regulation Proof / Listing / Ethical Framework | GenAI + AI | Read/summarize unstructured regulatory content; AI flags risk signals |
| FR vs Non-FR Supplier Workflow Routing | AI | Chooses workflow path; executes country-specific steps |

**Tool Integrations:**

| Sub-Task | Read From | Write To |
|----------|-----------|----------|
| Proof of Existence | Infogreffe, D&B | (Collected documents) |
| Regulation Proof | External Regulatory Sites, Stock Exchange Sites | Structured Findings into Risk File |
| FR vs Non-FR Routing | Sourcing Hub, INPI, D&B | D&B |

**Chat Interface Actions:**
1. Action: Collected and extracted data from public sources. Data Source: Infogreffe, Public Procurement Listings, Sourcing Hub

**Automation Level:** High for French suppliers (deterministic), Medium for Non-French (AI-guided)

---

### 3.4 Agent 4: Outreach & Evidence Gathering

**Current Duration:** 25 minutes  
**AI Enabler:** GenAI + RPA

**Sub-Tasks:**

| Sub-Task | AI Enabler | Description |
|----------|------------|-------------|
| Outreach for Missing Data | GenAI + RPA | Triggers workflows + reminders; GenAI interprets supplier responses/documents |

**Tool Integrations:**

| Sub-Task | Read From | Write To |
|----------|-----------|----------|
| Outreach | Sourcing Hub, Outlook | CREW Status Updates, External (Supplier Email Responses) |

**Trigger Points:** Outreach can be triggered from **any agent (2-7)** when:
- Missing mandatory data points
- Data inconsistencies between sources
- Incomplete supplier responses
- Missing documentation

**Chat Interface Actions:**
1. Action: Sent outreach, scheduled follow-ups, and started data extraction. Data Source: Outlook/Mail, CREW (email tracking)

**Follow-up Sequence:**
- Interval: Every 7 days
- Maximum: 4 follow-ups
- If no active contract after max follow-ups: Cancel KYS, notify requester
- If active contract: Send final follow-up

**Automation Level:** High (GenAI generates communications, RPA manages scheduling)

---

### 3.5 Agent 5: Data & Document Analysis

**Current Duration:** 80 minutes (highest effort agent)  
**AI Enablers:** GenAI, AI

**Sub-Tasks:**

| Sub-Task | AI Enabler | Description |
|----------|------------|-------------|
| Company Data & Document Analysis | GenAI | Understanding PDFs, incorporation docs, registry evidence |
| Legal Representative Identification | AI | Relationship mapping and recursion (if LR is entity, repeat until individuals found) |
| Turnover & Dependency Checks | AI | Highlights abnormal dependency risk patterns |
| UBO Identification (EDD) | AI + GenAI | Extracts owners from documents, validates against trusted registries |

**Tool Integrations:**

| Sub-Task | Read From | Write To |
|----------|-----------|----------|
| Company Data Analysis | Power BI | (Analysis output) |
| Legal Representative ID | External (Ellipro, Registries) | Ownership Tree into Case File |
| Turnover & Dependency | Provigis | Risk Metrics |
| UBO Identification | D&B | UBO Results into Risk File |

**Chat Interface Actions (with confidence scores):**
- Registry Match: Found "Global Tech Solutions SRL" (Reg No: RO-2026-579) - **92% match**
- Company Statute PDF (Shareholder list, OCR confidence **78%**)
- Legal Representative: Ion Popescu - **86% confidence**
- Shareholder Table: Aquila Holdings Ltd. 55% - **72% confidence**
- Turnover: EUR 1,050,000 - **88% confidence**

**Automation Level:** Medium-High (GenAI handles document parsing; complex ownership structures may require human review)

---

### 3.6 Agent 6: Screening, Mitigation & Exception Handling

**Current Duration:** 83 minutes (second highest effort agent)  
**AI Enablers:** AI + GenAI

**Sub-Tasks:**

| Sub-Task | AI Enabler | Description |
|----------|------------|-------------|
| Screening (Sanctions, CSR, PEP, NN) | AI + GenAI | Matches sanctions/PEP; GenAI reads and summarizes adverse media articles |
| Negative News & E&S Materiality Decisions | AI + GenAI | Applies thresholds; provides reasoning narrative for compliance review |

**Tool Integrations:**

| Sub-Task | Read From | Write To |
|----------|-----------|----------|
| Screening | Dow Jones, CSR Exclusion Lists | Screening Summary Report |
| NN & E&S Screening | Screening Outputs, SG Materiality Rules | Escalation Workflow to Compliance |

**Screening Components:**

| Component | Tool | Entities Screened | Trigger |
|-----------|------|-------------------|---------|
| CSR Exclusion | Internal CSR List | Entity | Always |
| Sanctions | SRM | Entity, LRs, UBOs | Always |
| PEP | Dow Jones | LRs, UBOs | EDD only |
| Negative News | Dow Jones NN | Entity, LRs, UBOs | High/TPIGN, PEP identified, prior NN |
| E&S | Dow Jones E&S | Entity | Always |

**Chat Interface Actions:**
1. Action: Performed screening and flagged unresolved ownership. Data Source: Dow Jones, SRM Screening, Internal CSR, Exclusion Lists
- Screening Results example:
  - Ion Popescu (Legal Rep): No sanctions or PEP match, minor negative news from 2017 (not material)
  - Aquila Holdings Ltd. (55%): Negative news from 2019 (non-bribery related)
  - Unresolved 15% Ownership: High priority to resolve

**Human-on-Exception Points:**
- Sanctions hit requiring compliance review
- Materiality decisions for negative news
- Unresolved ownership chains
- CSR exclusion override decisions

**Automation Level:** Medium (AI automates search/match; human review required for exception handling and materiality decisions)

---

### 3.7 Agent 7: Risk Calculation, Reporting & Closure

**Current Duration:** 27 minutes (currently 100% MANUAL)  
**AI Enablers:** AI, RPA

**Sub-Tasks:**

| Sub-Task | AI Enabler | Description |
|----------|------------|-------------|
| Risk Calculation & SRSM Completion | AI | Fills SRSM + uploads; ensures scoring consistency + anomaly detection |
| Supplier Profile Update + Notifications | RPA | Workflow completion + system updates are deterministic automation |

**Tool Integrations:**

| Sub-Task | Read From | Write To |
|----------|-----------|----------|
| Risk Calculation | Sourcing Hub | SRSM Excel, Sourcing Hub Risk Rating |
| Profile Update + Notifications | Sourcing Hub, Outlook | (Notifications sent) |

**Chat Interface Actions:**
1. Action: Calculated final risk score and prepared report. Data Source: Sourcing Hub, CREW
   - Risk Score Calculation (SRSM): Final Rating: **Green (acceptable)**
   - Key Factors: Resolved UBOs, no material risk from media, dependency ratio 11.4%
2. Sofia (Compliance Reviewer): Reviewing. UBO declaration is valid. Media hit on Aquila Holdings is not material. **Approved.**
3. Action: Final report signed off, uploaded, and marked valid for **2 years**. Data Source: Sourcing Hub, SharePoint

**Automation Level:** High (AI fills SRSM and detects anomalies; RPA handles system updates; compliance sign-off is human)

---

## 4. Human-on-Exception Model

### 4.1 Design Principle

The system introduces **human-on-exception** review points aligned with compliance expectations. The AI assistant handles routine processing autonomously while escalating to human reviewers for:

- Complex mitigation decisions
- Sanctions hit escalation
- Materiality assessment for negative news
- Unresolved ownership structures
- CSR exclusion override decisions

### 4.2 Human Actors

| Role | Name (Example) | Responsibilities |
|------|---------------|------------------|
| KYS Analyst | Emma | Initiates KYS requests, reviews AI outputs, makes routine decisions |
| KYS Reviewer | Luca | Validates complex findings, resolves ownership gaps, reviews escalated cases |
| Compliance Reviewer | Sofia | Signs off on screening results, approves risk reports, validates materiality decisions |

### 4.3 Escalation Flow

```
AI Assistant performs automated checks
        |
        +-- Routine result --> Continue processing
        |
        +-- Exception detected --> Assign to KYS Reviewer (e.g., Luca)
        |       |
        |       +-- Reviewer resolves --> Resume AI processing
        |
        +-- Compliance-critical --> Escalate to Compliance Reviewer (e.g., Sofia)
                |
                +-- Reviewer approves/rejects --> Final disposition
```

---

## 5. User Experience

### 5.1 POC/MVP: KYS AI Assistant (Chat Interface)

The POC/MVP delivers a **conversational chat interface** (KYS AI Assistant) that:

- Accepts natural language KYS requests (e.g., "I'd like to open a KYS for Global Tech Solutions SRL")
- Provides step-by-step progress through all 7 agents
- Shows confidence scores for extracted data
- Requests human decisions only when needed (human-on-exception)
- Supports multi-actor conversations (analyst, reviewer, compliance)
- Maintains full audit trail of all actions and decisions

**Example Conversation Flow:**
```
User: "Hi, I'd like to open a KYS for Global Tech Solutions SRL. 
       They will supply laptops to our Romania BU. 
       The spend is EUR 120,000. Can you start?"

KYS AI: "I've created Case KYS-2026-0214 for Global Tech Solutions SRL 
         in Sourcing Hub. I'll now run triage to determine case type, 
         SLA, and routing.
         
         Result:
         - KYS Case Type: Medium-High
         - Due Diligence Level: EDD
         - SLA: 6 days (may pause for outreach)
         
         Would you like me to proceed with Identity Verification 
         and document collection?"
```

### 5.2 Future State: KYS Operations Dashboard

The future state vision includes a full **web-based dashboard** with:

**Navigation (Sidebar):**
- Dashboard (overview)
- Cases / Inbox
- Create Request
- Outreach Queue
- Compliance / Escalations
- Reports
- Admin
- Help

**Dashboard KPIs:**
- Total open cases (target: real-time visibility)
- SLA compliance rate (target: 94%+)
- Automation rate (target: 72%+)
- Average processing time (target: <160 min interim, <100 min final)

**Features:**
- Applications in Progress by agent (bar chart)
- Backlog Trend (line chart)
- Notifications & Alerts (SLA breach, compliance escalation, integration failures)
- My Workload panel (analyst view)
- Team Snapshot (manager view)
- Quick Links: Create KYS, Upload SRSM, Templates, Knowledge Base
- Integrated KYS AI Assistant chat widget

---

## 6. LangGraph Implementation Pattern

### 6.1 Main Graph Structure

```python
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver

# Define the main KYS graph
kys_graph = StateGraph(KYSState)

# Add nodes for each agent
kys_graph.add_node("agent_1_work_allocation", work_allocation_agent)
kys_graph.add_node("agent_2_preliminary_checks", preliminary_checks_agent)
kys_graph.add_node("agent_3_data_collection", data_collection_agent)
kys_graph.add_node("agent_4_outreach", outreach_agent)
kys_graph.add_node("agent_5_document_analysis", document_analysis_agent)
kys_graph.add_node("agent_6_screening", screening_agent)
kys_graph.add_node("agent_7_risk_calculation", risk_calculation_agent)
kys_graph.add_node("human_review", human_review_node)
kys_graph.add_node("compliance_review", compliance_review_node)
kys_graph.add_node("stop_kys", stop_kys_node)

# Define edges with conditional routing
kys_graph.add_edge("agent_1_work_allocation", "agent_2_preliminary_checks")

kys_graph.add_conditional_edges(
    "agent_2_preliminary_checks",
    route_after_preliminary,
    {
        "continue": "agent_3_data_collection",
        "outreach": "agent_4_outreach",
        "stop": "stop_kys",
        "human_review": "human_review"
    }
)

kys_graph.add_conditional_edges(
    "agent_3_data_collection",
    route_after_collection,
    {
        "analysis": "agent_5_document_analysis",
        "outreach": "agent_4_outreach"
    }
)

kys_graph.add_conditional_edges(
    "agent_4_outreach",
    route_after_outreach,
    {
        "resume_collection": "agent_3_data_collection",
        "resume_analysis": "agent_5_document_analysis",
        "resume_screening": "agent_6_screening",
        "cancel": "stop_kys"
    }
)

kys_graph.add_conditional_edges(
    "agent_5_document_analysis",
    route_after_analysis,
    {
        "screening": "agent_6_screening",
        "outreach": "agent_4_outreach",
        "human_review": "human_review"
    }
)

kys_graph.add_conditional_edges(
    "agent_6_screening",
    route_after_screening,
    {
        "risk_calc": "agent_7_risk_calculation",
        "outreach": "agent_4_outreach",
        "compliance_review": "compliance_review",
        "stop": "stop_kys"
    }
)

kys_graph.add_conditional_edges(
    "agent_7_risk_calculation",
    route_after_risk_calc,
    {
        "complete": END,
        "compliance_review": "compliance_review",
        "outreach": "agent_4_outreach"
    }
)

kys_graph.add_conditional_edges(
    "human_review",
    route_after_human_review,
    {
        "resume_agent_2": "agent_2_preliminary_checks",
        "resume_agent_3": "agent_3_data_collection",
        "resume_agent_5": "agent_5_document_analysis",
        "resume_agent_6": "agent_6_screening",
        "stop": "stop_kys"
    }
)

kys_graph.add_conditional_edges(
    "compliance_review",
    route_after_compliance,
    {
        "approved": "agent_7_risk_calculation",
        "rejected": "stop_kys",
        "resume_screening": "agent_6_screening"
    }
)

kys_graph.add_edge("stop_kys", END)

# Set entry point
kys_graph.set_entry_point("agent_1_work_allocation")

# Add persistence for state management (PostgreSQL for production)
checkpointer = PostgresSaver.from_conn_string(DATABASE_URL)
app = kys_graph.compile(
    checkpointer=checkpointer,
    interrupt_before=["human_review", "compliance_review"]  # Human-on-exception breakpoints
)
```

### 6.2 Sub-Agent Pattern (Agent 2 Example)

```python
from langgraph.graph import StateGraph

def create_agent_2_subgraph():
    """Preliminary Checks Subgraph with AI/ML + GenAI enablers"""
    
    subgraph = StateGraph(PreliminaryChecksState)
    
    # Add nodes with AI enabler annotations
    subgraph.add_node("company_id_check", company_id_check_aiml_genai)     # AI/ML + GenAI
    subgraph.add_node("mandatory_checks", mandatory_checks_rpa_ai)          # RPA + AI
    subgraph.add_node("check_previous_kys", check_previous_kys_ai)          # AI
    subgraph.add_node("determine_dd_level", determine_dd_level_ai)          # AI
    
    # Define flow with conditional routing
    subgraph.add_edge("company_id_check", "mandatory_checks")
    
    subgraph.add_conditional_edges(
        "mandatory_checks",
        lambda state: "continue" if state["company_active"] else "stop",
        {
            "continue": "check_previous_kys",
            "stop": END
        }
    )
    
    subgraph.add_edge("check_previous_kys", "determine_dd_level")
    
    subgraph.set_entry_point("company_id_check")
    subgraph.set_finish_point("determine_dd_level")
    
    return subgraph.compile()
```

---

## 7. Key Success Metrics

| Metric | Current | POC Target | MVP Target | Measurement |
|--------|---------|------------|------------|-------------|
| Processing Time | 255 min | <160 min | <100 min | End-to-end duration |
| Automation Rate | 0% | 50% | 65-72% | Automated vs manual steps |
| SLA Compliance | Baseline | 85% | 94%+ | Cases completed within SLA |
| Error Rate | N/A | <5% | <3% | Failed automations requiring manual intervention |
| Analyst Capacity | Baseline | +25% | +40% | Requests processed per analyst |
| Compliance Accuracy | Manual | 99% | 99.5% | Screening hit detection rate |
| False Positive Reduction | Baseline | 20% | 40% | Reduction in manual false positive review |

---

## 8. POC Scope & Activities

### 8.1 In-Scope Activities
- Establish baseline understanding of current KYS process across selected agents
- Define As-Is vs To-Be for high effort KYS activities using existing process maps
- Focus on automation of priority agents:
  - Work allocation and request tracking (Agent 1)
  - Preliminary checks and duplication validation (Agent 2)
  - Data and document collection (Agent 3)
  - Screening and risk analysis support (Agent 6)
  - Risk calculation and KYS completion (Agent 7)
- Apply AI to support analysts in:
  - Interpreting unstructured supplier documents
  - Correlating internal and external data sources
  - Drafting risk diagnostics aligned to existing scoring logic
- Introduce human-on-exception review points aligned with compliance expectations
- Maintain Sourcing Hub, CREW, and Excel as **systems of record**
- Measure impact on processing time, analyst effort, and automation coverage
- Review outcomes with business and compliance stakeholders

### 8.2 Systems of Record (Maintained)
| System | Role |
|--------|------|
| Sourcing Hub | Supplier profiles, case management, risk ratings |
| CREW | Case tracking, status management, compliance workflows |
| Excel (SRSM) | Risk scoring model, calculations, templates |
| SharePoint | Document storage, proof packages, request stock |
| Outlook | Outreach communications, notifications |

---

## 9. Risk Mitigation

### 9.1 Technical Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| External API failures | High | Retry logic, fallback providers, circuit breakers |
| Data inconsistency across sources | Medium | Multi-source validation, confidence scoring, human review triggers |
| LLM hallucination in document extraction | High | Fact-grounding, confidence thresholds (shown to user), verification steps |
| State corruption | High | PostgreSQL checkpointing, transaction logging, rollback capability |
| OCR quality for scanned documents | Medium | Confidence scoring, human review for low-confidence extractions |

### 9.2 Operational Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Compliance miss | Critical | Conservative thresholds, mandatory human review for high-risk, audit trails |
| Process changes during POC | Medium | Modular architecture, easy reconfiguration |
| Staff adoption | Medium | Chat-first UX, gradual rollout, augmentation messaging |
| SLA breaches during transition | Medium | Parallel processing (human + AI), phased agent activation |

---

## 10. Technology Stack

```
+----------------------------------------------------------------------+
|                    PHTN.ai Platform                                    |
+----------------------------------------------------------------------+
|  Agent Orchestration: LangGraph (hierarchical state management)       |
|  Tool Framework:      LangChain (tool integration and LLM chains)     |
|  Observability:       LangSmith (tracing, debugging, evaluation)      |
|  State Persistence:   PostgreSQL (case state, audit logs)             |
|  Caching:             Redis (session cache, rate limiting)            |
|  Event Streaming:     Kafka (async operations, notifications)         |
+----------------------------------------------------------------------+

+----------------------------------------------------------------------+
|                    AI / ML Components                                  |
+----------------------------------------------------------------------+
|  GenAI (LLM):    Document analysis, hit summarization, outreach       |
|                  generation, regulatory content interpretation         |
|  AI/ML:          Entity resolution, risk classification, anomaly      |
|                  detection, false positive filtering, NER              |
|  RPA:            Deterministic automation, system updates,            |
|                  workflow triggers, notification dispatch              |
|  OCR:            Document text extraction with confidence scoring      |
|  DMN:            Decision tables for SDD/EDD, risk rules              |
|  Note: LLMs consumed via hyperscaler services (selection outside      |
|        POC scope). Hyperscaler/LLM costs not included in POC.         |
+----------------------------------------------------------------------+

+----------------------------------------------------------------------+
|                    External Integrations                               |
+----------------------------------------------------------------------+
|  Internal:    CREW, Sourcing Hub, SharePoint, Outlook, Power BI       |
|  Registry:    Infogreffe, Ellipro, Provigis, INPI                     |
|  Data:        Dun & Bradstreet (D&B)                                  |
|  Compliance:  Dow Jones (PEP, NN, E&S), SRM (Sanctions)              |
|  Risk:        SRSM Excel, CSR Exclusion Lists                        |
+----------------------------------------------------------------------+
```

---

## 11. Assumptions & Constraints

### 11.1 Assumptions
- Societe Generale will provide access to all relevant integration points (Platforms: CREW, Sourcing Hub, SharePoint & associated APIs)
- Societe Generale will provide timely access to all required digital assets for use within the POC environment
- Large Language Models will be consumed via hyperscaler services, with LLM selection and usage managed outside the POC scope
- Hyperscaler infrastructure costs and LLM consumption costs are not included as part of the POC services
- The POC services scope includes KYS use case definition, workflow design, agent configuration, and analysis required to operationalize the KYS use case
- Photon will collaborate with Societe Generale stakeholders to align on workflows, inputs, and success criteria, and requires timely participation for reviews and feedback

### 11.2 Constraints
- PHTN.ai platform usage follows a subscription-based licensing model, applicable once the POC environment is activated
- Platform licensing costs are separate from services and may scale post-POC based on agent configuration and adoption
- Solution must operate fully within existing SG Code, current tools, and governance
- Sourcing Hub, CREW, and Excel remain as systems of record throughout

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| KYS | Know Your Supplier - Compliance assessment process |
| SDD | Simplified Due Diligence (AOP < 200K EUR) |
| EDD | Enhanced Due Diligence (AOP >= 200K EUR or high risk) |
| AOP | Amount of Purchase |
| LR | Legal Representative |
| UBO | Ultimate Beneficial Owner |
| PEP | Politically Exposed Person |
| NN | Negative News |
| E&S | Environmental and Social |
| SRSM | Supplier Risk Scoring Model |
| CREW | Case management system |
| SH | Sourcing Hub |
| RCT | Regulatory Compliance Tracking |
| TPIGN | Third Party Integrity/Governance/Negative |
| NAF | Nomenclature d'Activites Francaise (French activity code) |
| SIC | Standard Industrial Classification |
| INPI | Institut National de la Propriete Industrielle |
| D&B | Dun & Bradstreet |
| SRM | Supplier Risk Management (Sanctions screening tool) |
| CSR | Corporate Social Responsibility |
| DMN | Decision Model and Notation |
| OCR | Optical Character Recognition |
| RPA | Robotic Process Automation |
| GenAI | Generative AI (Large Language Models) |
| PHTN.ai | Photon Interactive AI Platform |
| SLA | Service Level Agreement |
| TAT | Turn Around Time |
| BU/SU | Business Unit / Service Unit |

## Appendix B: AI Enabler Technology Matrix

| AI Enabler | Technology | Use Cases |
|------------|-----------|-----------|
| AI | Machine Learning models, classification, entity resolution | Risk classification, entity matching, anomaly detection, workflow routing |
| GenAI | Large Language Models (GPT-4/Claude) | Document parsing, summarization, outreach generation, regulatory interpretation |
| AI/ML + GenAI | Combined ML + LLM | Entity resolution with inconsistent documents, complex data extraction |
| RPA + AI | Deterministic + ML | Rules engine automation, deterministic checks with edge-case handling |
| RPA | Robotic Process Automation | System updates, notifications, workflow triggers, file operations |
| Deterministic | Rule-based logic | Known source retrieval, standard data collection paths |

---

*Document Version: 3.0*  
*Last Updated: February 2026*  
*Project: KYS-AUTOMATION*  
*Aligned with: Customer Proposal Presentation (Photon Interactive UK Limited)*
