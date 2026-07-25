# Crowd Monitoring System

Crowd Monitoring System is a computer-vision project for detecting, monitoring, and reporting crowd density from video sources. It uses Python, Flask, OpenCV, YOLO/Ultralytics, Socket.IO, and reporting libraries to support real-time monitoring and analysis.

> Repository note: the current repository name is `crowd_monitering`. Rename it to `crowd-monitoring` in GitHub settings to fix the spelling and improve recruiter presentation.

## Features

- Real-time crowd detection using OpenCV and YOLO/Ultralytics
- Flask-based web interface/API foundation
- Socket.IO support for live updates
- Density and activity analysis with NumPy, pandas, scikit-learn, matplotlib, and seaborn
- PDF/report generation support with ReportLab and Pillow
- System monitoring support through psutil and scheduled tasks

## Tech Stack

| Area | Tools |
| --- | --- |
| Backend | Python, Flask, Flask-SocketIO |
| Computer Vision | OpenCV, Ultralytics YOLO |
| Data/ML | NumPy, pandas, scikit-learn |
| Reporting | ReportLab, matplotlib, seaborn, Pillow |
| Operations | schedule, psutil |

## Setup

```bash
git clone https://github.com/crackyyytech/crowd_monitering.git
cd crowd_monitering
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

For macOS/Linux, activate with `source venv/bin/activate`.

## Suggested Run Flow

Because this repository may contain multiple scripts or app entry points, start by checking for the main Flask or Python entry file, then run it with Python. Common patterns are:

```bash
python app.py
python main.py
python run.py
```

## Project Value

This project is useful as a computer-vision portfolio piece because it demonstrates object detection, real-time updates, operational monitoring, and automated reporting in one system.

## Recruiter Polish Checklist

- Add screenshots of detection output and dashboard views
- Add a short demo video or GIF
- Add sample input/output images with privacy-safe test media
- Add a clear main command after confirming the entry point
- Rename the repository to `crowd-monitoring`

## License

Add a license before using this project in production or publishing it for reuse.
