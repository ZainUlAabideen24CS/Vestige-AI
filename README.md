<div align="center">

# 🧠 Vestige AI

### Turn conversations and documents into searchable organizational knowledge.

**An AI-powered memory and knowledge management platform that transforms meeting recordings and documents into transcripts, summaries, actionable tasks, and context-aware answers.**

[![Python](https://img.shields.io/badge/Python-Backend-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Azure SQL](https://img.shields.io/badge/Azure%20SQL-Database-0078D4?logo=microsoftazure&logoColor=white)](https://azure.microsoft.com/products/azure-sql/)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector%20Database-DC244C?logo=qdrant&logoColor=white)](https://qdrant.tech/)

</div>

---

## 📌 Overview

Organizations generate valuable information in meetings, recordings, project discussions, and documents. However, finding a specific decision, remembering what was discussed, or tracking an assigned action can be difficult when information is scattered across different sources.

**Vestige AI** is designed to turn this information into an organized, searchable knowledge system.

Users can upload meeting audio and supported documents. The platform processes the content, generates summaries, identifies useful information, and makes the stored knowledge available through natural-language search. For meeting recordings, it can also identify tasks and their assigned employees so those tasks can appear in the relevant employee portal.

Vestige AI combines AI-powered information processing with project, employee, and task management workflows.

> **Capture knowledge. Find answers. Turn discussions into action.**

## ✨ Key Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🎙️ Audio Transcription</h3>
      Convert uploaded meeting recordings into text transcripts for review and further processing.
    </td>
    <td width="50%" valign="top">
      <h3>📄 Document Processing</h3>
      Ingest supported text-based documents and extract their content for AI processing and knowledge retrieval.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>📝 AI Summarization</h3>
      Generate summaries from audio-derived transcripts and uploaded documents to make lengthy content easier to understand.
    </td>
    <td width="50%" valign="top">
      <h3>👥 Speaker Identification</h3>
      Organize meeting transcripts by speaker to make conversations easier to follow.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>✅ Automatic Task Extraction</h3>
      Identify actionable tasks discussed in meeting transcripts, including the employee assigned when that information is available.
    </td>
    <td width="50%" valign="top">
      <h3>📬 Employee Task Portal</h3>
      Show assigned tasks in the relevant employee's portal so team members can review their responsibilities.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🔎 Semantic Search</h3>
      Search stored knowledge using natural-language questions and retrieve relevant information by meaning.
    </td>
    <td width="50%" valign="top">
      <h3>💬 Context-Aware Answers</h3>
      Generate answers using relevant retrieved content from the knowledge base.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🏢 Project & Client Management</h3>
      Organize work around clients, projects, users, and project membership.
    </td>
    <td width="50%" valign="top">
      <h3>🔐 Role-Based Access</h3>
      Support admin, manager, and employee experiences with role-appropriate access to information and tasks.
    </td>
  </tr>
</table>

## 🔄 End-to-End Workflow

```mermaid
flowchart TD
    A["📥 Upload meeting audio or document"] --> B{"Content type"}
    B -->|Audio| C["🎙️ Convert audio/video to MP3"]
    B -->|Document| D["📄 Text extraction"]
    C --> E["🗣️ Transcription"]
    E --> F["👥 Speaker identification"]
    D --> G["📚 Extracted document content"]
    F --> H["🧠 AI content processing"]
    G --> H
    H --> I["📝 Generate summary"]
    H --> J["🔍 Identify useful information"]
    H --> K["✅ Extract meeting tasks"]
    K --> L["👤 Match task to employee"]
    L --> M["📬 Show task in employee portal"]
    I --> N["🗃️ Store processed knowledge"]
    J --> N
    N --> O["🔎 Semantic search"]
    O --> P["💬 Context-aware answer"]
```

### Audio processing flow

1. A user uploads a supported audio or video recording.
2. **The uploaded audio/video file is converted to MP3 before transcription or further audio processing.**
3. The MP3 file is processed and a transcript is generated.
4. Speaker information is identified and the conversation is organized.
5. AI generates a meeting summary.
6. Action items and task assignments are identified from the transcript.
7. Assigned tasks are associated with the relevant employee and displayed in their portal.
8. Processed information is stored for future retrieval and search.

### Document processing flow

1. A user uploads a supported document.
2. The system extracts its text content.
3. AI processes the extracted content and generates a summary.
4. Useful content is prepared for knowledge storage.
5. The stored information becomes available for semantic search and question answering.

## 👥 User Roles & Account Workflow

Vestige AI supports three main user roles:

| Role | Responsibilities |
|---|---|
| **Admin** | Manage users and employee accounts, oversee clients and projects, and access organization-level information. |
| **Manager** | Create and manage clients and projects, work with assigned projects, and manage or review relevant project tasks. |
| **Employee** | Access the employee portal and view tasks assigned to them. |

### 🔐 First-Time Employee Login

Employee accounts are created by the admin. The initial login follows a controlled password-change process.

```mermaid
flowchart TD
    A["🛡️ Admin creates employee account"] --> B["🔑 Employee receives initial credentials"]
    B --> C["🚪 Employee logs in for the first time"]
    C --> D["🔒 System requires password change"]
    D --> E["✅ New password is saved"]
    E --> F["🏠 Employee accesses their portal"]
    F --> G["🔁 Future logins use the saved password"]
    G --> H["Employee changes password only when they choose to"]
```

This workflow helps ensure that an employee replaces the admin-provided initial password with their own password on the first login.

## 🧩 Main Application Modules

- **Authentication:** Login and user account access.
- **User Management:** Employee accounts and role management.
- **Clients:** Admins and managers can add new clients and manage client records.
- **Projects:** Admins and managers can create new projects and manage project information and membership.
- **Ingestion:** Upload and processing of audio and documents.
- **Search:** Natural-language search across processed knowledge.
- **Dashboard:** Overview of relevant project and work information.
- **Work Logs:** Work activity records.
- **My Tasks:** Employee task view and assigned work.

## 📁 Project Structure

The repository is organized into separate backend, frontend, and infrastructure directories.

```text
Vestige-AI/
│
├── backend/
│   ├── alembic/                 # Database migration files
│   ├── app/
│   │   ├── core/                # Core application configuration
│   │   ├── db/                  # Database setup and utilities
│   │   ├── models/              # Database models
│   │   ├── routes/              # API routes
│   │   ├── schemas/              # Request and response schemas
│   │   ├── services/             # Business logic and processing services
│   │   ├── uploads/              # Uploaded files
│   │   ├── __init__.py
│   │   └── main.py               # FastAPI application entry point
│   ├── .dockerignore
│   ├── .env                      # Local environment variables (do not commit)
│   ├── .gitignore
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── keep_qdrant_alive.py
│   ├── requirements.txt
│   ├── seed_admin.py
│   ├── seed_members.py
│   └── seed.py
│
├── frontend/
│   ├── public/                   # Static public assets
│   ├── src/                      # React application source code
│   ├── .env                      # Frontend environment variables (do not commit)
│   ├── .gitignore
│   ├── eslint.config.js
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── README.md
│   ├── tsconfig*.json
│   ├── vercel.json
│   └── vite.config.ts
│
└── infra/                        # Infrastructure and deployment configuration
```

*Generated or local-only directories such as `venv/`, `venv311/`, `node_modules/`, `dist/`, and `__pycache__/` are intentionally omitted.*

## 🏗️ System Architecture

The application uses a frontend, API backend, relational database, and vector database.

```mermaid
flowchart TB
    U["👤 Admin / Manager / Employee"]
    FE["🖥️ React + TypeScript Frontend"]
    API["⚙️ FastAPI Backend"]
    ING["📥 Ingestion & Processing"]
    AI["🧠 AI Services<br/>Transcription · Summarization · Task Extraction"]
    SQL[("🗄️ Azure SQL<br/>Application & structured data")]
    VDB[("🔎 Qdrant<br/>Vector knowledge index")]
    RET["🔍 Retrieval & Reranking"]
    ANS["💬 Context-aware response"]

    U --> FE
    FE <--> API
    API --> ING
    ING --> AI
    AI --> SQL
    AI --> VDB
    API --> RET
    VDB --> RET
    RET --> ANS
    ANS --> API
    API --> FE
```

### Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React, TypeScript, Vite | Web application interface |
| Styling | Tailwind CSS | UI styling |
| Backend | Python, FastAPI | API endpoints and application logic |
| Relational database | Azure SQL | Users, projects, tasks, and structured application data |
| Vector database | Qdrant | Vector storage and semantic retrieval |
| Reranking | `BAAI/bge-reranker-v2-m3` | Improve relevance ordering of retrieved results |
| API client | Axios | Frontend-to-backend communication |
| Frontend hosting | Vercel | Hosts the deployed React frontend |
| Backend hosting | Oracle Cloud VM | Hosts the FastAPI backend |
| Relational database hosting | Azure SQL | Managed SQL database for application data |
| Vector database hosting | Qdrant Cloud | Managed vector database for semantic retrieval |

## 🔎 Knowledge Retrieval & Question Answering

Vestige AI uses a retrieval-based approach to answer questions about processed information.

```mermaid
flowchart TD
    A["❓ User asks a question"] --> B["🧮 Convert query for retrieval"]
    B --> C["🔎 Retrieve relevant knowledge from Qdrant"]
    C --> D["⚖️ Rerank retrieved results"]
    D --> E["📚 Select relevant context"]
    E --> F["🤖 Generate answer using context"]
    F --> G["💬 Return answer to user"]
```

The retrieval pipeline is designed to find relevant information from previously ingested content instead of relying only on a general response.

## 📂 Supported Upload Formats

The application has supported the following input formats in its ingestion workflow:

| Content type | Formats |
|---|---|
| Audio / video | MP3, MP4, WAV, M4A, OGG, FLAC, AAC, WebM |
| Text / documents | TXT, MD, CSV, JSON |

**Audio handling:** Supported audio/video uploads are converted to MP3 before transcription and subsequent audio processing.

*Supported formats may depend on the current deployment and processing configuration.*

## ⚙️ Local Development Setup

The following is a general setup outline. Use the environment variables and configuration values defined in your project; do not commit credentials or secret keys.

### Prerequisites

- Python
- Node.js and npm
- Access to the configured Azure SQL database
- Access to the configured Qdrant instance
- Required environment variables and AI service credentials

### 1. Clone the repository

```bash
git clone https://github.com/ZainUlAabideen24CS/Vestige-AI.git
cd Vestige-AI
```

### 2. Backend setup

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install backend dependencies using the project's dependency file:

```bash
pip install -r requirements.txt
```

Run the FastAPI development server:

```bash
uvicorn app.main:app --reload
```

### 3. Frontend setup

Open a separate terminal and navigate to the frontend directory (if your repository keeps it in a separate folder):

```bash
cd frontend
npm install
npm run dev
```

The exact frontend directory and scripts may differ according to the current repository structure.

## ☁️ Deployment Architecture

Vestige AI is deployed using separate services for the frontend, backend, and data storage.

```mermaid
flowchart TB
    U["👤 User"] --> V["▲ Vercel<br/>React Frontend"]
    V --> O["☁️ Oracle Cloud VM<br/>FastAPI Backend"]
    O --> A[("Azure SQL<br/>Relational Database")]
    O --> Q[("Qdrant Cloud<br/>Vector Database")]
    O --> AI["🧠 AI Processing Services"]
    AI --> O
```

| Service | Deployment Platform | Responsibility |
|---|---|---|
| Frontend | **Vercel** | Hosts the web application |
| Backend | **Oracle Cloud VM** | Runs the FastAPI application and backend processing |
| Relational database | **Azure SQL** | Stores structured application data |
| Vector database | **Qdrant Cloud** | Stores vector representations used for semantic retrieval |

The frontend communicates with the backend API. The backend interacts with Azure SQL, Qdrant Cloud, and the configured AI processing services.

## 🔐 Security & Configuration Notes

- Keep database connection strings, API keys, and credentials in environment variables.
- Do not commit `.env` files or private credentials to GitHub.
- Use role-based authorization on backend endpoints, not only frontend visibility.
- Store passwords using a secure password-hashing method; never store plaintext passwords.
- Enforce the first-login password change on the backend.
- Restrict employee task access so employees can only access tasks they are authorized to see.

## 🧪 Development & Testing

Before deploying changes, verify the relevant backend and frontend workflows:

- Authentication and first-login password change.
- Admin-created employee accounts and role permissions.
- Audio and document ingestion.
- Audio/video-to-MP3 conversion before transcription.
- Transcript and summary generation.
- Task extraction and employee assignment.
- Employee portal task visibility.
- Semantic search and answer relevance.
- Project and client access rules.

Add or run the test commands defined by the current backend and frontend project configuration.

## 🛣️ Future Improvements

Potential areas for continued development include:

- More robust handling of multilingual and code-switched meeting audio.
- Improved task extraction and employee-name matching.
- Review and confirmation flow for uncertain task assignments.
- More export and reporting options for summaries and tasks.
- Expanded ingestion and knowledge organization capabilities.
- Improved monitoring and performance optimization.

## 🤝 Contributing

Vestige AI is a project I built and continue to develop. I welcome developers who want to learn from it, suggest improvements, fix bugs, or contribute useful features.

Contributions are welcome under the **Vestige AI Non-Commercial Modification License**:

1. Fork the repository.
2. Create a feature branch.
   ```bash
   git checkout -b feature/your-feature
   ```
3. Make your changes and test the affected workflows.
4. Commit your changes.
   ```bash
   git commit -m "Add: your feature"
   ```
5. Push your branch and open a Pull Request.

You may also discuss or demonstrate your permitted modifications in a personal or educational portfolio, provided you clearly credit the original project and do not imply that you created Vestige AI.

**Commercial use, selling, or commercial redistribution is not permitted without my prior written permission.** Please read the `LICENSE` file before using, modifying, or sharing this project.

Do not include private meeting transcripts, credentials, API keys, or confidential organization data in issues or pull requests.

## 📄 License & Ownership

Copyright (c) 2026 Zain Ul Aabideen. All rights reserved, subject to the permissions expressly granted in the accompanying `LICENSE` file.

This project uses a custom **non-commercial source-available license**, not the MIT License or an OSI-approved open-source license.

The license allows permitted non-commercial learning, personal and educational use, modification, and portfolio demonstrations with attribution. It does **not** grant permission to sell the software, use it commercially, or commercially redistribute it. Written permission from the copyright holder is required for commercial use.

Contributors retain ownership of their original contributions, while granting the project owner permission to use and distribute those contributions as part of Vestige AI under the project's license. See `LICENSE` for the full terms.

---

<div align="center">

## 🧠 Vestige AI

**From conversations to knowledge. From knowledge to action.**

<sub>AI-powered memory and task intelligence for connected teams.</sub>

</div>
