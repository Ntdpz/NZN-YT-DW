"""Persistent queue state; all mutations are made on the Qt main thread."""
from __future__ import annotations

import json
import uuid
from yt_dw.services.downloader import resource_key

ACTIVE = {"running", "processing", "cancelling"}
TERMINAL = {"success", "error", "cancelled"}


class QueueState:
    def __init__(self, jobs=None, concurrency=2, paused=False):
        self.jobs = []
        self.concurrency = max(1, min(4, int(concurrency)))
        self.paused = bool(paused)
        for item in (jobs or [])[:500]:
            if not isinstance(item, dict) or not isinstance(item.get("request"), dict) or not item.get("id"):
                continue
            job = dict(item)
            if job.get("state") in ACTIVE:
                job.update(state="queued", progress=0, speed=None, eta=None)
            job["logs"] = job.get("logs", [])[-40:]
            self.jobs.append(job)
        # Restored work must be resumed explicitly; never start network work on launch.
        if any(j.get("state") == "queued" for j in self.jobs):
            self.paused = True

    def get(self, identifier):
        return next((job for job in self.jobs if job["id"] == identifier), None)

    @staticmethod
    def signature(request):
        value = {k: v for k, v in request.items() if k != "job_id"}
        value["url"] = resource_key(value["url"])
        return json.dumps(value, sort_keys=True)

    def add(self, requests):
        signatures = {self.signature(j["request"]) for j in self.jobs if j["state"] not in TERMINAL}
        new = []
        for request, title in requests:
            signature = self.signature(request)
            if signature in signatures:
                continue
            if len(self.jobs) >= 500:
                raise ValueError("คิวเก็บได้สูงสุด 500 งาน ล้างงานที่เสร็จแล้วก่อน")
            signatures.add(signature)
            identifier = uuid.uuid4().hex
            job = {"id": identifier, "title": title or request["url"], "request": dict(request, job_id=identifier),
                   "state": "queued", "progress": 0, "speed": None, "eta": None,
                   "logs": [], "files": [], "error": ""}
            self.jobs.append(job)
            new.append(job)
        return new

    def eligible(self):
        if self.paused:
            return []
        running = [j for j in self.jobs if j["state"] in ACTIVE]
        slots = self.concurrency - len(running)
        keys = {resource_key(j["request"]["url"]) for j in running}
        result = []
        for job in self.jobs:
            if slots <= 0:
                break
            key = resource_key(job["request"]["url"])
            if job["state"] == "queued" and key not in keys:
                result.append(job)
                keys.add(key)
                slots -= 1
        return result

    def move(self, identifier, direction):
        queued = [j for j in self.jobs if j["state"] == "queued"]
        job = self.get(identifier)
        if job not in queued:
            return
        index = queued.index(job)
        target = index + (-1 if direction == "up" else 1)
        if 0 <= target < len(queued):
            a, b = self.jobs.index(job), self.jobs.index(queued[target])
            self.jobs[a], self.jobs[b] = self.jobs[b], self.jobs[a]

    def snapshot(self):
        return {"jobs": self.jobs, "paused": self.paused, "concurrency": self.concurrency}
