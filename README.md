# DocuMind AI - AI-powered Document Intelligence and Study Assistant

DocuMind AI is a production-ready, full-stack Retrieval-Augmented Generation (RAG) platform designed as an intelligent document analyzer and academic study companion. 

Users can upload textbooks or revision notes in PDF, DOCX, or TXT format. The backend chunks, embeds, and stores them in local FAISS vector stores. Users can then query documents with verifiable source citations, extract multi-format summaries, test themselves with auto-grading interactive quizzes, and monitor query analytics.

---

## Technical Stack & Architecture

- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Lucide Icons, Recharts, Custom CSS Glassmorphic Styling and Animations.
- **Backend**: FastAPI, Python, Sentence Transformers (`all-MiniLM-L6-v2` - 384 dimensions), FAISS (using `faiss-cpu`), SQLAlchemy, JWT authentication.
- **Database**: SQLite (configured for seamless scaling to PostgreSQL later).
- **LLM Integrations**: OpenAI, Google Gemini, and OpenRouter APIs.

---

## Directory Structure

```text
documind-ai/
├── backend/
│   ├── app/
│   │   ├── routes/
│   │   │   ├── auth.py          # /register, /login, /me
│   │   │   ├── settings.py      # /settings (GET/POST)
│   │   │   ├── documents.py     # /upload, /documents, reindex
│   │   │   ├── chat.py          # /chat, /conversations
│   │   │   ├── study.py         # /summary, /quiz, /flashcards, /export-pdf
│   │   │   └── analytics.py     # /analytics (stats summaries)
│   │   ├── database.py          # SQLite Tables Declarations
│   │   ├── auth.py              # JWT Sign & Verification
│   │   ├── rag.py               # Document Parsing, Chunker, FAISS Manager
│   │   ├── llm.py               # OpenAI, Gemini, OpenRouter Callers
│   │   ├── schemas.py           # Pydantic Request/Response validation
│   │   └── main.py              # FastAPI main startup
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/          # Core pages (Landing, Login, Dashboard, etc.)
│   │   ├── context/             # AuthContext, ThemeContext, SettingsContext
│   │   ├── services/            # Axios API client
│   │   ├── types/               # TypeScript declarations
│   │   ├── main.tsx
│   │   ├── index.css            # Dark/Light styles, scrollbars, grids
│   │   └── App.tsx              # React Router setup
│   ├── index.html
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   ├── tsconfig.json
│   ├── nginx.conf
│   └── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## Hallucination Prevention & Strict QA RAG

DocuMind AI implements multiple defense lines against AI hallucinations:
1. **Strict Context Constraints**: LLMs are bound by system prompts to *only* answer using the provided text. If the answer cannot be found, they must return:
   > "I could not find sufficient information in the uploaded documents to answer that question."
2. **Retrieval Threshold Filter**: We compute cosine similarity scores for search results. If no retrieved chunk scores above the user-configured `retrieval_threshold` (adjusted in Settings), the backend bypasses the LLM entirely and immediately returns the refusal string.

---

## Setup & Deployment Instructions

Ensure you have [Docker & Docker Compose](https://www.docker.com/) installed, or run the services locally.

### Method 1: Deploying with Docker Compose (Recommended)

1. Create a `.env` file in the root directory to store your API keys (optional, keys can also be set directly in the UI Settings page):
   ```bash
   OPENAI_API_KEY=your_openai_key
   GEMINI_API_KEY=your_gemini_key
   OPENROUTER_API_KEY=your_openrouter_key
   ```
2. Build and launch the containers:
   ```bash
   docker-compose up --build
   ```
3. Open your browser and navigate to:
   - **Frontend App**: `http://localhost` (or `http://localhost:80` served via Nginx)
   - **Backend API**: `http://localhost:8000/docs` (Swagger UI documentation)

---

### Method 2: Running Locally (Manual Setup)

#### 1. Backend Service Setup
1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Set default environment variables (Optional fallback keys):
   ```bash
   # On Windows Powershell:
   $env:OPENAI_API_KEY="sk-proj-..."
   $env:GEMINI_API_KEY="AIzaSy..."
   # On Linux/macOS:
   export OPENAI_API_KEY="sk-proj-..."
   ```
5. Launch the FastAPI server:
   ```bash
   python app/main.py
   # Or using uvicorn directly:
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

#### 2. Frontend Application Setup
1. Open a new terminal and navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install npm packages:
   ```bash
   npm install
   ```
3. Launch the Vite developer server:
   ```bash
   npm run dev
   ```
4. Access the React app at `http://localhost:5173`.

---

## Verifying Key Features

1. **Register & Log In**: Create a credentials profile. It automatically provisions a separate local directory database to isolate your FAISS index files.
2. **Configure Settings**: Go to the Settings page. Insert your API Key, toggle Model Providers, and slide the Temperature or Confidence threshold.
3. **Upload textbook chapters**: Go to the Documents tab. Drag and drop any PDF, DOCX, or TXT file. You'll see real-time progress bars.
4. **Post-Upload Action Banner**: Once indexing finishes, you will see a banner asking:
   > *"Your document has been successfully indexed and is ready for analysis. What would you like to do with this document?"*
   Select one of the action cards (e.g. **Ask Questions**, **Generate Summary**, **Generate Quiz**) to transition to those views. No AI usage occurs until you explicitly click.
5. **Interactive Quizzing**: Generate a quiz. Select answers. Submit to calculate scores and check correct selections and explanations.
6. **PDF Download**: Export summaries, quiz keys, or study sheets as clean formatted PDFs.
