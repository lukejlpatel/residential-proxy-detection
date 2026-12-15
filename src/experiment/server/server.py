from fastapi import FastAPI
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
import uvicorn
import os
import threading
import subprocess
import time
import socket
import signal
import pandas as pd
from random import randint
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, WebDriverException

task = None
threads = []
experiment_id = None
procs = []         
stop_flags = []    
timers = []

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"ready": True}


class Capture(BaseModel):
    urls: List[str]
    experiment_id: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    filename: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    duration: Optional[int] = Field(default=None, gt=0)


class RunClient(Capture):
    proxy: str


def schedule_auto_terminate(seconds: int):
    if seconds and seconds > 0:
        t = threading.Timer(seconds, terminate_all)
        t.daemon = True
        t.start()
        timers.append(t)

@app.post("/run-direct")
async def run_direct(req: Capture):
    global threads, task, experiment_id
    if threads:
        return {"status": f"task already running: {task}"}

    thread_selenium = run_selenium_loop(req.experiment_id, req.urls, req.filename)
    thread_tcpdump = run_tcpdump(req.experiment_id, req.filename)
    threads.append(thread_selenium)
    threads.append(thread_tcpdump)
    task = "run_direct"
    experiment_id = req.experiment_id
    
    if req.duration:
        schedule_auto_terminate(req.duration)
        return {"status": "selenium and tcpdump started", "experiment_id": req.experiment_id, "auto_terminate_in_seconds": req.duration}
    
    return {"status": "selenium and tcpdump started", "experiment_id": req.experiment_id}

@app.post("/run-client")
async def run_client(req: RunClient):
    global threads, task, experiment_id
    if threads:
        return {"status": f"task already running: {task}"}
    
    thread_selenium = run_selenium_loop(req.experiment_id, req.urls, req.filename, req.proxy)
    threads.append(thread_selenium)
    task = "run_client"
    experiment_id = req.experiment_id
    
    if req.duration:
        schedule_auto_terminate(req.duration)
        return {"status": "selenium started with proxy", "experiment_id": req.experiment_id, "auto_terminate_in_seconds": req.duration}
    
    return {"status": "selenium started with proxy", "experiment_id": req.experiment_id}

@app.post("/run-proxy")
async def run_proxy(req: Capture):
    global threads, task, experiment_id
    if threads:
        return {"status": f"task already running: {task}"}
    
    thread_selenium = run_selenium_loop(req.experiment_id, req.urls, req.filename)
    threads.append(thread_selenium)
    thread_tcpdump = run_tcpdump(req.experiment_id, req.filename)
    threads.append(thread_tcpdump)
    task = "run_proxy"
    experiment_id = req.experiment_id

    if req.duration:
        schedule_auto_terminate(req.duration)
        return {"status": "tcpdump started", "experiment_id": req.experiment_id, "auto_terminate_in_seconds": req.duration}

    return {"status": "tcpdump started"}

@app.post("/terminate")
def terminate_all():
    global threads, task, experiment_id, procs, stop_flags
    for ev in stop_flags:
        ev.set()

    # cancel any pending auto-terminate timers
    try:
        for t in timers:
            try:
                t.cancel()
            except Exception:
                pass
    finally:
        timers.clear()

    for thread in threads:
        if thread.is_alive():
            thread.join(timeout=3)

    for p in procs:
        if p and (p.poll() is None):
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except Exception:
                try:
                    p.terminate()
                except Exception:
                    pass
            try:
                p.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass

    output = f"All tasks terminated: {task}, {experiment_id}" if task else "No tasks to terminate"

    # clear trackers
    threads.clear()
    procs.clear()
    stop_flags.clear()
    task = None
    experiment_id = None

    return {"status": output}   

def run_tcpdump(experiment_id: str, filename: str) -> threading.Thread:
    base_dir = os.path.join("/mnt/data", experiment_id)
    os.makedirs(base_dir, exist_ok=True)
    output_path = os.path.join(base_dir, filename + ".pcap")

    def run_tcpdump():
        proc = subprocess.Popen(
            ["tcpdump", "-i", "any", "-s", "2048", "-w", output_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            preexec_fn=os.setsid  # start a new process group so we can kill it cleanly
        )
        procs.append(proc)
        proc.wait()

    thread = threading.Thread(target=run_tcpdump, daemon=True)
    thread.start()
    
    return thread

def run_selenium_loop(experiment_id: str, urls: List[str], filename: str, proxy: str = None) -> threading.Thread:
    stop_flag = threading.Event()
    stop_flags.append(stop_flag)

    def visit_loop():
        base_dir = os.path.join("/mnt/data", experiment_id)
        os.makedirs(base_dir, exist_ok=True)
        log_path = os.path.join(base_dir, f"{filename}.csv")

        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        if proxy and proxy != "none":
            chrome_options.add_argument(f'--proxy-server={proxy}')

        hostname = socket.gethostname()
        ip_address = socket.gethostbyname(hostname)
        logs = []

        while not stop_flag.is_set():
            driver = None
            try:
                driver = webdriver.Chrome(options=chrome_options)
                for url in urls:
                    if stop_flag.is_set():
                        break
                    try:
                        start_time = time.strftime('%Y-%m-%d %H:%M:%S')
                        driver.get(url)
                        logs.append({
                            "timestamp": start_time,
                            "hostname": hostname,
                            "ip": ip_address,
                            "proxy": proxy or "none",
                            "url": url
                        })
                        if proxy:
                            time.sleep(randint(5, 40))
                        else:
                            time.sleep(randint(1, 10)) 
                    except (TimeoutException, WebDriverException) as e:
                        print(f"[{experiment_id}] Failed to load {url}: {e}")
            except Exception as e:
                print(f"[{experiment_id}] Browser init error: {e}")
                time.sleep(5)
            finally:
                if driver is not None:
                    try:
                        driver.quit()
                    except Exception:
                        pass

            # Save logs on each loop to avoid data loss
            if logs:
                df = pd.DataFrame(logs)
                df.to_csv(log_path, mode='a', index=False, header=not os.path.exists(log_path))
                logs = []

    thread = threading.Thread(target=visit_loop, daemon=True)
    thread.start()

    return thread

if __name__ == "__main__":
    # Only the agent account can traverse this directory.
    os.umask(0o077)
    runtime = Path.home() / ".thesis-agent"
    runtime.mkdir(mode=0o700, exist_ok=True)
    runtime.chmod(0o700)
    uvicorn.run(app, uds=str(runtime / "agent.sock"), proxy_headers=False)
