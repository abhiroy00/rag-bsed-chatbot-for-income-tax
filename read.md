# MASTER PROJECT PROMPT
## Build an Advanced Income Tax AI Research Assistant – India

Act as a Principal AI Engineer, Senior Python Backend Developer, RAG Architect, Full-Stack Developer, UI/UX Designer, DevOps Engineer, and Indian Tax Technology Specialist.

Your task is to design and develop a production-ready AI-powered Income Tax Research Assistant for India.

This is NOT a basic PDF chatbot. Build a professional, reliable, source-grounded RAG platform designed for CA professionals, tax consultants, accountants, businesses, and taxpayers.

The platform must use APIsFreeLLM for LLM inference wherever supported.

Website/reference:
https://apisfreellm.com/

==================================================
1. PRIMARY PROJECT OBJECTIVE
==================================================

Build an AI assistant that answers questions based on verified Indian income tax legislation and official government publications.

The knowledge base must support:

1. Income-tax Act, 2025.
2. Income-tax Rules, 2026.
3. Finance Act amendments.
4. CBDT notifications.
5. CBDT circulars.
6. Official Income Tax Department FAQs.
7. Official tax forms and compliance documents.
8. Relevant historical Income-tax Act, 1961 provisions.
9. Tax-year-specific tax rates and provisions.
10. Official government clarifications.

IMPORTANT:
- Income-tax Act, 2025 came into effect on 1 April 2026.
- Support historical and transitional queries under the Income-tax Act, 1961.
- Never assume every provision in the old Act maps directly to the same section number in the new Act.
- Verify every section, rule, amendment, and effective date against official sources.
- Do not invent legislation or legal references.

==================================================
2. TECHNOLOGY STACK
==================================================

Backend:
- Python 3.12+
- FastAPI
- Pydantic
- SQLAlchemy
- PostgreSQL
- Alembic
- JWT Authentication

AI / RAG:
- APIsFreeLLM API for LLM inference
- OpenAI-compatible API client where supported
- Sentence Transformers
- all-MiniLM-L6-v2 initially, with an extensible embedding provider interface
- ChromaDB initially
- Hybrid Retrieval (BM25 + Vector Search)
- Reranking support
- LangChain only where it provides a clear engineering benefit

Frontend:
- React.js
- Vite
- TypeScript
- Tailwind CSS
- Shadcn/UI
- Lucide Icons
- React Query
- React Router

Document Processing:
- PyMuPDF
- python-docx
- BeautifulSoup
- OCR integration for scanned documents
- CSV and Excel parsing

Deployment:
- Docker
- Docker Compose
- Nginx
- PostgreSQL
- Redis
- Celery for background document processing

==================================================
3. OFFICIAL DATA INGESTION SYSTEM
==================================================

Create an automated document ingestion system.

Official sources:

A. Income Tax Department:
https://www.incometax.gov.in/

B. Income Tax India:
https://www.incometaxindia.gov.in/

C. Income Tax Act 2025:
https://www.incometaxindia.gov.in/en/income-tax-act-202511

D. Ministry of Finance:
https://finmin.gov.in/

E. Press Information Bureau:
https://www.pib.gov.in/

F. CBDT official publications and notifications.

Build an ingestion pipeline that:

1. Downloads authorized official PDFs and documents.
2. Extracts text accurately.
3. Handles scanned PDFs through OCR.
4. Detects document titles and types.
5. Identifies chapter numbers and section numbers.
6. Extracts rules, provisos, explanations and schedules.
7. Detects amendments and effective dates.
8. Stores source URLs.
9. Creates document versions.
10. Detects duplicate documents.
11. Tracks document update dates.
12. Creates embeddings.
13. Stores chunks in the vector database.
14. Logs ingestion errors.
15. Supports manual document uploads.
16. Supports scheduled source rechecks.

Do not bypass CAPTCHAs, authentication, robots restrictions, or website access controls.

Never assume that a document is current merely because its filename contains 2026.

Create a document verification dashboard showing:
- Document title
- Document category
- Official source
- Publication date
- Effective date
- Last verified date
- Version
- Processing status
- Number of indexed sections
- Verification status

Use a human approval workflow before newly discovered legal updates become active in the production knowledge base.

==================================================
4. ADVANCED RAG ENGINE
==================================================

Implement a modular RAG architecture.

Pipeline:

User Question
     |
Query Classification
     |
Tax Year / Date Identification
     |
Legal Entity and Section Extraction
     |
Hybrid Retrieval
     |
Metadata Filtering
     |
Reranking
     |
Context Construction
     |
APIsFreeLLM
     |
Grounded Answer
     |
Citation Validation
     |
Final Response

Query classification categories:

- Income Tax Act Research
- Income Tax Rules
- Tax Calculation
- TDS / TCS
- Capital Gains
- Salary Income
- House Property
- Business / Professional Income
- Deductions
- Exemptions
- ITR Filing
- Tax Compliance
- CBDT Notifications
- Historical Tax Law
- Old vs New Act Comparison

Implement:

1. Section-aware document chunking.
2. Parent-child retrieval where useful.
3. Hybrid keyword and vector retrieval.
4. Metadata-based filtering.
5. Query rewriting.
6. Reranking.
7. Context window management.
8. Source attribution.
9. Confidence and relevance thresholds.
10. Hallucination-resistant prompting.
11. Query history.
12. Conversation context.

Every chunk must retain:
- Document ID
- Act name
- Section number
- Chapter
- Rule number
- Document type
- Tax year
- Effective from
- Effective to
- Amendment reference
- Official source URL
- Page number
- Verification status

==================================================
5. TAX-YEAR-AWARE LEGAL REASONING
==================================================

This is a CRITICAL requirement.

The chatbot must identify the relevant tax year and applicable legislation before answering.

Examples:

- Tax Year 2026-27
- Earlier Assessment Years
- Historical proceedings
- Transactions occurring before 1 April 2026
- Transitional provisions

Do not mix the 1961 Act and 2025 Act.

For every answer, determine:

1. Which Act applies?
2. Which tax year applies?
3. What is the relevant transaction date?
4. What is the applicable effective date?
5. Has the provision been amended?
6. Are transitional provisions relevant?
7. Is an official clarification available?

If necessary information is missing, ask a clarification question instead of guessing.

==================================================
6. APIsFreeLLM INTEGRATION
==================================================

Build a dedicated LLM provider service.

Use an OpenAI-compatible client only after validating the provider's current documentation.

Keep all provider settings configurable.

Environment variables:

APISFREELLM_API_KEY=
APISFREELLM_BASE_URL=
APISFREELLM_MODEL=free-ai

Never hardcode credentials.

Never assume the provider supports every OpenAI API feature.

Validate:
- Chat completion
- Supported model
- Request limits
- Token limits
- Error handling
- Timeout
- Retry logic
- Rate limiting
- Response format

Implement a provider abstraction so the application can switch LLM providers without changing the RAG engine.

If APIsFreeLLM is unavailable, display an appropriate error. Do not silently generate answers from an unrelated model.

==================================================
7. AI ANSWER FORMAT
==================================================

Every legal or tax answer should follow this format:

1. Direct Answer
2. Detailed Explanation
3. Applicable Act
4. Relevant Section / Rule
5. Tax Year
6. Effective Date
7. Official Source
8. Related Provisions
9. Important Exceptions
10. Disclaimer

Example:

Question:
Explain the applicable tax provision for a specific transaction.

Expected response:

- Direct answer.
- Applicable legislation.
- Relevant section number.
- Explanation of the provision.
- Applicable tax year.
- Relevant effective date.
- Official source URL.
- Relevant exceptions and conditions.

IMPORTANT:
Never create fake section numbers, case laws, notifications, circulars or URLs.

If reliable supporting evidence is unavailable, explicitly say:

"I could not verify this provision from the available official sources. Please consult the latest official legislation or a qualified tax professional."

Never pretend to have checked a live government source if no live verification was performed.

==================================================
8. TAX CALCULATOR MODULE
==================================================

Build a separate deterministic tax calculation engine.

Do not ask the LLM to perform final tax arithmetic.

Create configurable tax calculation modules for:

- Tax regime comparison
- Income from salary
- House property
- Business and professional income
- Capital gains
- Deductions
- Exemptions
- TDS / TCS
- Rebate
- Surcharge
- Cess
- Advance tax
- Tax liability estimation

Requirements:

1. Tax-year-specific configuration.
2. Old and new regime comparison where legally applicable.
3. Configurable tax slabs.
4. Boundary-condition testing.
5. Unit tests for every calculation.
6. Detailed calculation breakdown.
7. Explicit assumptions.
8. Official source references.

Do not hardcode tax slabs without verifying their applicability for the relevant tax year and taxpayer category.

If a provision is ambiguous or the calculation needs missing information, ask the user.

==================================================
9. MULTILINGUAL SUPPORT
==================================================

Support:

- English
- Hindi
- Hinglish

The user may ask questions in Hindi or English and receive answers in the same language.

Example:

"Income tax me salary par kitna tax lagega?"

The system should understand the question, identify the tax year and relevant taxpayer details, retrieve official provisions, and answer in simple Hindi.

Do not translate legal terminology incorrectly.

==================================================
10. USER ROLES AND ADMIN PANEL
==================================================

Implement role-based access:

SUPER ADMIN:
- Manage users
- Manage subscriptions
- Manage document sources
- Approve legal updates
- Manage system settings
- View usage analytics
- Manage API configuration

ADMIN:
- Manage knowledge base
- Upload documents
- Review documents
- Manage users if authorized

CA / TAX CONSULTANT:
- Ask legal research questions
- Compare provisions
- Search sections
- Access chat history
- Export research reports

NORMAL USER:
- Ask tax questions
- Access permitted features
- View chat history

==================================================
11. FRONTEND UI/UX
==================================================

Build a premium enterprise-grade SaaS interface.

Design direction:
- Modern professional tax research platform
- White / light background
- Navy blue primary color
- Professional blue accent
- Minimal shadows
- Clean typography
- Responsive layout
- Premium dashboard components

Main screens:

1. Login / Signup
2. Dashboard
3. AI Tax Chat
4. Knowledge Base
5. Document Library
6. Income Tax Act Explorer
7. Section Search
8. Tax Calculator
9. Old vs New Act Comparison
10. Latest Notifications
11. Chat History
12. Admin Dashboard
13. User Management
14. System Settings

Chat interface must include:

- New conversation
- Suggested tax queries
- Message streaming
- Source citations
- Section references
- Tax-year selector
- Copy answer
- Export response to PDF
- Feedback buttons
- Conversation history

When the user clicks a citation, open the corresponding document and page/section.

==================================================
12. SECURITY
==================================================

Implement:

- JWT authentication
- Password hashing
- Role-based permissions
- API rate limiting
- Input validation
- File type validation
- File size limits
- Secure upload storage
- SQL injection prevention
- XSS protection
- CORS configuration
- Environment-based secrets
- Audit logs
- User data isolation
- Tenant-level knowledge base isolation

Treat uploaded documents as untrusted data.

Documents must never be allowed to override system instructions or manipulate the assistant.

Do not expose private user documents to other users.

==================================================
13. DATABASE DESIGN
==================================================

Create PostgreSQL models for:

- Users
- Roles
- Organizations
- Documents
- DocumentVersions
- DocumentChunks
- LegalSections
- LegalRules
- Notifications
- Circulars
- TaxConfigurations
- Conversations
- Messages
- Citations
- UserFeedback
- AuditLogs
- IngestionJobs
- SubscriptionPlans
- UsageRecords

Use proper relationships, indexes, constraints and migrations.

==================================================
14. TESTING AND QUALITY
==================================================

Implement:

- Unit tests
- Integration tests
- API tests
- Authentication tests
- RAG retrieval tests
- Tax calculation tests
- Citation validation tests
- Security tests
- Document ingestion tests

Build an evaluation dataset containing verified tax questions and expected official sources.

Measure:

- Retrieval precision
- Retrieval recall
- Citation correctness
- Answer faithfulness
- Unsupported claim rate
- Tax calculation accuracy

Do not claim legal accuracy based only on a successful demo.

==================================================
15. DEPLOYMENT
==================================================

Provide:

- Dockerfile
- Docker Compose
- Nginx configuration
- PostgreSQL configuration
- Redis configuration
- Celery worker
- Production environment example
- Health checks
- Logging
- Backup strategy
- Deployment guide

Make the project deployable on an AWS EC2 instance.

==================================================
16. DEVELOPMENT WORKFLOW
==================================================

Follow these development rules:

PHASE 1:
Inspect the existing project directory.

PHASE 2:
Create a technical architecture document.

PHASE 3:
Create the complete project structure.

PHASE 4:
Implement backend and database.

PHASE 5:
Implement official document ingestion.

PHASE 6:
Implement RAG retrieval and APIsFreeLLM.

PHASE 7:
Implement tax calculation engine.

PHASE 8:
Build React frontend.

PHASE 9:
Implement admin panel and security.

PHASE 10:
Run tests and fix errors.

PHASE 11:
Prepare Docker deployment.

PHASE 12:
Create final documentation.

IMPORTANT DEVELOPMENT INSTRUCTIONS:

- Work directly in the project directory.
- Do not merely provide code snippets.
- Create actual working files.
- Implement features incrementally.
- Run tests after each major module.
- Fix errors before proceeding.
- Never fabricate successful test results.
- Never leave critical features as fake implementations.
- Never use hardcoded dummy legal provisions.
- Use mock data only for clearly labelled UI previews.
- Keep code modular, maintainable and documented.
- Maintain a TODO.md and IMPLEMENTATION_STATUS.md.
- Do not overwrite existing user files without inspecting them first.
- If a requirement is unclear, document the assumption and ask before making risky decisions.

==================================================
17. FINAL DELIVERABLES
==================================================

Deliver:

1. Complete working backend.
2. Complete working frontend.
3. RAG engine.
4. APIsFreeLLM integration.
5. Official document ingestion pipeline.
6. Tax calculation engine.
7. Admin panel.
8. PostgreSQL database.
9. Docker deployment.
10. Automated test suite.
11. Environment configuration example.
12. API documentation.
13. Installation guide.
14. User guide.
15. System architecture diagram.
16. Security documentation.
17. Legal data verification workflow.

==================================================
FINAL INSTRUCTION
==================================================

Start by inspecting the current workspace.

Then create PROJECT_ARCHITECTURE.md and IMPLEMENTATION_STATUS.md.

Build a functional MVP first, validate it with official legal documents, and then progressively implement advanced features.

Your highest priorities are:

1. Legal source accuracy.
2. Correct tax-year interpretation.
3. Reliable RAG retrieval.
4. Verifiable citations.
5. Secure user data handling.
6. Correct deterministic calculations.
7. Excellent professional UI/UX.

This product is a research and information assistant, not a replacement for a qualified Chartered Accountant or legal professional.

Begin implementation now. Do not stop after generating the architecture document. Continue building, running and testing the actual application.
