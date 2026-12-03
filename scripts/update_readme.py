#!/usr/bin/env python3
"""Generate the GitHub profile README from profile.yml and public repositories."""

import argparse
from html import escape
import json
import os
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

import yaml

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"
STACK_COLORS = {
    "AI": "6D28D9",
    "Backend": "1D4ED8",
    "Cloud": "0F766E",
    "Frontend": "9D174D",
    "Languages": "334155",
}


def fetch_repos(user):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-bot"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    repos = []
    page = 1
    while True:
        params = urlencode({"per_page": 100, "sort": "pushed", "type": "owner", "page": page})
        request = Request(
            f"{API}/users/{quote(user, safe='')}/repos?{params}",
            headers=headers,
        )
        with urlopen(request, timeout=20) as response:
            repos.extend(json.load(response))
            if 'rel="next"' not in response.headers.get("Link", ""):
                return repos
        page += 1


def build_projects(cfg, repos):
    repos_by_name = {repo["full_name"].casefold(): repo for repo in repos}
    projects = []
    seen = set()

    for override in cfg.get("projects", []):
        full_name = override["repo"]
        key = full_name.casefold()
        if key in seen:
            continue
        repo = repos_by_name.get(key, {})
        projects.append({
            **override,
            "title": override.get("title") or full_name.split("/")[-1],
            "url": repo.get("html_url") or f"https://github.com/{quote(full_name)}",
            "summary": override.get("summary") or repo.get("description") or "",
        })
        seen.add(key)

    for repo in repos:
        key = repo["full_name"].casefold()
        if key in seen or repo["archived"] or "showcase" not in repo.get("topics", []):
            continue
        projects.append({
            "title": repo["name"],
            "url": repo["html_url"],
            "summary": repo.get("description") or "",
        })
        seen.add(key)

    return projects[:cfg.get("settings", {}).get("max_projects", 4)]


def badge(label, color, logo=None):
    badge_label = quote(label.replace("-", "--").replace("_", "__"), safe="")
    params = {"style": "flat-square"}
    if logo:
        params.update(logo=logo, logoColor="white")
    src = f"https://img.shields.io/badge/{badge_label}-{color}?{urlencode(params)}"
    return f'<img src="{escape(src)}" alt="{escape(label)}">'


def link(label, url):
    return f'<a href="{escape(url)}">{label}</a>'


def render_readme(cfg, projects):
    user = cfg["github"]
    profile_url = f"https://github.com/{quote(user, safe='')}"
    links = cfg.get("links", {})
    contacts = [
        ("LinkedIn", links.get("linkedin"), "0A66C2", "linkedin"),
        ("Email", f'mailto:{links["email"]}' if links.get("email") else "", "9D174D", "gmail"),
        ("Portfolio", links.get("portfolio"), "0F766E", None),
        ("Resume", links.get("resume"), "334155", None),
        ("GitHub", profile_url, "24292F", "github"),
    ]

    lines = [
        "<!-- Generated from profile.yml by scripts/update_readme.py -->",
        "",
        '<div align="center">',
        f'  <h1>{escape(cfg["name"])}</h1>',
        f'  <p><strong>{escape(cfg["headline"])}</strong></p>',
        f'  <p>{escape(cfg["tagline"])}</p>',
    ]
    if cfg.get("open_to"):
        lines.append(f'  <p><strong>{escape(cfg["open_to"])}</strong></p>')
    lines.append("  <p>")
    for label, url, color, logo in contacts:
        if url:
            lines.append(f"    {link(badge(label, color, logo), url)}")
    lines += ["  </p>", "</div>", ""]

    if projects:
        lines += ["## Featured projects", ""]
    for project in projects:
        title = link(escape(project["title"]), project["url"])
        lines += [f"<h3>{title}</h3>", ""]
        if project["summary"]:
            lines += [f'<p>{escape(project["summary"])}</p>', ""]
        if project.get("metrics"):
            lines += [f'<p><strong>{escape(project["metrics"])}</strong></p>', ""]
        if project.get("stack"):
            stack = " · ".join(f"<code>{escape(tech)}</code>" for tech in project["stack"])
            lines += [f"<p>{stack}</p>", ""]
        if project.get("live"):
            lines += [f'<p>{link("Try the live demo", project["live"])}</p>', ""]
        if project.get("highlights") or project.get("demo"):
            lines += ["<details>", "  <summary>Implementation details</summary>", ""]
            if project.get("highlights"):
                lines.append("  <ul>")
                lines.extend(f"    <li>{escape(item)}</li>" for item in project["highlights"])
                lines.append("  </ul>")
            if project.get("demo"):
                demo = escape(project["demo"])
                lines.append(f'  <p><img src="{demo}" alt="{escape(project["title"])} demo"></p>')
            lines += ["</details>", ""]

    if cfg.get("currently"):
        lines += ["## Current focus", "", "<ul>"]
        lines.extend(f"  <li>{escape(item)}</li>" for item in cfg["currently"])
        lines += ["</ul>", ""]

    if cfg.get("stack"):
        lines += ["## Technology", ""]
        for category, technologies in cfg["stack"].items():
            if technologies:
                heading = badge(category, STACK_COLORS.get(category, "334155"))
                tech = " · ".join(escape(name) for name in technologies)
                lines += [f"<p>{heading} &nbsp; {tech}</p>", ""]

    assets_url = f"https://raw.githubusercontent.com/{user}/{user}"
    contribution_graph = f"{assets_url}/main/profile-3d-contrib"
    snake = f"{assets_url}/output/github-snake"
    lines += [
        "## GitHub activity",
        "",
        '<div align="center">',
        "  <picture>",
        f'    <source media="(prefers-color-scheme: dark)" srcset="{contribution_graph}/profile-night-view.svg">',
        f'    <img src="{contribution_graph}/profile-green.svg" alt="3D GitHub contribution graph">',
        "  </picture>",
        "</div>",
        "",
        "<details>",
        "  <summary>Contribution snake animation</summary>",
        "",
        '  <div align="center">',
        "    <picture>",
        f'      <source media="(prefers-color-scheme: dark)" srcset="{snake}-dark.svg">',
        f'      <img src="{snake}.svg" alt="Animated snake moving through the GitHub contribution grid">',
        "    </picture>",
        "  </div>",
        "</details>",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use only the projects in profile.yml")
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / "profile.yml").read_text(encoding="utf-8"))
    try:
        repos = [] if args.offline else fetch_repos(cfg["github"])
    except (URLError, TimeoutError) as error:
        parser.exit(1, f"Could not fetch public repositories: {error}\n")

    projects = build_projects(cfg, repos)
    (ROOT / "README.md").write_text(render_readme(cfg, projects), encoding="utf-8")
    print(f"README.md generated with {len(projects)} projects.")


if __name__ == "__main__":
    main()
