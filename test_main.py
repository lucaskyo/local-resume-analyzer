import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from main import (
    keyword_is_present,
    main,
    render_evidence_list,
    run_prompt,
    validate_report,
)


class KeywordCitationTests(unittest.TestCase):
    def test_keyword_matching_ignores_case_accents_and_whitespace(self):
        self.assertTrue(
            keyword_is_present("gestão de projetos", "GESTAO\t DE\nPROJETOS")
        )

    def test_keyword_matching_does_not_match_inside_another_word(self):
        self.assertFalse(keyword_is_present("SQL", "PostgreSQL"))

    def test_report_accepts_keywords_found_in_both_sources(self):
        report = self.make_report(["Python"])

        validated = validate_report(
            report,
            resume_text="Experiência com Python.",
            job_description="Conhecimento de Python obrigatório.",
        )

        self.assertEqual(validated["requirements_met"][0]["keywords"], ["Python"])

    def test_report_rejects_keywords_missing_from_either_source(self):
        cases = (
            ("Python", "Experiência com Python.", "Conhecimento de SQL."),
            ("SQL", "Experiência com Python.", "Conhecimento de SQL."),
        )
        for keyword, resume_text, job_description in cases:
            with self.subTest(keyword=keyword, resume_text=resume_text):
                with self.assertRaisesRegex(RuntimeError, "not found in both PDFs"):
                    validate_report(
                        self.make_report([keyword]),
                        resume_text=resume_text,
                        job_description=job_description,
                    )

    def test_report_renderer_shows_verified_keywords_and_empty_matches(self):
        pdf = Mock()
        pdf.l_margin = 20

        render_evidence_list(
            pdf,
            "Requisitos",
            [
                {"text": "Experiência relevante", "keywords": ["Python"]},
                {"text": "Disponibilidade", "keywords": []},
            ],
        )

        rendered_text = [call.kwargs["text"] for call in pdf.multi_cell.call_args_list]
        self.assertIn("Palavras-chave coincidentes: Python", rendered_text)
        self.assertIn("Palavras-chave coincidentes: nenhuma encontrada", rendered_text)

    @patch("main.file_select", return_value=Path("resume.pdf"))
    @patch("main.job_file_select", return_value=Path("job.pdf"))
    @patch("main.extract_text", side_effect=["Resume text.", " "])
    def test_main_reports_job_pdf_without_extractable_text(
        self, _extract_text, _job, _resume
    ):
        output = StringIO()

        with redirect_stdout(output):
            main()

        self.assertIn("No extractable text found in job PDF 'job.pdf'", output.getvalue())

    @patch("main.ollama.chat")
    def test_analysis_uses_zero_temperature(self, chat):
        chat.return_value = {
            "message": {"content": json.dumps(self.make_report(["Python"]))}
        }

        with redirect_stdout(StringIO()):
            run_prompt(
                pdf_text="Experiência com Python.",
                job_description="Conhecimento de Python obrigatório.",
            )

        self.assertEqual(chat.call_args.kwargs["options"], {"temperature": 0})

    @staticmethod
    def make_report(keywords):
        return {
            "requirements_met": [{"text": "Experiência relevante", "keywords": keywords}],
            "requirements_partial": [],
            "requirements_not_evidenced": [
                {"text": "Disponibilidade para viagens", "keywords": []}
            ],
            "general_impression": "Perfil compatível.",
            "positioning": "Boa aderência.",
            "strengths": [{"text": "Conhecimentos técnicos", "keywords": keywords}],
            "interview_questions": ["Pergunta 1?", "Pergunta 2?", "Pergunta 3?"],
        }


if __name__ == "__main__":
    unittest.main()
