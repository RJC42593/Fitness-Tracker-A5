# Fitness Tracker

Fitness Tracker is a Python web application for recording workouts, reviewing workout history, and viewing exercise progress.

## Features

- Record an exercise, date, sets, repetitions, and weight in pounds.
- Review saved workouts, newest first.
- View a graph of an exercise's recorded weights over time.
- Convert a saved workout's weight from pounds to kilograms.
- Generate an avatar with initials, colors, and an image size.
- Download workout history as a PDF report.

## Technology

Python, Flask, HTML, CSS, JavaScript, MongoDB Atlas, and Matplotlib. The main application communicates with four separate microservices through HTTP requests and responses.

## Setup on Windows

Install Python 3.12 and open PowerShell in the project folder.

Create a virtual environment:

```powershell
py -3.12 -m venv .venv
```

Install the application and microservice dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services/date-formatting/requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services/unit-conversion/requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services/avatar-generator/requirements.txt
.\.venv\Scripts\python.exe -m pip install -r services/pdf-report-generator/requirements.txt
```

For a new setup, copy `.env.example` to `.env`. If `.env` already exists, keep your existing settings.

Set `MONGODB_URI` in `.env` to your MongoDB Atlas connection string. Set `MONGODB_DB` to your database name; the default is `fitness_tracker`. In Atlas, create a database user and allow your computer's current IP address to connect.

Keep `.env` private. Do not commit database credentials to GitHub.

## Run the Project

Open five terminals in the project folder. Run one command in each terminal and leave all five running. Virtual environment activation is not required.

### Main Application - Port 5000

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --port 5000
```

### Date Formatting - Port 5001

```powershell
.\.venv\Scripts\python.exe -B services/date-formatting/app.py
```

### Unit Conversion - Port 5004

```powershell
.\.venv\Scripts\python.exe -B services/unit-conversion/app.py
```

### Avatar Generator - Port 5003

```powershell
.\.venv\Scripts\python.exe -B services/avatar-generator/app.py
```

### PDF Report Generator - Port 5011

```powershell
.\.venv\Scripts\python.exe -B services/pdf-report-generator/app.py
```

Open http://127.0.0.1:5000 in your browser. Press Ctrl+C in a terminal to stop its program.

## Microservice Integration

| Microservice | Used by the main application |
| --- | --- |
| Date Formatting | Sends workout dates to `POST /format` and displays formatted dates in Workout History. |
| Unit Conversion | Sends a saved weight to `POST /convert` and displays kilograms on the Saved Workout page. |
| Avatar Generator | Sends initials, colors, and size to `POST /avatar` and displays the returned PNG. |
| PDF Report Generator | Sends workout records to `POST /reports` and downloads the returned PDF. |

Each service runs in its own process. The main application logs its microservice requests and responses in the main application terminal. Service addresses can be changed in `.env` using the settings shown in `.env.example`.

## Using the Application

1. Select **Record Workout**, enter workout details, and save.
2. On the confirmation page, select **Show weight in kilograms** to convert the recorded weight.
3. Open **Workout History** to review records or select **Download Workout Report (PDF)**. The report includes all saved workouts, newest first, with ISO dates and weights in pounds.
4. Open **Track Exercise Progress** and select an exercise to view its graph.
5. Open **Generate Avatar**, enter one or two letters A-Z, choose different text and background colors, and generate the image. Avatars are displayed on that page and are not saved to workout records.

MongoDB Atlas stores the workouts. Its website does not need to stay open, but the application needs an internet connection and valid Atlas settings to access saved records.
