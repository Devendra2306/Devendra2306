#!/usr/bin/env python3
"""Generate the GitHub profile README from profile.yml and public repositories."""

import argparse
from collections import Counter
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
    "Backend": "4338CA",
    "Cloud": "0F766E",
    "Frontend": "7E22CE",
    "Languages": "4C1D95",
    "Tooling": "475569",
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


def badge_url(label, color, logo=None):
    badge_label = quote(label.replace("-", "--").replace("_", "__"), safe="")
    params = {"style": "flat-square"}
    if logo:
        params.update(logo=logo, logoColor="white")
    return f"https://img.shields.io/badge/{badge_label}-{color}?{urlencode(params)}"


def badge(label, color, logo=None):
    return f'<img src="{escape(badge_url(label, color, logo))}" alt="{escape(label)}">'


def link(label, url):
    return f'<a href="{escape(url)}">{label}</a>'


def render_readme(cfg, projects, repos=None):
    user = cfg["github"]
    profile_url = f"https://github.com/{quote(user, safe='')}"
    links = cfg.get("links", {})
    contacts = [
        ("LinkedIn", links.get("linkedin"), "5B21B6", "linkedin"),
        ("Email", f'mailto:{links["email"]}' if links.get("email") else "", "6D28D9", "gmail"),
        ("Portfolio", links.get("portfolio"), "0F766E", None),
        ("Resume", links.get("resume"), "334155", None),
        ("GitHub", profile_url, "312E81", "github"),
    ]

    lines = [
        "<!-- Generated from profile.yml by scripts/update_readme.py -->",
        "",
        '<div align="center">',
    ]
    name = escape(cfg["name"])
    if cfg.get("header_image"):
        header = escape(cfg["header_image"])
        lines.append(f'  <h1><img src="{header}" alt="{name}" width="100%"></h1>')
    else:
        lines.append(f"  <h1>{name}</h1>")
    lines.append(f'  <p><strong>{escape(cfg["headline"])}</strong></p>')
    if cfg.get("intro_lines"):
        typing_params = {
            "font": "JetBrains Mono",
            "weight": 600,
            "size": 17,
            "duration": 2800,
            "pause": 1250,
            "center": "true",
            "vCenter": "true",
            "width": 440,
            "height": 32,
            "lines": ";".join(cfg["intro_lines"]),
        }
        typing_img = "https://readme-typing-svg.demolab.com"
        for_theme = {
            scheme: escape(f"{typing_img}?{urlencode({**typing_params, 'color': color})}")
            for scheme, color in (("light", "6D28D9"), ("dark", "C4B5FD"))
        }
        still_intro = escape(badge_url(cfg["intro_lines"][0], "6D28D9"))
        lines += [
            "  <picture>",
            f'    <source media="(prefers-reduced-motion: reduce)" srcset="{still_intro}">',
            f'    <source media="(prefers-color-scheme: dark)" srcset="{for_theme["dark"]}">',
            f'    <img src="{for_theme["light"]}" alt="{escape(" · ".join(cfg["intro_lines"]))}">',
            "  </picture>",
        ]
    lines.append(f'  <p>{escape(cfg["tagline"])}</p>')
    if cfg.get("open_to"):
        lines.append(f'  <p><strong>{escape(cfg["open_to"])}</strong></p>')
    lines.append("  <p>")
    for label, url, color, logo in contacts:
        if url:
            lines.append(f"    {link(badge(label, color, logo), url)}")
    lines += ["  </p>", "</div>", ""]

    sections = []
    if projects:
        sections.append(link("Projects", "#featured-projects"))
    if cfg.get("stack"):
        sections.append(link("Technology", "#technology"))
    sections.append(link("GitHub activity", "#github-activity"))
    sections.append(link("Contribution snake", "#contribution-snake"))
    lines += [f'<p align="center">{" · ".join(sections)}</p>', ""]

    if projects:
        lines += ["## Featured projects", ""]
    for project in projects:
        title = link(escape(project["title"]), project["url"])
        lines += [f"<h3>{title}</h3>", ""]
        if project["summary"]:
            lines += [f'<p>{escape(project["summary"])}</p>', ""]
        result = []
        if metric_label := project.get("metric_label"):
            result.append(badge(metric_label, "6D28D9"))
        if metrics := project.get("metrics"):
            result.append(escape(metrics))
        if result:
            lines += [f'<blockquote><p>{"<br>".join(result)}</p></blockquote>', ""]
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
        icons = "https://skillicons.dev/icons?i=react,nextjs,ts,tailwind,python,fastapi,postgres,docker"
        lines += [
            '<p align="center">',
            "  <picture>",
            f'    <source media="(prefers-color-scheme: dark)" srcset="{escape(icons + "&theme=dark&perline=8")}">',
            f'    <img src="{escape(icons + "&theme=light&perline=8")}" alt="React, Next.js, TypeScript, Tailwind CSS, Python, FastAPI, PostgreSQL and Docker">',
            "  </picture>",
            "</p>",
            "",
        ]
        for category, technologies in cfg["stack"].items():
            if technologies:
                heading = badge(category, STACK_COLORS.get(category, "334155"))
                tech = " · ".join(escape(name) for name in technologies)
                lines += [f"<p>{heading} &nbsp; {tech}</p>", ""]

    assets_url = f"https://raw.githubusercontent.com/{user}/{user}"
    contribution_graph = f"{assets_url}/main/profile-3d-contrib"
    snake = f"{assets_url}/output/github-snake"
    lines += ["## GitHub activity", ""]
    if repos is not None:
        original_repos = [repo for repo in repos if not repo["fork"]]
        stars = sum(repo["stargazers_count"] for repo in original_repos)
        forks = sum(repo["forks_count"] for repo in original_repos)
        languages = Counter(repo["language"] for repo in original_repos if repo["language"])
        lines += [
            '<p align="center">',
            f'  {link(badge(f"{len(original_repos)} original public repositories", "6D28D9", "github"), profile_url + "?tab=repositories")}',
            f'  {badge(f"{stars} stars earned", "4338CA")}',
            f'  {badge(f"{forks} forks received", "0F766E")}',
            "</p>",
            "",
        ]
        if languages:
            leading_languages = sorted(languages.items(), key=lambda item: (-item[1], item[0]))[:5]
            language_summary = " · ".join(f"{escape(name)} ({count})" for name, count in leading_languages)
            lines += [
                f'<p align="center"><strong>Top primary languages by repository</strong><br>{language_summary}</p>',
                "",
            ]
    lines += [
        '<div align="center">',
        "  <picture>",
        f'    <source media="(prefers-color-scheme: dark)" srcset="{contribution_graph}/profile-night-rainbow.svg">',
        f'    <img src="{contribution_graph}/profile-season.svg" alt="3D GitHub contribution graph">',
        "  </picture>",
        "</div>",
        "",
        "### Contribution snake",
        "",
        '<div align="center">',
        "  <picture>",
        f'    <source media="(prefers-color-scheme: dark)" srcset="{snake}-dark.svg">',
        f'    <img src="{snake}.svg" alt="Animated snake moving through the GitHub contribution grid">',
        "  </picture>",
        "</div>",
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
    (ROOT / "README.md").write_text(
        render_readme(cfg, projects, None if args.offline else repos), encoding="utf-8"
    )
    print(f"README.md generated with {len(projects)} projects.")


if __name__ == "__main__":
    main()
