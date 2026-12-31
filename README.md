# Payment Follow-up System

A web app that shows a business who owes money, how late they are and whom to contact first.

**Live demo:** https://payment-followup-rosy.vercel.app
**Demo login:** username `demo`, password `1234`

The first request can take about a minute, because the free server sleeps when idle. All data is made up.

![Follow-up dashboard](screenshots/dashboard.png)
![Overpayment warning](screenshots/overpayment.png)
![Call notes](screenshots/notes.png)
## Features
- Add customers and invoices
- Record part payments, with a warning before keeping an overpayment as an advance
- Follow-up list ordered by broken promises, then balance × days overdue
- Call notes and payment promises, marked Waiting, Kept or Broken
- Totals for pending money, overdue money and broken promises
- Login with hashed passwords and tokens that expire after 8 hours

## Tech stack
React (Vite), FastAPI, SQLAlchemy, PostgreSQL (SQLite locally). Hosted on Vercel, Render and Neon.

## Design choices
- Balances are calculated from payments, not stored, so deleting a wrong payment corrects them.
- Money uses `Decimal` to avoid rounding errors.
- Business rules live in the backend; the screen shows the results.

## How I used AI
I built this with Claude, which wrote most of the code. I chose the project and features, ran and tested each stage, and deployed it. Testing showed that a double click could save a payment twice, so the Save button is now disabled while saving.

## Run locally
Backend:

    python -m venv venv
    venv\Scripts\activate        # Mac/Linux: source venv/bin/activate
    pip install -r requirements.txt
    python create_user.py
    fastapi dev main.py

Frontend, in a second terminal:

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173.

## Possible improvements
Automated tests, an all-invoices screen, edit and delete buttons, user roles, a limit on login attempts and reminder messages.