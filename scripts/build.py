"""Validate the resume library, render the selected entries and compile PDFs."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Annotated, Literal, get_args

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BUILD = ROOT / "build"
DIST = ROOT / "dist"

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]*$")]
Link = Annotated[str, StringConstraints(pattern=r"^https://[a-zA-Z0-9./_-]+$")]
Selection = Annotated[dict[Key, Annotated[list[Key], Field(min_length=1)]], Field(min_length=1)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Contact(Model):
    name: Text
    location: Text
    email: Annotated[str, StringConstraints(pattern=r"^[\w.+-]+@[\w.-]+\.[A-Za-z]+$")]
    phone: Annotated[str, StringConstraints(pattern=r"^\+[0-9][0-9 ()-]+$")]
    linkedin: Link
    github: Link


class Entry(Model):
    title: Text
    detail: Text
    dates: Text


class Work(Entry):
    technologies: list[Text] = Field(default_factory=list)
    bullets: dict[Key, Text] = Field(min_length=1)


class Education(Entry):
    gpa: Text | None = None


class Base(Model):
    contact: Contact
    experience: dict[Key, Work]
    education: list[Education] = Field(min_length=1)


class Project(Model):
    technologies: list[Text] = Field(default_factory=list)
    title: Text
    detail: Text
    dates: Text | None = None
    bullets: list[Text] = Field(min_length=1)


Section = Literal["summary", "experience", "projects", "education", "skills"]


class Layout(Model):
    max_pages: int = Field(default=1, ge=1)
    show_summary: bool = True
    show_skills: bool = True
    section_order: list[Section] = Field(default_factory=lambda: list(get_args(Section)))
    page_break_before: list[Section] = Field(default_factory=list)


class Role(Model):
    layout: Layout = Field(default_factory=Layout)
    summary: Text | None = None
    headline: Text
    experience: Selection
    projects: list[Project] = Field(min_length=1)
    skills: list[Text] | dict[Text, Annotated[list[Text], Field(min_length=1)]] = Field(default_factory=list)

    def visible_defaults(self):
        hidden = set()
        if not self.layout.show_summary or not self.summary:
            hidden.add("summary")
        if not self.layout.show_skills or not self.skills:
            hidden.add("skills")
        return set(get_args(Section)) - hidden

    def visible_sections(self):
        visible = self.visible_defaults()
        return [name for name in self.layout.section_order if name in visible]

    @model_validator(mode="after")
    def validate_layout(self):
        order = self.layout.section_order
        visible = self.visible_sections()
        breaks = self.layout.page_break_before
        if len(order) != len(set(order)) or set(visible) != set(self.visible_defaults()):
            raise ValueError("section_order must include each visible section exactly once")
        if len(breaks) != len(set(breaks)) or not set(breaks) <= set(visible[1:]):
            raise ValueError("Breaks must precede distinct visible sections after the first")
        if len(breaks) >= self.layout.max_pages:
            raise ValueError("Too many page breaks for max_pages")
        return self


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError(f"Duplicate YAML key near {node.start_mark}")
        return result


def read(path, model):
    try:
        with path.open(encoding="utf-8") as stream:
            return model.model_validate(yaml.load(stream, Loader=UniqueLoader))
    except (ValueError, yaml.YAMLError) as error:
        raise ValueError(f"{path}: {error}") from error


def select(base, role):
    experience = []
    for key, ids in role.experience.items():
        if key not in base.experience:
            raise ValueError(f"Unknown experience entry: {key}")
        item = base.experience[key]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Repeated bullet in experience.{key}")
        for bullet in ids:
            if bullet not in item.bullets:
                raise ValueError(f"Unknown bullet: experience.{key}.{bullet}")
        experience.append((item, [item.bullets[i] for i in ids]))
    return {
        "Experience": experience,
        "Projects": [(project, project.bullets) for project in role.projects],
    }


ESCAPES = {c: "\\" + c for c in "#$%&_{}"}
ESCAPES.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})


def latex(value):
    return "".join(ESCAPES.get(c, c) for c in value)


env = Environment(loader=FileSystemLoader(ROOT / "templates"), undefined=StrictUndefined,
                  block_start_string="((*", block_end_string="*))",
                  variable_start_string="((", variable_end_string="))",
                  trim_blocks=True, lstrip_blocks=True, finalize=latex)


def filename(slug):
    suffix = "CV" if slug == "software-engineer" else slug
    return f"Manimehalan_{suffix}.pdf"


def tex_environment():
    # Some TeX Live installations ship XeTeX without a prebuilt LaTeX format.
    found = subprocess.run(["kpsewhich", "-engine=xetex", "-progname=xelatex", "xelatex.fmt"],
                           stdout=subprocess.DEVNULL)
    if found.returncode == 0:
        return os.environ
    BUILD.mkdir(exist_ok=True)
    if not (BUILD / "xelatex.fmt").exists():
        subprocess.run(["xetex", "-ini", "-jobname=xelatex", "-progname=xelatex", "-etex",
                        "-interaction=batchmode", "xelatex.ini"], cwd=BUILD, check=True,
                       stdout=subprocess.DEVNULL)
    return dict(os.environ, TEXFORMATS=str(BUILD) + os.pathsep + os.getenv("TEXFORMATS", ""))


def compile_pdf(slug, document, max_pages, environment):
    folder = BUILD / slug
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "resume.tex").write_text(document, encoding="utf-8")
    result = subprocess.run(["xelatex", "-no-shell-escape", "-halt-on-error", "-interaction=batchmode",
                             "resume.tex"], cwd=folder, env=environment)
    if result.returncode:
        raise ValueError(f"{slug}: XeLaTeX failed. See {folder / 'resume.log'}")
    log = (folder / "resume.log").read_text(errors="replace")
    errors = re.findall(r"^(?:Overfull|Missing character:).*", log, re.M)
    if errors:
        raise ValueError(f"{slug}: " + "\n".join(errors))
    pdf = folder / "resume.pdf"
    content = subprocess.check_output(["pdftotext", pdf, "-"], text=True)
    pages = content.removesuffix("\f").split("\f")
    if len(pages) > max_pages:
        raise ValueError(f"{slug}: {len(pages)} pages exceed max_pages={max_pages}. Inspect {pdf}")
    if any(not page.strip() for page in pages) or "Education" not in content:
        raise ValueError(f"{slug}: blank page or missing text. Inspect {pdf}")
    return pdf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schemas", action="store_true", help="Refresh editor schemas and exit")
    args = parser.parse_args()
    if args.schemas:
        for model in (Base, Role):
            path = ROOT / "schemas" / f"{model.__name__.lower()}.json"
            path.write_text(json.dumps(model.model_json_schema(), indent=2) + "\n")
        return

    base = read(DATA / "base.yaml", Base)
    template = env.get_template("resume.tex.j2")
    documents = {}
    for path in sorted((DATA / "roles").glob("*.yaml")):
        if not re.fullmatch("[a-z][a-z0-9-]*", path.stem):
            raise ValueError(f"Invalid role filename: {path}")
        role = read(path, Role)
        try:
            sections = select(base, role)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        document = template.render(contact=base.contact, education=base.education,
                                   role=role, sections=sections)
        documents[path.stem] = (document, role.layout.max_pages)
    if not documents:
        raise ValueError("No role YAML files found")
    environment = tex_environment()
    outputs = {filename(key): compile_pdf(key, doc, limit, environment)
               for key, (doc, limit) in documents.items()}
    DIST.mkdir(exist_ok=True)
    for old in DIST.glob("Manimehalan_*.pdf"):
        if old.name not in outputs:
            old.unlink()
    for name, pdf in outputs.items():
        shutil.copyfile(pdf, DIST / name)
        print(f"Built dist/{name}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
