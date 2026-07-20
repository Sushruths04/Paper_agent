import modal

app = modal.App("icml-repro")
image = (
    modal.Image.debian_slim()
    .pip_install("torch", "torchvision", "numpy", "scikit-learn", "matplotlib", "pandas")
)


@app.function(
    image=image,
    gpu="T4",
    timeout=7200,
    volumes={"/artifacts": modal.Volume.from_name("repro-artifacts", create_if_missing=True)},
)
def run_experiment(script: str, args: list[str]) -> dict:
    import subprocess
    import pathlib
    import time

    pathlib.Path("/tmp/exp.py").write_text(script)
    t0 = time.time()
    p = subprocess.run(
        ["python", "/tmp/exp.py", *args, "--out", "/artifacts"],
        capture_output=True,
        text=True,
        timeout=7000,
    )
    return {
        "exit_code": p.returncode,
        "stdout": p.stdout[-20000:],
        "stderr": p.stderr[-20000:],
        "duration_s": time.time() - t0,
    }


@app.local_entrypoint()
def main(script: str = "", args: str = "[]"):
    import json
    result = run_experiment.remote(script, json.loads(args))
    print(json.dumps(result, indent=2))
