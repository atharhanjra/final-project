# IS601 Final Project: FastAPI Calculator

By Athar Hanjra

This is my FastAPI calculator app from the earlier modules. Users can register, log in,
and save their own calculations. For the final project I added a profile page where you
can change your username, email, and password. I also added a stats section to the
dashboard.

GitHub: https://github.com/atharhanjra/final-project
Docker Hub: https://hub.docker.com/r/atharhanjra/final-project

## Features

From earlier modules:
- Register and log in (bcrypt password hashing, JWT login tokens)
- BREAD for calculations (Browse, Read, Edit, Add, Delete)
- Users can only see and change their own calculations
- Pages: /register, /login, /dashboard

New for the final project:
- Profile page at /profile that shows your username, email, and join date
- Update your username and email (you can't use one that's already taken)
- Change your password. You have to enter your current password, and the new one has
  to be at least 8 characters and different from the old one. After changing it you get
  logged out and have to log in again with the new password.
- Stats on the dashboard: total calculations, count of each type, average result, and
  most used operation. They update when you add, edit, or delete a calculation.

## New Routes

These all need the JWT in the header (`Authorization: Bearer <token>`).

- `GET /users/me` - get your profile
- `PUT /users/me` - update username and email
- `POST /users/me/password` - change password
- `GET /calculations/stats` - stats for your calculations

Change password example:

```json
POST /users/me/password
{"current_password": "secret123", "new_password": "newsecret456"}
```

Returns `{"message": "Password changed successfully"}`. If the current password is
wrong it returns 400 with `"Current password is incorrect"`.

Stats example response:

```json
{
  "total": 3,
  "by_type": {"Add": 2, "Sub": 0, "Multiply": 0, "Divide": 1},
  "average_result": 7.5,
  "most_used": "Add"
}
```

## Security

- Passwords are stored as bcrypt hashes, never plain text
- You need your current password to set a new one
- JWT tokens expire after 30 minutes
- The user is taken from the token, not the request body, so you can only change your
  own account and calculations
- Inputs are checked in the browser and again on the server with Pydantic
- Docker Hub login info is stored in GitHub secrets

## How to Run the App

1. Clone the repo:
```bash
git clone https://github.com/atharhanjra/final-project.git
cd final-project
```

2. Make a virtual environment and install the packages:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

3. Start the database (Docker Desktop needs to be open):
```bash
docker compose up -d db
```

4. Run the app:
```bash
uvicorn main:app --reload
```

5. Go to http://localhost:8000/register to make an account, then log in. After that you
can use http://localhost:8000/dashboard and http://localhost:8000/profile. The API docs
are at http://localhost:8000/docs.

## How to Run the Tests

The database needs to be running first (`docker compose up -d db`).

First time only, install the browser for Playwright:
```bash
python -m playwright install chromium
```

Run everything:
```bash
pytest
```

Or run them separately:
```bash
pytest tests/unit
pytest tests/integration
pytest tests/e2e
```

All 204 tests pass with 100% coverage.

New tests I added:
- Unit tests (`tests/unit/test_profile_and_stats.py`) for the new schemas, the
  change_password and update_user_profile functions, and the stats function
- Integration tests (`tests/integration/test_profile_routes.py`) for the profile,
  password, and stats routes with the real database, including duplicate usernames,
  wrong passwords, and missing tokens
- Playwright tests (`tests/e2e/test_profile_ui.py`) for updating the profile, changing
  the password and logging back in, and the stats. There are also negative tests like
  passwords that don't match, a password that's too short, the wrong current password,
  and not being logged in.

## Testing in Swagger

1. Go to http://localhost:8000/docs
2. Register a user with `POST /users/register`
3. Log in with `POST /users/login` and copy the access_token
4. Click Authorize at the top and paste the token
5. Now you can try `PUT /users/me`, `POST /users/me/password`, and `GET /calculations/stats`

## Docker

Pull the image:
```bash
docker pull atharhanjra/final-project:latest
```

Run it (start the database first with `docker compose up -d db`):
```bash
docker run -p 8000:8000 -e DATABASE_URL=postgresql://postgres:postgres@host.docker.internal:5432/fastapi_db atharhanjra/final-project:latest
```

## CI/CD

GitHub Actions runs `.github/workflows/test.yml` on every push to main. It has 3 jobs:

1. test: starts PostgreSQL and runs the unit, integration, and Playwright tests
2. security: builds the Docker image and scans it with Trivy
3. deploy: if the tests pass, logs in to Docker Hub using the repo secrets and pushes the
   image as `atharhanjra/final-project:latest` and with the commit id as a tag

## Database

I didn't need Alembic for this. The profile feature uses the columns already in the
users table, and the stats are calculated from the calculations table, so nothing new
was added to the database. The tables get created when the app starts.

## Screenshots

Screenshots are in the `screenshots` folder: dashboard stats, profile update, password
change, old password failing, logging in with the new password, the new routes in
Swagger, pytest results, GitHub Actions, and Docker Hub.

## Reflection

For my final project I added a User Profile and Password Change feature to my FastAPI
calculator, plus a stats section on the dashboard. Users can now update their username
and email and change their password from a new profile page. The stats show how many
calculations they have, how many of each type, the average result, and which operation
they use most.

The biggest thing I learned was how to think about security for a feature like this.
Changing a password needs the current password, the new one is hashed with bcrypt, and
the user can only change their own account because the user comes from the JWT. I also
learned that route order matters in FastAPI. My /calculations/stats route had to go
above /calculations/{id} or "stats" would be read as an id.

Testing took the most time. I wrote unit tests for the schemas and functions,
integration tests with PostgreSQL, and Playwright tests for normal use and for mistakes
like mismatched passwords. Seeing all 204 tests pass and the pipeline push to Docker Hub
felt like a good way to finish the course.