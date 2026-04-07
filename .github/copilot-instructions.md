# AI Service CX Engine – Copilot Instructions

## Project Overview

This project is an AI-driven customer communication engine for automotive service centers.
It handles SMS and phone-based interactions to automate appointment booking, service updates, and customer engagement.

The system follows a **modular, backend-driven architecture** where:

* AI handles **language understanding and response generation**
* Backend (FastAPI) handles **business logic and data processing**

---

## Architecture Principles

### 1. Separation of Concerns

* AI is ONLY responsible for:

  * Intent detection
  * Entity extraction
  * Response generation
* Backend is responsible for:

  * Business logic
  * Database operations
  * External integrations

### 2. Flow-Based Design

* Conversations must follow controlled workflows
* Do NOT hardcode logic inside prompts
* Always validate required fields before performing actions

### 3. Middleware Pattern

* External systems (CRM, DMS, Calendar) must be accessed via a **middleware layer**
* Do NOT call external APIs directly inside endpoints

### 4. Modular Structure

Each module must have a single responsibility:

* API → request/response handling
* Services → business logic
* CRUD → database operations
* Models → database schema
* Schemas → request/response validation

---

## Project Structure

```
automotive/
├── app/
│ ├── api/
│ │ ├── v1/
│ │ │ ├── endpoints/
│ │ │ └── api.py
│ ├── core/
│ │ ├── config.py
│ │ └── security.py
│ ├── crud/
│ ├── db/
│ │ ├── base.py
│ │ └── session.py
│ ├── models/
│ ├── schemas/
│ ├── services/
│ ├── tests/
│ └── main.py
├── alembic/
├── .env
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── requirements.txt
```

---

## Coding Guidelines

### General

* Use **Python 3.11+**
* Follow **PEP8**
* Use type hints everywhere
* Keep functions small and modular

---

### FastAPI Guidelines

* Use dependency injection (`Depends`)
* Keep routes thin (no business logic inside endpoints)
* Use schemas for validation
* Group routes by feature

Example:

```python
@router.post("/appointments")
def create_appointment(data: AppointmentCreate, db: Session = Depends(get_db)):
    return appointment_service.create_appointment(db, data)
```

---

### Services Layer

* Contains all business logic
* Should NOT depend on FastAPI
* Should call CRUD and middleware

Example:

```python
def create_appointment(db, data):
    # validate
    # check availability
    # save to DB
    return crud.create_appointment(db, data)
```

---

### CRUD Layer

* Only database operations
* No business logic

---

### Models & Schemas

* Models → SQLAlchemy ORM
* Schemas → Pydantic

---

## AI Integration Guidelines

### Responsibilities of AI

* Extract intent and entities from user messages
* Generate natural language responses

### Expected AI Output Format

Always return structured JSON:

```json
{
  "intent": "book_appointment",
  "entities": {
    "date": "2026-04-08",
    "time": "15:00"
  },
  "response": "Your appointment is being scheduled."
}
```

### Rules

* Do NOT allow AI to perform business logic
* Always validate AI output in backend
* Never trust AI blindly

---

## Conversation Flow Rules

* Always check required fields before executing actions
* Ask follow-up questions if data is missing
* Maintain conversation state using Redis or DB

Example:

* Missing date → ask for date
* Missing time → ask for time

---

## Middleware Layer Guidelines

* Create adapters for external systems

* Expose unified methods like:

  * `create_customer()`
  * `create_appointment()`
  * `get_service_status()`

* Do NOT call external APIs directly from endpoints

---

## Database Guidelines

### PostgreSQL

* Store:

  * Users
  * Appointments
  * Conversation history

### Redis

* Store:

  * Session data
  * Temporary conversation state

---

## Feature Scope (MVP)

Implement only:

* SMS communication
* Appointment booking
* Missed call handling
* Basic calendar logic

Do NOT implement:

* Full CRM/DMS integration (use mock services)

---

## Testing Guidelines

* Write unit tests for:

  * Services
  * CRUD functions
* Use pytest
* Mock external APIs

---

## Security

* Use environment variables for secrets
* Validate all inputs
* Sanitize user data

---

## Docker Guidelines

* Use Docker for local development
* Include:

  * FastAPI app
  * PostgreSQL
  * Redis

---

## Important Rules

* Never mix business logic with API routes
* Never trust AI output without validation
* Always keep architecture modular
* Prefer readability over complexity

---

## Goal

Build a system that converts:
**Customer Conversations → Structured Data → Real Business Actions**
