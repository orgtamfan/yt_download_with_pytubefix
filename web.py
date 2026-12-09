#!/usr/bin/env python3
"""Local web interface for the YouTube downloader."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from yt import DEFAULT_OUTPUT_DIR, ensure_output_dir, extract_urls, normalize_quality, process_url, setup_logging

app = Flask(__name__)
jobs: dict[str, "DownloadJob"] = {}


@dataclass
class DownloadJob:
    status: str = "queued"
    progress: float = 0
    message: str = "Queued"
    errors: list[str] = field(default_factory=list)


def run_job(job: DownloadJob, urls: list[str], mode: str, quality: str, video_format: str, output_dir: Path, overwrite: bool) -> None:
    job.status = "running"
    ensure_output_dir(output_dir)
    setup_logging(output_dir / "downloader.log")
    total = len(urls)
    for index, url in enumerate(urls, start=1):
        job.message = f"Processing video {index} of {total}"

        def update_progress(percent: float, current=index) -> None:
            job.progress = round(((current - 1) + percent / 100) / total * 100, 1)

        try:
            process_url(url, {"mp3": "1", "video": "2", "both": "3"}[mode], output_dir, quality, index, overwrite, update_progress, video_format)
        except Exception as exc:
            job.errors.append(f"Video {index}: {exc}")
    job.progress = 100
    job.status = "completed" if not job.errors else "completed_with_errors"
    job.message = "Finished" if not job.errors else "Finished with errors"


@app.get("/")
def index():
    return render_template("index.html", default_output_dir=str(DEFAULT_OUTPUT_DIR))


@app.post("/api/downloads")
def create_download():
    data = request.get_json(silent=True) or {}
    urls = extract_urls(str(data.get("urls", "")))
    mode = data.get("mode", "mp3")
    video_format = data.get("video_format", "mp4")
    if not urls:
        return jsonify(error="Enter at least one valid YouTube URL."), 400
    if mode not in {"mp3", "video", "both"}:
        return jsonify(error="Invalid download options."), 400
    if mode in {"video", "both"} and video_format not in {"avi", "mp4"}:
        return jsonify(error="Invalid video format."), 400
    try:
        quality = normalize_quality(str(data.get("quality", "480")))
        output_dir = Path(str(data.get("output_dir") or DEFAULT_OUTPUT_DIR)).expanduser()
        ensure_output_dir(output_dir)
    except (OSError, TypeError, ValueError) as exc:
        return jsonify(error=str(exc)), 400
    job_id = str(uuid.uuid4())
    job = DownloadJob()
    jobs[job_id] = job
    threading.Thread(target=run_job, args=(job, urls, mode, quality, video_format, output_dir, bool(data.get("overwrite"))), daemon=True).start()
    return jsonify(job_id=job_id), 202


@app.get("/api/downloads/<job_id>")
def get_download(job_id: str):
    job = jobs.get(job_id)
    if not job:
        return jsonify(error="Download job not found."), 404
    return jsonify(status=job.status, progress=job.progress, message=job.message, errors=job.errors)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
