# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Anyone can sign up for an activity
- Teachers can unregister students after logging in
- Anyone can view activities and participants

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Create at least one local teacher account:

   ```
   python src/create_teacher.py
   ```

   Enter the username and password when prompted. Credentials are stored as
   salted password hashes in the gitignored `src/teachers.json` file. Repeat
   the command to add another teacher.

3. Run the application from the repository root:

   ```
   uvicorn app:app --app-dir src --reload
   ```

4. Open your browser and go to:
   - Application: http://localhost:8000/
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

Click the account icon to log in. Registration is available to everyone;
removal controls appear only for teachers, and the removal API requires a
teacher session. Sessions
expire after eight hours or a server restart. They are stored in the application
process, so this setup requires a single worker. Set `SECURE_COOKIES=true` when
serving over HTTPS; the default is intended for local HTTP development.

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up for an activity                                             |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Remove a student from an activity                               |
| POST   | `/auth/login`                                                     | Log in with a JSON username and password                           |
| GET    | `/auth/session`                                                   | Check the current teacher session                                  |
| POST   | `/auth/logout`                                                    | End the current teacher session                                    |

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Identified by their email address in each participant list.

All data is stored in memory, which means data will be reset when the server restarts.
