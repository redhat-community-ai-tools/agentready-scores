import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runner"))

import yaml

from generate_org_yamls import extract_github_repos


def test_extract_github_repos_groups_by_org():
    teams = [
        {
            "id": "team-a",
            "name": "Team A",
            "sources": [
                {
                    "id": "gitrepos",
                    "type": "gitrepos",
                    "config": {},
                    "repos": [
                        {"id": "r1", "type": "github", "owner": "org-x", "name": "repo-1"},
                        {"id": "r2", "type": "github", "owner": "org-x", "name": "repo-2"},
                        {"id": "r3", "type": "github", "owner": "org-y", "name": "repo-3"},
                    ],
                }
            ],
        },
        {
            "id": "team-b",
            "name": "Team B",
            "sources": [
                {
                    "id": "gitrepos",
                    "type": "gitrepos",
                    "config": {},
                    "repos": [
                        {"id": "r1dup", "type": "github", "owner": "org-x", "name": "repo-1"},
                        {"id": "r4", "type": "gitlab", "owner": "org-z", "name": "repo-4"},
                    ],
                }
            ],
        },
    ]

    result = extract_github_repos(teams)

    assert result == {
        "org-x": sorted(["repo-1", "repo-2"]),
        "org-y": ["repo-3"],
    }


def test_extract_github_repos_skips_non_gitrepos_sources():
    teams = [
        {
            "id": "team-c",
            "name": "Team C",
            "sources": [
                {"id": "jira", "type": "jira", "config": {}},
            ],
        }
    ]

    result = extract_github_repos(teams)
    assert result == {}


def test_write_org_yamls_creates_files():
    repos_by_org = {
        "my-org": ["api", "cli", "web"],
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        from generate_org_yamls import write_org_yamls

        write_org_yamls(repos_by_org, output_dir)

        yaml_path = output_dir / "my-org.yaml"
        assert yaml_path.exists()

        with open(yaml_path) as f:
            data = yaml.safe_load(f)

        assert data["org"] == "my-org"
        assert data["repos"] == ["api", "cli", "web"]
        assert "exclude" not in data


def test_write_org_yamls_adds_dotfile_exclusions():
    repos_by_org = {
        "my-org": [".github", "api", ".hidden", "cli"],
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        from generate_org_yamls import write_org_yamls

        write_org_yamls(repos_by_org, output_dir)

        with open(output_dir / "my-org.yaml") as f:
            data = yaml.safe_load(f)

        assert ".github" not in data["repos"]
        assert ".hidden" not in data["repos"]
        assert data["repos"] == ["api", "cli"]
        assert data["exclude"] == [".github", ".hidden"]


def test_write_org_yamls_preserves_example_yaml():
    repos_by_org = {"example": ["repo-a"]}

    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        existing = output_dir / "example.yaml"
        existing.write_text("# do not overwrite\norg: your-org-name\n")

        from generate_org_yamls import write_org_yamls

        write_org_yamls(repos_by_org, output_dir)

        assert existing.read_text().startswith("# do not overwrite")


def test_cli_generates_yamls_from_teams_json():
    teams = [
        {
            "id": "team-a",
            "name": "Team A",
            "sources": [
                {
                    "id": "gitrepos",
                    "type": "gitrepos",
                    "config": {},
                    "repos": [
                        {"id": "r1", "type": "github", "owner": "acme", "name": "api"},
                        {"id": "r2", "type": "github", "owner": "acme", "name": "web"},
                    ],
                }
            ],
        }
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        teams_path = Path(tmpdir) / "teams.json"
        teams_path.write_text(json.dumps(teams))

        output_dir = Path(tmpdir) / "orgs"

        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve().parent.parent / "runner" / "generate_org_yamls.py"),
                "--teams-file",
                str(teams_path),
                "--output-dir",
                str(output_dir),
            ],
            capture_output=True,
            text=True,
        )

        assert result.returncode == 0, f"stderr: {result.stderr}"
        assert (output_dir / "acme.yaml").exists()

        with open(output_dir / "acme.yaml") as f:
            data = yaml.safe_load(f)

        assert data["org"] == "acme"
        assert data["repos"] == ["api", "web"]
