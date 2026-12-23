import re
import unittest

import yaml
from pydantic import ValidationError

from scripts import build


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.base = build.read(build.DATA / "base.yaml", build.Base)
        self.role = build.read(build.DATA / "roles/software-engineer.yaml", build.Role)

    def test_selection_preserves_order(self):
        self.role.experience = {"alphintra": ["balances", "streams"]}
        sections = build.select(self.base, self.role)
        source = self.base.experience["alphintra"]
        self.assertEqual(sections["Experience"], [
            (source, [source.bullets["balances"], source.bullets["streams"]])
        ])
        self.assertEqual(sections["Projects"], [(p, p.bullets) for p in self.role.projects])

    def test_role_owns_project_content(self):
        data = self.role.model_dump()
        data["projects"] = [{"title": "Demo", "detail": "Role-specific", "bullets": ["A & B"]}]
        role = build.Role(**data)
        doc = build.env.get_template("resume.tex.j2").render(
            contact=self.base.contact, education=self.base.education,
            role=role, sections=build.select(self.base, role))
        self.assertIn(r"A \& B", doc)
        self.assertNotIn("None", doc)
        with self.assertRaises(ValidationError):
            build.Base(**self.base.model_dump(), projects=data["projects"])
        data["projects"][0]["bullets"] = []
        with self.assertRaises(ValidationError):
            build.Role(**data)

    def test_invalid_references(self):
        for ids in (["missing"], ["streams", "streams"]):
            self.role.experience = {"alphintra": ids}
            with self.assertRaises(ValueError):
                build.select(self.base, self.role)

    def test_reject_duplicate_keys(self):
        with self.assertRaises(ValueError):
            yaml.load("title: One\ntitle: Two", Loader=build.UniqueLoader)

    def test_reject_unknown_fields(self):
        with self.assertRaises(ValidationError):
            build.Role(**self.role.model_dump(), skillz=["Git"])

    def test_optional_skills_and_literal_text(self):
        role = build.Role(**self.role.model_dump(exclude={"skills"}))
        role.headline = "R&D 100% #1"
        doc = build.env.get_template("resume.tex.j2").render(
            contact=self.base.contact, education=self.base.education,
            role=role, sections=build.select(self.base, role))
        self.assertNotIn("Technical Skills", doc)
        self.assertIn(r"R\&D 100\% \#1", doc)

    def test_custom_layout(self):
        data = self.role.model_dump()
        data["layout"] = {
            "show_summary": False, "show_skills": False, "max_pages": 2,
            "section_order": ["education", "experience", "projects"],
            "page_break_before": ["projects"],
        }
        role = build.Role(**data)
        doc = build.env.get_template("resume.tex.j2").render(
            contact=self.base.contact, education=self.base.education,
            role=role, sections=build.select(self.base, role))
        first, second = doc.split(r"\newpage")
        self.assertLess(first.index(r"\heading{Education}"), first.index(r"\heading{Experience}"))
        self.assertIn(r"\heading{Projects}", second)
        self.assertNotIn(r"\heading{Summary}", doc)
        self.assertNotIn(r"\heading{Technical Skills}", doc)

    def test_invalid_layouts(self):
        for invalid in [
            {"max_pages": 0},
            {"page_break_before": ["projects"]},
            {"max_pages": 2, "page_break_before": ["summary"]},
            {"max_pages": 2, "show_skills": False, "page_break_before": ["skills"]},
            {"section_order": ["experience", "education"]},
            {"section_order": ["summary", "experience", "education", "projects", "skills", "skills"]},
        ]:
            with self.subTest(layout=invalid), self.assertRaises(ValidationError):
                build.Role(**self.role.model_dump(exclude={"layout"}), layout=invalid)

    def test_fallback_layout(self):
        role = build.Role(**self.role.model_dump(exclude={"layout", "summary", "skills"}))
        self.assertEqual(role.layout.max_pages, 1)
        self.assertEqual(role.visible_sections(), ["education", "experience", "projects"])

    def test_readme_downloads_match_roles(self):
        readme = (build.ROOT / "README.md").read_text()
        downloads = re.findall(r"https://github.com/mani-hash/cv/releases/download/latest/([^)]*)", readme)
        expected = [build.filename(p.stem) for p in (build.DATA / "roles").glob("*.yaml")]
        self.assertCountEqual(downloads, expected)
