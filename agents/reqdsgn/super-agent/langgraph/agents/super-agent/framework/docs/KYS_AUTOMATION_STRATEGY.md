# KYS-AUTOMATION: Know Your Supplier
## Multi-Agent Hierarchical Orchestration Strategy

---

## Executive Summary

This document outlines the strategic approach for automating the KYS (Know Your Supplier) process using a **LangGraph-based Hierarchical Multi-Agent System**. The architecture employs a **Super Agent (Orchestrator)** that coordinates specialized **Sub-Agents** mapped to each of the 7 KYS process streams.

**Current State:** Manual process taking ~255 minutes per supplier assessment  
**Target State:** 65% automation rate with AI-driven orchestration  
**Architecture:** LangGraph Hierarchical Graph with State Management

---

## 1. Architecture Overview

### 1.1 Hierarchical Agent Structure

```
┌─────────────────────────────────────────────────────────────────┐
│                    KYS SUPER AGENT (Orchestrator)               │
│  - State Management    - Stream Routing    - Decision Engine   │
│  - Error Recovery      - Human Escalation  - Audit Logging     │
└─────────────────────────────────────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        │                       │                       │
        ▼                       ▼                       ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│  Stream 1     │   │  Stream 2     │   │  Stream 3     │
│  Work         │   │  Preliminary  │   │  Data & Doc   │
│  Allocation   │   │  Checks       │   │  Collection   │
│  Agent        │   │  Agent        │   │  Agent        │
└───────────────┘   └───────────────┘   └───────────────┘
        │                       │                       │
        ▼                       ▼                       ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│  Stream 4     │   │  Stream 5     │   │  Stream 6     │
│  Outreach     │   │  Document     │   │  Screening &  │
│  Agent        │   │  Analysis     │   │  Mitigation   │
│               │   │  Agent        │   │  Agent        │
└───────────────┘   └───────────────┘   └───────────────┘
                            │
                            ▼
                ┌───────────────────┐
                │  Stream 7         │
                │  Risk Calculation │
                │  & Completion     │
                │  Agent            │
                └───────────────────┘
```

### 1.2 LangGraph State Schema

```python
class KYSState(TypedDict):
    # Request Information
    request_id: str
    supplier_id: str
    supplier_name: str
    supplier_country: str
    request_type: Literal["onboarding", "review"]
    request_source: Literal["CREW", "Sourcing Hub"]
    
    # Due Diligence Level
    due_diligence_type: Literal["SDD", "EDD"]  # Standard/Enhanced
    aop_amount: float  # Amount of Purchase
    
    # Stream States
    current_stream: int
    stream_statuses: Dict[int, StreamStatus]
    
    # Data Collected
    company_data: CompanyData
    legal_representatives: List[LegalRepresentative]
    ubos: List[UBO]  # Ultimate Beneficial Owners
    documents: List[Document]
    screening_results: ScreeningResults
    
    # Risk Assessment
    risk_score: float
    risk_level: Literal["Low", "Medium", "High", "Critical"]
    
    # Process Control
    requires_outreach: bool
    outreach_reasons: List[str]
    human_escalation_required: bool
    escalation_reasons: List[str]
    
    # Audit Trail
    audit_log: List[AuditEntry]
    timestamps: Dict[str, datetime]
```

---

## 2. Sub-Agent Specifications

### 2.1 Stream 1: Work Allocation Agent

**Purpose:** Automated request intake and analyst assignment

**Capabilities:**
- Monitor CREW and Sourcing Hub for new requests
- Extract periodic reviews from SH (Yearly/Monthly)
- Consolidate request stock
- Auto-assign based on analyst workload and expertise
- Handle request reallocation

**Tools:**
- `crew_monitor`: Poll CREW for new requests
- `sourcing_hub_api`: Interface with Sourcing Hub
- `sharepoint_upload`: Upload consolidated request stock
- `analyst_matcher`: ML-based assignment algorithm

**Automation Level:** 100% (No manual steps)

---

### 2.2 Stream 2: Preliminary Checks Agent

**Purpose:** Validate supplier identity and determine due diligence level

**Sub-Components:**

#### 2.2.1 Onboarding Request Handler
```
Input: New supplier request
Steps:
1. Extract company identification data from SH/CREW
2. Query Registry for company validation
3. Compare SH/CREW data with Registry data
   - If match → Check company status
   - If mismatch → Trigger Outreach Stream
4. Verify company status (Active/Inactive/Liquidated)
   - Inactive/Liquidated → STOP KYS
   - Active → Continue
5. Perform duplication checks
   - Duplicate found → STOP KYS
   - No duplicate → Proceed to Stream 3
6. Determine SDD vs EDD based on:
   - AOP < 200K EUR → SDD
   - AOP >= 200K EUR → EDD
   - High/TPIGN Request → EDD
   - PEP Identified → EDD
```

#### 2.2.2 Review Request Handler
```
Input: Existing supplier review
Steps:
1. Check for active contract in SH
   - No active contract → STOP KYS
   - Active contract → Continue
2. Retrieve previous KYS data
3. Validate current company information
4. Apply same decision tree as onboarding
```

**Tools:**
- `registry_lookup`: Query Infogreffe/Ellipro/D&B
- `data_comparator`: Compare multi-source data
- `duplication_checker`: Check for existing KYS records

**Automation Level:** High (Inconsistency identification requires human review)

---

### 2.3 Stream 3: Data & Document Collection Agent

**Purpose:** Gather all required documents and data from multiple sources

**Sub-Components:**

#### 2.3.1 French Supplier Handler (SDD Path)
```
Tools: Infogreffe, Ellipro, Provigis
Steps:
1. Download National Registry (Infogreffe)
2. Access additional sources (Ellipro/Provigis)
3. Query Power BI for financial data
4. If financial activity → Check Regulator website
5. Verify Stock Exchange status
6. Proceed to Stream 5
```

#### 2.3.2 French Supplier Handler (EDD Path)
```
Additional Steps:
1. All SDD steps +
2. UBO Collection from INPI
3. Deep ownership structure analysis
```

#### 2.3.3 Non-French Supplier Handler
```
Tools: D&B, External Sources, CRIO Matrix
Steps:
1. Identify source from CRIO Matrix (Excel)
2. If available paid source → Request via DDU Team (SharePoint)
3. If free source → Manual download from website
4. Query Power BI for spend data
5. If financial activity → Check Regulator
6. Check Stock Exchange status
7. For EDD: Collect UBO from D&B/External
```

**Tools:**
- `infogreffe_api`: French registry queries
- `ellipro_api`: European company data
- `provigis_api`: Document verification
- `dnb_api`: D&B company information
- `inpi_api`: UBO registry (French)
- `power_bi_connector`: Financial data queries
- `stock_exchange_checker`: Listing verification

**Automation Level:** High for French suppliers, Manual for non-French (to be addressed in Phase 2)

---

### 2.4 Stream 4: Outreach Agent

**Purpose:** Handle missing information and data inconsistencies

**Trigger Conditions:**
- Missing mandatory data points
- Inconsistencies between data sources
- Incomplete response from initial collection

**Workflow:**
```
1. Identify all outreach reasons
2. Generate outreach request (CREW/Mail)
3. Monitor for response
   - Complete response → Resume from Stream 3
   - Incomplete response → Continue outreach
   - No response → Initiate follow-up sequence
4. Follow-up sequence (7-day intervals):
   - Follow-up 1 → Follow-up 2 → Follow-up 3
   - Check contract status in SH
   - If no active contract → Cancel request & notify requester
   - If active contract → Follow-up 4
5. Max 4 follow-ups before escalation
```

**Tools:**
- `outreach_generator`: Create outreach communications
- `email_sender`: Send via Outlook
- `crew_updater`: Update CREW status
- `response_monitor`: Track incoming responses
- `scheduler`: Manage follow-up timing

**Automation Level:** High (Automated notifications, manual complex cases)

---

### 2.5 Stream 5: Document Analysis Agent

**Purpose:** Detailed analysis of collected documents to extract KYS data points

**Sub-Components:**

#### 2.5.1 French Supplier Analysis (SDD)
```
Steps:
1. Detailed analysis of data points (Infogreffe/Ellipro)
2. Identify Activity Risk using NAF Codes
3. Calculate Dependency Rate = Spend / Turnover
4. Analyze Legal Form (Check SOP)
5. Identify Legal Representatives (LRs)
   - If LR is entity → Repeat step 5 until individuals found
6. Proceed to Stream 6
```

#### 2.5.2 French Supplier Analysis (EDD)
```
Additional Steps:
1. All SDD steps +
2. Check Parent Entity detention (>50% ownership)
   - If parent with >50% → Check Parent Listing Status
   - If Parent Listed → Proceed to Stream 6
   - If Parent Not Listed → Analyze UBO from INPI
3. UBO identification and documentation
```

#### 2.5.3 Non-French Supplier Analysis
```
Similar to French but using:
- Registry/Documents/D&B for data points
- D&B/External sources for UBO collection
- Different regulatory frameworks
```

**Tools:**
- `document_parser`: Extract structured data from PDFs
- `naf_code_analyzer`: Classify activity risk
- `dependency_calculator`: Compute financial ratios
- `legal_form_analyzer`: SOP compliance checking
- `lr_identifier`: Extract legal representatives
- `ubo_analyzer`: UBO identification and verification
- `ownership_tracer`: Trace ownership chains

**Automation Level:** Medium (80 minutes → target 20 minutes with AI)

---

### 2.6 Stream 6: Screening & Mitigation Agent

**Purpose:** Conduct compliance screenings and manage findings

**Screening Components:**

#### 2.6.1 CSR Exclusion Check
```
Tool: Excel/SRM
Duration: 7 minutes
Check if supplier is on CSR exclusion list
- If excluded → STOP KYS (with requester decision)
```

#### 2.6.2 Sanctions Screening
```
Tool: SRM
Duration: 22 minutes
Steps:
1. Screen entity for sanctions
2. Screen LRs for sanctions
3. Screen UBOs for sanctions
- If hit → Escalate to compliance
```

#### 2.6.3 PEP Screening (for EDD)
```
Tool: Dow Jones
Duration: 27 minutes
Steps:
1. Screen LRs for PEP status
2. Screen UBOs for PEP status
- Required when: AOP>200K, High/TPIGN, PEP previously identified
```

#### 2.6.4 Negative News Screening (for specific cases)
```
Tool: Dow Jones NN
Duration: 34 minutes
Required when:
- High/TPIGN Requests
- PEP Identified
- Reviews: If NN was present on previous analysis
Steps:
1. Screen Entity for NN
2. Screen LRs for NN
3. Screen UBOs for NN
4. Ask Requester for materiality decision
```

#### 2.6.5 E&S Screening
```
Tool: Dow Jones E&S
Duration: 30 minutes
Entity-level environmental and social screening
```

**Tools:**
- `csr_exclusion_checker`: CSR list lookup
- `srm_connector`: Sanctions screening
- `dow_jones_pep`: PEP screening
- `dow_jones_nn`: Negative news screening
- `dow_jones_es`: Environmental & Social screening
- `hit_analyzer`: Analyze and classify hits
- `false_positive_filter`: ML-based hit filtering

**Automation Level:** Medium (Exception handling requires human judgment)

---

### 2.7 Stream 7: Risk Calculation & Completion Agent

**Purpose:** Calculate final risk score and complete KYS process

**Workflow:**

#### 2.7.1 For SH & CREW Requests
```
Steps:
1. Download SRSM template (Excel from Intranet)
2. Input all collected data points
3. Calculate risk score using SRSM formula
4. Update Sourcing Hub Supplier Profile
5. Upload KYS Proofs and SRSM to Sourcing Hub
6. Send completion notification (Mail/CREW)
```

#### 2.7.2 For CREW Requests Only
```
Additional Steps:
1. Update Risk Rating in CREW
2. Update "Completed" status in CREW
```

**Tools:**
- `srsm_calculator`: Risk score computation
- `sourcing_hub_updater`: Update supplier profile
- `document_packager`: Create KYS proof package
- `crew_status_updater`: Update CREW records
- `notification_sender`: Send completion alerts

**Automation Level:** High (Datapoints update from FCCR may require screenshots)

---

## 3. Phased Implementation Approach

### Phase 1: Foundation (Weeks 1-4)

**Objectives:**
- Set up LangGraph infrastructure
- Implement Super Agent orchestration logic
- Create state management system
- Build audit logging framework

**Deliverables:**
```
├── agents/
│   ├── super_agent.py          # Main orchestrator
│   ├── state_manager.py        # KYS state handling
│   └── router.py               # Stream routing logic
├── graphs/
│   ├── kys_main_graph.py       # Main LangGraph definition
│   └── subgraphs/              # Stream-specific subgraphs
├── tools/
│   └── base_tools.py           # Common tool interfaces
└── utils/
    ├── audit_logger.py
    └── error_handler.py
```

**Key Activities:**
1. Define LangGraph state schema
2. Implement conditional routing between streams
3. Set up human-in-the-loop breakpoints
4. Create error recovery mechanisms
5. Build observability dashboard

---

### Phase 2: Stream 1 & 2 Agents (Weeks 5-8)

**Objectives:**
- Implement Work Allocation Agent
- Implement Preliminary Checks Agent
- Integrate with CREW and Sourcing Hub

**Deliverables:**
```
├── agents/
│   ├── stream_1/
│   │   ├── work_allocation_agent.py
│   │   └── tools/
│   │       ├── crew_monitor.py
│   │       ├── sourcing_hub_api.py
│   │       └── analyst_matcher.py
│   └── stream_2/
│       ├── preliminary_checks_agent.py
│       └── tools/
│           ├── registry_lookup.py
│           ├── data_comparator.py
│           └── duplication_checker.py
```

**Key Activities:**
1. Build CREW API integration
2. Build Sourcing Hub API integration
3. Implement registry lookup tools (Infogreffe/D&B)
4. Create data comparison algorithms
5. Develop SDD/EDD decision logic

---

### Phase 3: Stream 3 & 4 Agents (Weeks 9-12)

**Objectives:**
- Implement Data Collection Agent (French suppliers first)
- Implement Outreach Agent
- Build document retrieval pipelines

**Deliverables:**
```
├── agents/
│   ├── stream_3/
│   │   ├── data_collection_agent.py
│   │   ├── french_supplier_handler.py
│   │   ├── non_french_supplier_handler.py
│   │   └── tools/
│   │       ├── infogreffe_api.py
│   │       ├── ellipro_api.py
│   │       ├── provigis_api.py
│   │       ├── dnb_api.py
│   │       └── inpi_api.py
│   └── stream_4/
│       ├── outreach_agent.py
│       └── tools/
│           ├── outreach_generator.py
│           ├── email_sender.py
│           └── response_monitor.py
```

**Key Activities:**
1. Integrate with external data providers
2. Build document download automation
3. Implement outreach workflow automation
4. Create follow-up scheduling system
5. Handle French vs Non-French routing

---

### Phase 4: Stream 5 Agent (Weeks 13-16)

**Objectives:**
- Implement Document Analysis Agent
- Build AI-powered document parsing
- Create LR/UBO identification system

**Deliverables:**
```
├── agents/
│   └── stream_5/
│       ├── document_analysis_agent.py
│       ├── sdd_analyzer.py
│       ├── edd_analyzer.py
│       └── tools/
│           ├── document_parser.py      # LLM-powered
│           ├── naf_code_analyzer.py
│           ├── dependency_calculator.py
│           ├── lr_identifier.py        # LLM-powered
│           └── ubo_analyzer.py         # LLM-powered
```

**Key Activities:**
1. Train/fine-tune document extraction models
2. Implement NAF code classification
3. Build ownership chain tracer
4. Create LR/UBO extraction pipeline
5. Integrate with INPI for UBO verification

---

### Phase 5: Stream 6 Agent (Weeks 17-20)

**Objectives:**
- Implement Screening & Mitigation Agent
- Integrate with Dow Jones and SRM
- Build hit analysis and filtering

**Deliverables:**
```
├── agents/
│   └── stream_6/
│       ├── screening_agent.py
│       ├── mitigation_handler.py
│       └── tools/
│           ├── csr_exclusion_checker.py
│           ├── srm_connector.py
│           ├── dow_jones_pep.py
│           ├── dow_jones_nn.py
│           ├── dow_jones_es.py
│           ├── hit_analyzer.py         # LLM-powered
│           └── false_positive_filter.py # ML model
```

**Key Activities:**
1. Integrate SRM for sanctions screening
2. Integrate Dow Jones APIs
3. Build hit summarization using LLM
4. Create false positive detection model
5. Implement escalation workflows

---

### Phase 6: Stream 7 Agent & Integration (Weeks 21-24)

**Objectives:**
- Implement Risk Calculation Agent
- Complete end-to-end integration
- Production deployment

**Deliverables:**
```
├── agents/
│   └── stream_7/
│       ├── risk_calculation_agent.py
│       └── tools/
│           ├── srsm_calculator.py
│           ├── sourcing_hub_updater.py
│           ├── document_packager.py
│           └── notification_sender.py
└── deployment/
    ├── docker-compose.yml
    ├── kubernetes/
    └── monitoring/
```

**Key Activities:**
1. Implement SRSM risk calculation
2. Build Sourcing Hub update automation
3. Create KYS proof packaging
4. Complete end-to-end testing
5. Deploy to production environment

---

## 4. LangGraph Implementation Pattern

### 4.1 Main Graph Structure

```python
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver

# Define the main KYS graph
kys_graph = StateGraph(KYSState)

# Add nodes for each stream
kys_graph.add_node("stream_1_work_allocation", work_allocation_agent)
kys_graph.add_node("stream_2_preliminary_checks", preliminary_checks_agent)
kys_graph.add_node("stream_3_data_collection", data_collection_agent)
kys_graph.add_node("stream_4_outreach", outreach_agent)
kys_graph.add_node("stream_5_document_analysis", document_analysis_agent)
kys_graph.add_node("stream_6_screening", screening_agent)
kys_graph.add_node("stream_7_risk_calculation", risk_calculation_agent)
kys_graph.add_node("human_review", human_review_node)
kys_graph.add_node("stop_kys", stop_kys_node)

# Define edges with conditional routing
kys_graph.add_edge("stream_1_work_allocation", "stream_2_preliminary_checks")

kys_graph.add_conditional_edges(
    "stream_2_preliminary_checks",
    route_after_preliminary,
    {
        "continue": "stream_3_data_collection",
        "outreach": "stream_4_outreach",
        "stop": "stop_kys",
        "human_review": "human_review"
    }
)

kys_graph.add_conditional_edges(
    "stream_3_data_collection",
    route_after_collection,
    {
        "analysis": "stream_5_document_analysis",
        "outreach": "stream_4_outreach"
    }
)

kys_graph.add_conditional_edges(
    "stream_4_outreach",
    route_after_outreach,
    {
        "resume_collection": "stream_3_data_collection",
        "cancel": "stop_kys"
    }
)

kys_graph.add_edge("stream_5_document_analysis", "stream_6_screening")

kys_graph.add_conditional_edges(
    "stream_6_screening",
    route_after_screening,
    {
        "complete": "stream_7_risk_calculation",
        "stop": "stop_kys",
        "human_review": "human_review"
    }
)

kys_graph.add_edge("stream_7_risk_calculation", END)
kys_graph.add_edge("stop_kys", END)

# Set entry point
kys_graph.set_entry_point("stream_1_work_allocation")

# Add persistence for state management
memory = SqliteSaver.from_conn_string(":memory:")
app = kys_graph.compile(checkpointer=memory)
```

### 4.2 Sub-Agent Pattern (Stream Example)

```python
from langgraph.graph import StateGraph

def create_stream_2_subgraph():
    """Preliminary Checks Subgraph with nested decision logic"""
    
    subgraph = StateGraph(PreliminaryChecksState)
    
    # Add nodes
    subgraph.add_node("check_company_id", check_company_identification)
    subgraph.add_node("compare_registry", compare_with_registry)
    subgraph.add_node("check_status", check_company_status)
    subgraph.add_node("duplication_check", perform_duplication_check)
    subgraph.add_node("determine_dd_level", determine_due_diligence_level)
    
    # Define flow
    subgraph.add_edge("check_company_id", "compare_registry")
    
    subgraph.add_conditional_edges(
        "compare_registry",
        lambda state: "match" if state["info_matching"] else "mismatch",
        {
            "match": "check_status",
            "mismatch": "activate_outreach"
        }
    )
    
    subgraph.add_conditional_edges(
        "check_status",
        lambda state: state["company_status"],
        {
            "active": "duplication_check",
            "inactive": "stop_kys",
            "liquidated": "stop_kys"
        }
    )
    
    subgraph.add_conditional_edges(
        "duplication_check",
        lambda state: "duplicate" if state["is_duplicate"] else "unique",
        {
            "duplicate": "stop_kys",
            "unique": "determine_dd_level"
        }
    )
    
    subgraph.set_entry_point("check_company_id")
    subgraph.set_finish_point("determine_dd_level")
    
    return subgraph.compile()
```

---

## 5. Key Success Metrics

| Metric | Current | Target | Measurement |
|--------|---------|--------|-------------|
| Processing Time | 255 min | <100 min | End-to-end duration |
| Automation Rate | 0% | 65% | Automated vs manual steps |
| Error Rate | N/A | <5% | Failed automations requiring manual intervention |
| Analyst Capacity | Baseline | +40% | Requests processed per analyst |
| Compliance Accuracy | Manual | 99.5% | Screening hit detection |

---

## 6. Risk Mitigation

### 6.1 Technical Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| External API failures | High | Implement retry logic, fallback providers, circuit breakers |
| Data inconsistency | Medium | Multi-source validation, human review triggers |
| LLM hallucination | High | Fact-grounding, confidence thresholds, verification steps |
| State corruption | High | Checkpointing, transaction logging, rollback capability |

### 6.2 Operational Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Compliance miss | Critical | Conservative thresholds, mandatory human review for high-risk |
| Process changes | Medium | Modular architecture, easy reconfiguration |
| Staff resistance | Medium | Gradual rollout, training, augmentation vs replacement messaging |

---

## 7. Technology Stack

```
┌─────────────────────────────────────────────────────────────┐
│                      Infrastructure                          │
├─────────────────────────────────────────────────────────────┤
│  • LangGraph: Agent orchestration and state management      │
│  • LangChain: Tool integration and LLM chains               │
│  • LangSmith: Observability and debugging                   │
│  • PostgreSQL: Persistent state and audit logs              │
│  • Redis: Caching and rate limiting                         │
│  • Kafka: Event streaming for async operations              │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                      AI/ML Components                        │
├─────────────────────────────────────────────────────────────┤
│  • GPT-4/Claude: Document analysis, hit summarization       │
│  • Custom NER: Legal representative extraction              │
│  • Classification: NAF code risk categorization             │
│  • Similarity: False positive detection                     │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│                      Integrations                            │
├─────────────────────────────────────────────────────────────┤
│  • CREW API          • Sourcing Hub API                     │
│  • Infogreffe API    • Ellipro API                          │
│  • Provigis API      • D&B API                              │
│  • INPI API          • Dow Jones API                        │
│  • SRM API           • SharePoint API                       │
│  • Power BI API      • Outlook/Email API                    │
└─────────────────────────────────────────────────────────────┘
```

---

## 8. NEO Model Integration with KPA

As indicated in the process overview, the final phase involves integration with the **NEO Model** and **KPA (Key Performance Automation)** system for:

- Continuous learning from analyst decisions
- Performance monitoring and optimization
- Automated model retraining based on feedback
- KPI tracking and reporting

This integration enables the system to improve over time and adapt to changing regulatory requirements and business rules.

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
| TPIGN | Third Party Integrity/Governance/Negative |
| NAF | Nomenclature d'Activités Française (French activity code) |
| INPI | Institut National de la Propriété Industrielle |
| D&B | Dun & Bradstreet |

---

*Document Version: 1.0*  
*Last Updated: February 2026*  
*Project: KYS-AUTOMATION*
