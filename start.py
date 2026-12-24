"""Local Windows setup for Ajna. Run with Python 3.11 or newer."""
import argparse, os, sys, shutil, subprocess as sp, time, socket, urllib.request, json, secrets
from pathlib import Path

root = Path(__file__).resolve().parent
back = root / "backend"
home = Path.home() / "AppData/Local/AjnaLocal"
py = home / "venv/Scripts/python.exe"
programs = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
children = []

def run(*args, cwd=root):
    sp.run(list(map(str,args)), cwd=cwd, check=True)

def start(*args, cwd=root):
    p = sp.Popen(list(map(str,args)), cwd=cwd)
    children.append(p)
    return p

def find(name):
    if name == "mongod":
        paths = sorted(programs.glob("MongoDB/Server/*/bin/mongod.exe"), reverse=True)
        return shutil.which("mongod.exe") or next(iter(paths), None)

def check():
    for p in children:
        if p.poll() is not None:
            raise RuntimeError(f"{p.args[0]} exited with code {p.returncode}")

def wait_http(url, api=False):
    for _ in range(90):
        check()
        try:
            with urllib.request.urlopen(url,timeout=2) as r:
                if api and json.load(r).get("database") != "ok":
                    raise RuntimeError("Unexpected health response")
                return
        except OSError:
            time.sleep(1)
    raise RuntimeError("No response from "+url)

def main():
    if sys.version_info < (3,11) or not (back/"pyproject.toml").exists():
        raise RuntimeError("Requires Python 3.11+ and the extracted Ajna folder")
    if not (root/"web/index.html").is_file():
        raise RuntimeError("Missing web build. Extract the complete archive.")
    os.environ.update(PYTHONPATH=str(back/"src"),HF_HUB_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",DO_NOT_TRACK="1",TRANSFORMERS_OFFLINE="1")
    parser = argparse.ArgumentParser(description="Run Ajna on this computer")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check app imports and web assets without starting services")
    mode.add_argument("--check-models", action="store_true", help="Check optional offline models separately")
    mode.add_argument("--setup", action="store_true", help="Install core dependencies and exit")
    mode.add_argument("--install-models", action="store_true", help="Install speech, NLP, vision and acoustic packages without weights")
    mode.add_argument("--install-speaker", action="store_true", help="Install optional speaker pipeline dependencies without weights")
    mode.add_argument("--create-admin", action="store_true", help="Provision a local administrator")
    mode.add_argument("--check-coaching", action="store_true", help="Test local Ollama with synthetic text")
    args = parser.parse_args()
    if args.check_coaching:
        if not py.is_file():
            raise RuntimeError("Run python start.py --setup first.")
        raise SystemExit(sp.call([str(py), "-B", str(root/"tools/check_coaching.py")]))
    if args.check or args.check_models:
        if not py.is_file():
            raise RuntimeError("Missing environment. Run python start.py --setup first.")
        run(py, "-B", root/"check_runtime.py", *(["--models"] if args.check_models else []))
        if not find("mongod"):
            raise RuntimeError("MongoDB Community Server not found")
        print("MongoDB executable found. Live connectivity is checked on launch.")
        return
    home.mkdir(exist_ok=True, parents=True)
    install = args.setup or args.install_models or args.install_speaker
    if not py.is_file() or install:
        if not py.is_file():
            run(sys.executable, "-m", "venv", home/"venv")
        extras = "dev,capture,nlp,vision,acoustics" if args.install_models else "dev,diarization" if args.install_speaker else "dev"
        run(py, "-m", "pip", "install", f".[{extras}]", cwd=back)
        run(py, "-m", "pip", "check")
        if args.install_models or args.install_speaker:
            print("Packages installed. See models/README.md for required offline weights and configuration.")
        if install:
            return
    run(py, "-B", root/"check_runtime.py")
    for port in (8000,5173,27027):
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1",port)) == 0:
                raise RuntimeError(f"Port {port} in use. Stop any existing Ajna instance first.")
    os.environ.update(MONGODB_URI="mongodb://127.0.0.1:27027",MONGODB_DB_NAME="ajna_local",
                      JWT_SECRET_KEY=secrets.token_urlsafe(48))

    mongo = find("mongod")
    if not mongo:
        raise RuntimeError("Install MongoDB Community Server first.")
    db = home/"database"
    db.mkdir(exist_ok=True)
    start(mongo,"--dbpath",db,"--bind_ip","127.0.0.1","--port","27027","--logpath",home/"mongo.log","--logappend")
    run(py,"-c","import pymongo,os; c=pymongo.MongoClient(os.environ['MONGODB_URI'],serverSelectionTimeoutMS=45000); c.admin.command('ping')")
    check()
    if args.create_admin:
        run(py,"-B","-m","eval_engine.provision_staff","admin")
        return
    staff = sp.check_output([str(py), "-B", "-c",
        "import os,pymongo; db=pymongo.MongoClient(os.environ['MONGODB_URI'],serverSelectionTimeoutMS=5000)[os.environ['MONGODB_DB_NAME']]; print(db.users.count_documents({'role':'evaluator','is_active':True},limit=1))"],
        text=True).strip()
    if staff == "0":
        print("Create a local evaluator login. Use a new password with at least 12 characters.")
        run(py,"-m","eval_engine.provision_staff","evaluator")
    start(py,"-B","-m","uvicorn","eval_engine.main:app","--host","127.0.0.1","--port","8000","--no-access-log")
    wait_http("http://127.0.0.1:8000/health",True)
    start(py,"-B","-m","http.server","5173","--bind","127.0.0.1",cwd=root/"web")
    wait_http("http://localhost:5173")
    print("Ajna ready at http://localhost:5173. Keep this window open. Press Ctrl+C to stop.")
    os.startfile("http://localhost:5173")
    while True:
        check()
        time.sleep(2)

def run_app():
    try:
        main()
    except (RuntimeError, OSError, sp.CalledProcessError) as exc:
        print("Ajna could not start.", exc, file=sys.stderr)
        raise SystemExit(1)
    except KeyboardInterrupt:
        print("Stopping Ajna")
    finally:
        for proc in reversed(children):
            if proc.poll() is None:
                if "mongod.exe" in str(proc.args[0]).lower():
                    sp.run([str(py),"-c","import pymongo,os; pymongo.MongoClient(os.environ['MONGODB_URI'],serverSelectionTimeoutMS=3000).admin.command('shutdown',force=False)"],stderr=sp.DEVNULL)
                else:
                    proc.terminate()

if __name__ == "__main__":
    run_app()
