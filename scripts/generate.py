#!/usr/bin/env python3
# Group staging and two native manifests require filesystem operations beyond a mise task.
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GROUPS = {'public': 'skills'}
VERSION = '1.1.2'

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")

entries = []
with tempfile.TemporaryDirectory(prefix=".build-", dir=ROOT) as temporary:
    stage = Path(temporary)
    for group, source in GROUPS.items():
        skills = ROOT / source
        work = stage / group
        inputs = work / "input" / "skills"
        inputs.mkdir(parents=True)
        # Never distribute ignored personal settings, caches or local credentials.
        paths = subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", source],
            cwd=ROOT,
        ).decode().split("\0")
        for name in sorted(set(paths) - {""}):
            file = ROOT / name
            if file.is_symlink():
                raise ValueError(f"Symlink is not a skill source: {name}")
            if not file.is_file():
                continue
            destination = inputs / file.relative_to(skills)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, destination)
        if not list(inputs.glob("*/SKILL.md")):
            continue
        write_json(work / "rulesync.jsonc", {
            "targets": {"claudecode": ["skills"], "codexcli": ["skills"]},
            "inputRoots": ["input"], "global": False, "delete": False,
        })
        subprocess.run(["rulesync", "generate"], cwd=work, check=True)
        for target, harness in [("claude", ".claude"), ("codex", ".agents")]:
            plugin = f"{group}-{target}"
            destination = stage / "plugins" / plugin
            shutil.copytree(work / harness / "skills", destination / "skills")
            write_json(destination / ".claude-plugin" / "plugin.json", {
                "name": f"ryo-skills-{plugin}", "version": VERSION,
                "description": f"{group} skills for {target}; local tools may be required",
                "author": {"name": "ryo246912"},
            })
            entries.append({"name": f"ryo-skills-{plugin}", "source": f"./plugins/{plugin}",
                            "description": f"{group} skills for {target}", "version": VERSION})
    # Every group is generated successfully before replacing checked-in packages.
    destination = ROOT / "plugins"
    if destination.exists():
        shutil.rmtree(destination)
    if (stage / "plugins").exists():
        shutil.copytree(stage / "plugins", destination)
    write_json(ROOT / ".claude-plugin" / "marketplace.json", {
        "name": 'ryo-skills', "owner": {"name": "ryo246912"}, "plugins": entries,
    })
