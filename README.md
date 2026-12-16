# VI-Learn (Accessible Micro-Learning + Adaptive Feedback)

VI-Learn is a MERN stack university-level Software Engineering project for visually impaired learners. It follows **strict MVC architecture** on the backend and uses **React + Vite + TailwindCSS + DaisyUI** on the frontend.

The system supports course discovery, enrollment, chunk-based lessons, accessibility preferences, quiz guidance, rule-based adaptation, and interaction logging.

## Academic Fit

- Architecture: **MVC**
- Complexity: **lower-to-moderate**, suitable for a university course
- Authentication exists for real system access, but it is **not counted** as a project feature
- The project includes **32 counted functional features** excluding login and registration

## Counted Features (Login/Registration Excluded)

### A) Course Discovery & Enrollment
1. Browse course list
2. Filter courses by topic
3. Filter courses by difficulty
4. Search courses by keyword
5. View course details
6. Enroll in a course
7. Show enrolled courses on dashboard

### B) Course Participation & Progress
8. View lesson list under a course
9. Read lesson content in chunks/sections
10. Start/continue lesson progress
11. Save last visited chunk/section
12. Mark lesson completed
13. Track per-course progress
14. Show completed vs remaining lessons
15. Show progress summary on dashboard

### C) Accessibility
16. Keyboard-only navigation
17. Skip-to-content link
18. ARIA labels/landmarks
19. High contrast mode
20. Font scale slider
21. Reading focus mode

### D) Audio/TTS
22. Read aloud via browser Web Speech API
23. Speech rate control
24. Repeat last paragraph/explanation

### E) Quiz & Guidance
25. MCQ quiz per lesson
26. Timer + response time capture
27. Hints after wrong attempts (>= 2 wrong attempts)
28. Quiz summary with accuracy, attempts, and response time

### F) Adaptation + Logging
29. Rule-based adaptation engine
30. Silence/inactivity detection
31. Interaction logging
32. Performance/analytics dashboard

## Tech Stack

- Frontend: React (Vite), TailwindCSS, DaisyUI
- Backend: Node.js, Express REST API
- Database: MongoDB Local, Mongoose
- Auth: JWT access token + bcrypt password hashing
- Testing: Postman-friendly REST routes

## MVC Structure

### Server
- **Models**: `server/src/models/*`
- **Controllers**: `server/src/controllers/*`
- **Routes**: `server/src/routes/*`
- **Middleware**: `server/src/middleware/*`
- **Config**: `server/src/config/db.js`

### Client
- **Views**: `client/src/pages/*` and `client/src/components/*`

## Project Structure

```text
VI-Learn/
├── README.md
├── .gitignore
├── package.json
├── server
│   ├── .env.example
│   ├── package.json
│   └── src
│       ├── app.js
│       ├── server.js
│       ├── config/
│       ├── controllers/
│       ├── middleware/
│       ├── models/
│       ├── routes/
│       └── utils/seed.js
└── client
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    └── src
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── context/
        ├── lib/
        ├── components/
        └── pages/
```

## Exact Local Setup Commands

### 1) Start local MongoDB

Create a local database folder once:

```bash
mkdir -p mongodb-data
```

Start MongoDB locally in one terminal:

```bash
mongod --dbpath ./mongodb-data
```

> This assumes MongoDB Community Server is already installed and `mongod` is available in your PATH.

### 2) Clone / open the project folder and install dependencies

From the project root:

```bash
npm install
npm run install:all
```

### 3) Create the server environment file

```bash
cp server/.env.example server/.env
```

### 4) Seed the database

```bash
npm run seed
```

### 5) Start server and client together

```bash
npm run dev
```

### 6) Or start them separately

Server:

```bash
npm run dev:server
```

Client:

```bash
npm run dev:client
```

## Default URLs

- Client: `http://localhost:5173`
- Server API: `http://localhost:5000/api/v1`

## Demo Accounts

- Admin: `admin@vilearn.com / Admin@123`
- Student: `student@vilearn.com / Student@123`

## Seed Data Included

- 3 courses
- 5 lessons total across the platform
- 3 quiz questions per lesson
- easy / medium / hard difficulty examples
- seeded enrollment and progress for the student account
- sample quiz attempts and interaction logs for dashboard testing

## Backend API Routes

Base URL: `/api/v1`

### Auth
- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`

### Settings
- `GET /users/me/settings`
- `PUT /users/me/settings`

### Courses
- `GET /courses?search=&topic=&difficulty=&category=`
- `GET /courses/:courseId`
- `POST /courses`
- `PUT /courses/:courseId`
- `DELETE /courses/:courseId`
- `POST /courses/:courseId/enroll`
- `GET /users/me/courses`

### Lessons
- `GET /lessons?courseId=`
- `GET /lessons/:lessonId`
- `POST /lessons`
- `PUT /lessons/:lessonId`
- `DELETE /lessons/:lessonId`
- `PUT /lessons/:lessonId/progress`

### Quiz
- `GET /lessons/:lessonId/questions`
- `POST /lessons/:lessonId/attempts`

### Logs
- `POST /logs`

### Adaptation
- `POST /adapt/recommend`

### Dashboard
- `GET /dashboard/summary`
- `GET /dashboard/course/:courseId`
- `GET /dashboard/lesson/:lessonId`

### Admin Extras for Quiz CRUD
- `POST /lessons/:lessonId/questions`
- `PUT /questions/:questionId`
- `DELETE /questions/:questionId`

## Rule-Based Adaptation Logic

Implemented exactly as requested:

- if `silenceMs >= 10000` -> `SPEECH_VIBRATE`
- or `VIBRATE_ONLY` if TTS is disabled and vibration is enabled
- else if `wrongStreak >= 2` -> `REPEAT`
- else if `avgResponseTimeMs >= 8000` -> `SLOW` with `speechRate = 0.85`
- else -> `NORMAL` with `speechRate = 1.0`

The server also logs `ADAPT_ACTION` to `InteractionLog`.

## Accessibility Highlights

- Keyboard-friendly forms and buttons
- Visible focus styling
- Skip-to-content link
- ARIA labels and landmarks
- `aria-live` success/error feedback
- High contrast mode stored in DB
- Font scale stored in DB
- Reading focus mode stored in DB
- TTS via browser Web Speech API
- Vibration API fallback message: `"Vibration not supported"`

## Postman Testing Guide

Set the Postman environment variable:

- `baseUrl = http://localhost:5000/api/v1`

After login, save the returned token as:

- `token = <JWT_TOKEN>`

Use this header for protected routes:

```http
Authorization: Bearer {{token}}
```

### 1) Login as student
**POST** `{{baseUrl}}/auth/login`

```json
{
  "email": "student@vilearn.com",
  "password": "Student@123"
}
```

### 2) Get current user profile
**GET** `{{baseUrl}}/auth/me`

Header:
```http
Authorization: Bearer {{token}}
```

### 3) Get student settings
**GET** `{{baseUrl}}/users/me/settings`

Header:
```http
Authorization: Bearer {{token}}
```

### 4) Update accessibility settings
**PUT** `{{baseUrl}}/users/me/settings`

Header:
```http
Authorization: Bearer {{token}}
```

Body:
```json
{
  "ttsEnabled": true,
  "speechRate": 0.9,
  "highContrast": true,
  "fontScale": 1.2,
  "vibrationEnabled": true,
  "focusMode": true
}
```

### 5) Browse courses with filters
**GET** `{{baseUrl}}/courses?search=screen&topic=Assistive%20Technology&difficulty=easy&category=Digital`

### 6) Enroll in a course
**POST** `{{baseUrl}}/courses/<COURSE_ID>/enroll`

Header:
```http
Authorization: Bearer {{token}}
```

### 7) Save lesson progress
**PUT** `{{baseUrl}}/lessons/<LESSON_ID>/progress`

Header:
```http
Authorization: Bearer {{token}}
```

Body:
```json
{
  "completed": false,
  "lastChunkIndex": 1
}
```

### 8) Submit a quiz attempt
**POST** `{{baseUrl}}/lessons/<LESSON_ID>/attempts`

Header:
```http
Authorization: Bearer {{token}}
```

Body:
```json
{
  "questionId": "<QUESTION_ID>",
  "selectedOption": "b",
  "responseTimeMs": 8450,
  "attemptNo": 2,
  "hintUsed": true,
  "repeatRequested": false
}
```

### 9) Ask for an adaptive recommendation
**POST** `{{baseUrl}}/adapt/recommend`

Header:
```http
Authorization: Bearer {{token}}
```

Body:
```json
{
  "lessonId": "<LESSON_ID>",
  "recentAccuracy": 50,
  "avgResponseTimeMs": 9000,
  "wrongStreak": 2,
  "silenceMs": 10000,
  "repeatCount": 1
}
```

### 10) Log an interaction event
**POST** `{{baseUrl}}/logs`

Header:
```http
Authorization: Bearer {{token}}
```

Body:
```json
{
  "lessonId": "<LESSON_ID>",
  "eventType": "PAGE_VIEW",
  "eventValue": {
    "route": "/lessons/<LESSON_ID>"
  },
  "clientTs": "2026-03-16T10:00:00.000Z"
}
```

### 11) View dashboard summary
**GET** `{{baseUrl}}/dashboard/summary`

Header:
```http
Authorization: Bearer {{token}}
```

### 12) Create a course as admin
First login as admin and replace `{{token}}` with the admin token.

**POST** `{{baseUrl}}/courses`

Header:
```http
Authorization: Bearer {{token}}
```

Body:
```json
{
  "title": "Audio Navigation Foundations",
  "description": "A short admin-created course for testing.",
  "topic": "Assistive Technology",
  "difficulty": "easy",
  "category": "Practice",
  "estimatedMinutes": 12
}
```

## Notes for Viva / Grading

- Authentication is implemented, but it is **not counted** as a project feature.
- The server demonstrates **clear MVC separation**:
  - controllers contain business logic
  - models define database schema
  - routes define endpoints
  - middleware handles auth, roles, validation, and errors
- No package automatically implements the core learning features:
  - adaptation logic is written manually
  - TTS uses the native browser Web Speech API
  - vibration uses the native browser Vibration API
  - progress logic, quiz logic, and logging are implemented manually
