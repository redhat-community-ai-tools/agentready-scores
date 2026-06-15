#!/usr/bin/env python3
"""Generate per-org YAML config files for devlake-agentready-scores from teams.json."""
import argparse
import json
from pathlib import Path

import yaml


def extract_github_repos(teams: list[dict]) -> dict[str, list[str]]:
    """Extract GitHub repos from teams data, grouped by org, deduplicated and sorted."""
    repos_by_org: dict[str, set[str]] = {}
    for team in teams:
        for source in team.get("sources", []):
            if source.get("type") != "gitrepos":
                continue
            for repo in source.get("repos", []):
                if repo.get("type") != "github":
                    continue
                org = repo["owner"].lower()
                name = repo["name"]
                repos_by_org.setdefault(org, set()).add(name)
    return {org: sorted(repos) for org, repos in sorted(repos_by_org.items())}


def write_org_yamls(repos_by_org: dict[str, list[str]], output_dir: Path) -> list[Path]:
    """Write one YAML file per org. Returns list of written file paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []

    for org, repos in repos_by_org.items():
        yaml_path = output_dir / f"{org}.yaml"
        if yaml_path.exists() and yaml_path.name == "example.yaml":
            continue

        dotfiles = sorted(r for r in repos if r.startswith("."))
        clean_repos = sorted(r for r in repos if not r.startswith("."))

        data: dict = {"org": org, "repos": clean_repos}
        if dotfiles:
            data["exclude"] = dotfiles

        with open(yaml_path, "w") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)

        written.append(yaml_path)

    return written


def main():
    parser = argparse.ArgumentParser(
        description="Generate per-org YAML configs for agentready-scores from teams.json"
    )
    parser.add_argument(
        "--teams-file",
        type=Path,
        default=Path("teams.json"),
        help="Path to teams.json (default: teams.json)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("runner/orgs"),
        help="Output directory for YAML files (default: runner/orgs/)",
    )
    args = parser.parse_args()

    with open(args.teams_file) as f:
        teams = json.load(f)

    repos_by_org = extract_github_repos(teams)
    print(f"Found {sum(len(r) for r in repos_by_org.values())} repos across {len(repos_by_org)} orgs")

    written = write_org_yamls(repos_by_org, args.output_dir)
    print(f"Wrote {len(written)} YAML files to {args.output_dir}")

    for path in written:
        print(f"  {path.name}")


if __name__ == "__main__":
    main()
