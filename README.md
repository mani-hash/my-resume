# Manimehalan Thiyagarajan

[**Download the software engineering resume (PDF)**](https://github.com/mani-hash/cv/releases/download/latest/Manimehalan_CV.pdf)

| Target role | PDF |
| --- | --- |
| Frontend developer | [Download frontend](https://github.com/mani-hash/cv/releases/download/latest/Manimehalan_frontend.pdf) |
| Backend developer | [Download backend](https://github.com/mani-hash/cv/releases/download/latest/Manimehalan_backend.pdf) |
| Full-stack developer | [Download full-stack](https://github.com/mani-hash/cv/releases/download/latest/Manimehalan_full-stack.pdf) |
| DevOps engineer | [Download DevOps](https://github.com/mani-hash/cv/releases/download/latest/Manimehalan_devops.pdf) |
| Entry-level cybersecurity | [Download cybersecurity](https://github.com/mani-hash/cv/releases/download/latest/Manimehalan_cybersecurity.pdf) |
| Entry-level quality assurance | [Download QA](https://github.com/mani-hash/cv/releases/download/latest/Manimehalan_qa.pdf) |

The general software engineering, backend, full-stack and frontend PDFs have two pages. DevOps, cybersecurity and QA have one page each.

## Update the resumes

1. Edit [data/base.yaml](data/base.yaml) for shared contact details, work experience and education. Give each job and experience bullet a stable lowercase ID. Quote phone numbers and GPA values.
2. In [data/roles](data/roles), select experience bullets by ID and write the projects directly in each role file. Each project requires a `title`, a `detail` line and a list of `bullets`. Omit `dates` when unknown. Use plain text, including characters like `&` and `%`.
3. List jobs in reverse chronological order and projects in order of relevance. Editing a project affects only that role. When renaming a project, update each role that includes it. Omit `skills` to hide that section.
4. To add a role, copy a role file to a new name such as `data/roles/platform.yaml`. Add its download link above using `Manimehalan_platform.pdf`. The general role keeps the original `Manimehalan_CV.pdf` filename.

For example, a minimal role using the existing library looks like this.

```yaml
# yaml-language-server: $schema=../../schemas/role.json
headline: Platform Engineer
experience:
  alphintra: [scaling, streams]
  freelance: [workflow]
projects:
  - title: Cipherlux
    detail: AI trading engine · Google Cloud, Kubernetes
    dates: Sep 2025 – Apr 2026
    bullets:
      - Ran market data and trading strategy services on Google Kubernetes Engine.
      - Isolated third-party trading strategies in a custom Google Cloud sandbox.
skills: [Kubernetes, Docker, GitHub Actions]
```

## Configure a role’s layout

The default layout allows one page. It prints the summary if present, followed by experience, projects, education and optional skills. The [backend role](data/roles/backend.yaml) uses this two-page layout.

```yaml
layout:
  max_pages: 2
  show_summary: true
  show_skills: true
  section_order: [summary, skills, experience, projects, education]
  page_break_before: [projects]
```

- Set `summary` alongside `headline`. For grouped skills, use a mapping such as `skills: {Languages: [Go, Python], Infrastructure: [Docker, Kubernetes]}`. A simple list also works.
- Set either visibility flag to `false` to hide the corresponding content without removing it. Include every visible section once in `section_order`. Hidden sections are skipped.
- Set `page_break_before` to a list of visible sections after the first. Each starts a new page with the name, role and page number. Use `[]` for automatic flow.
- The build rejects PDFs longer than `max_pages`. A higher limit allows more pages without forcing a break. Review the output when editing content.

The [template](templates/resume.tex.j2) uses a single A4 column, selectable text and Noto Sans. The country, time zone, international phone number and remote work history are visible across versions. Keep private details and referee contact information out of public files. Check dates, GPA and contact information before applying.

## Build locally

Use Python 3.10 or newer. On Ubuntu or Debian, run the following from the repository root.

```sh
sudo apt-get update
sudo apt-get install python3-venv texlive-xetex texlive-latex-extra fonts-noto-core poppler-utils
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python scripts/build.py
```

Open the PDFs in `dist/`. Intermediate LaTeX files and logs live under `build/<role>/`. If a resume overflows, shorten the bullets or remove less relevant entries. If you change the data models in [scripts/build.py](scripts/build.py), run `python scripts/build.py --schemas` to refresh the editor schemas.

## Publishing

[GitHub Actions](.github/workflows/compile-cv.yml) builds every role on pull requests, pushes to `main` and manual runs. Download the `resumes` artifact from a successful run to preview the PDFs. Only builds on `main` publish to the [latest release](https://github.com/mani-hash/cv/releases/tag/latest). New download links become available after publication.
