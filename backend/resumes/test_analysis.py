import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from resumes.analysis import (
    GeminiResumeAnalyzer,
    ResumeAnalysisError,
    analyze_resume,
    validate_resume_analysis,
)
from resumes.models import Resume, ResumeAnalysis
from resumes.test_resume_files import (
    ResumeFileTestCase,
    docx_from_body,
    make_docx,
    paragraph,
    upload,
)


FULL_RESUME = "\n".join(
    [
        "Ravi Kumar",
        "Email: ravi.kumar@example.com | Phone: 9876543210",
        "GitHub: github.com/ravikumar | LinkedIn: linkedin.com/in/ravikumar",
        "Skills: Python, Django, Django REST Framework, REST API, MySQL, "
        "SQL, Git, Docker, Linux, React",
        "Education: B.Tech in Computer Science, State University, 2025",
        "Experience: Software Engineering Intern at Acme Solutions (2024)",
        "Projects: Built a job portal with Django and React; reduced page "
        "load time by 30% for 500 users.",
    ]
)


def resume_docx(text):
    return docx_from_body("".join(paragraph(line) for line in text.split("\n")))


def valid_payload(**overrides):
    payload = {
        "overall_score": 82,
        "summary": "A clear fresher resume with useful project detail.",
        "strengths": ["Clear structure", "Relevant projects"],
        "improvements": ["Add measurable results", "Keep it to one page"],
        "suggested_roles": ["Python Backend Developer"],
        "missing_keywords": ["Redis", "PostgreSQL"],
    }
    payload.update(overrides)
    return payload


class ResumeAnalysisApiTests(ResumeFileTestCase):

    def upload_full_resume(self):
        return self.post_resume("ravi.docx", resume_docx(FULL_RESUME)).data[
            "id"
        ]

    def test_analyze_creates_report_for_owner(self):
        resume_id = self.upload_full_resume()

        response = self.client.post(reverse("resume-analyze", args=[resume_id]))

        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(data["provider"], "mock")
        self.assertIsInstance(data["overall_score"], int)
        self.assertGreaterEqual(data["overall_score"], 0)
        self.assertLessEqual(data["overall_score"], 100)
        self.assertGreaterEqual(data["overall_score"], 70)
        self.assertTrue(data["summary"].strip())
        self.assertGreater(len(data["strengths"]), 0)
        self.assertGreater(len(data["improvements"]), 0)
        self.assertTrue(data["suggested_roles"])
        self.assertIsInstance(data["missing_keywords"], list)
        self.assertEqual(
            data["suggested_roles"][0], "Python Backend Developer"
        )
        self.assertTrue(
            ResumeAnalysis.objects.filter(resume_id=resume_id).exists()
        )

    def test_sparse_resume_gets_low_score_and_actionable_advice(self):
        resume_id = self.post_resume(
            "sparse.docx", make_docx("Skills: Python")
        ).data["id"]

        response = self.client.post(reverse("resume-analyze", args=[resume_id]))

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(response.data["overall_score"], 50)
        self.assertGreaterEqual(len(response.data["improvements"]), 3)
        self.assertTrue(response.data["suggested_roles"])

    def test_upload_automatically_creates_analysis(self):
        response = self.post_resume(
            "ravi.docx", resume_docx(FULL_RESUME), title="Ravi"
        )

        self.assertEqual(response.status_code, 201)
        self.assertIsNotNone(response.data["analysis"])
        self.assertEqual(response.data["analysis"]["provider"], "mock")
        self.assertGreaterEqual(
            response.data["analysis"]["overall_score"], 70
        )
        self.assertEqual(
            ResumeAnalysis.objects.filter(resume_id=response.data["id"]).count(),
            1,
        )

    def test_upload_succeeds_when_analysis_provider_fails(self):
        class FailingAnalyzer:
            name = "gemini"

            def analyze(self, resume):
                raise ResumeAnalysisError("Provider is down.")

        with patch(
            "resumes.analysis.get_resume_analyzer",
            return_value=FailingAnalyzer(),
        ):
            response = self.post_resume(
                "ravi.docx", resume_docx(FULL_RESUME), title="Ravi"
            )

        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.data["analysis"])
        self.assertTrue(Resume.objects.filter(pk=response.data["id"]).exists())
        self.assertEqual(ResumeAnalysis.objects.count(), 0)

        # The user can retry the review once the provider is available.
        retry = self.client.post(
            reverse("resume-analyze", args=[response.data["id"]])
        )
        self.assertEqual(retry.status_code, 200)
        self.assertGreaterEqual(retry.data["overall_score"], 70)

    def test_newest_upload_appears_first_in_the_list(self):
        first = self.post_resume(
            "first.docx", resume_docx(FULL_RESUME), title="Older resume"
        ).data["id"]
        second = self.post_resume(
            "second.docx", make_docx("Skills: SQL and React"),
            title="Newest resume",
        ).data["id"]

        response = self.client.get(reverse("resume-list-create"))
        items = (
            response.data["results"]
            if isinstance(response.data, dict)
            else response.data
        )

        self.assertEqual(
            [item["id"] for item in items[:2]], [second, first]
        )

    def test_resume_list_includes_nested_analysis(self):
        resume_id = self.upload_full_resume()

        response = self.client.get(reverse("resume-list-create"))
        items = (
            response.data["results"]
            if isinstance(response.data, dict)
            else response.data
        )
        self.assertIsNotNone(items[0]["analysis"])
        self.assertGreaterEqual(items[0]["analysis"]["overall_score"], 70)

        self.client.post(reverse("resume-analyze", args=[resume_id]))

        response = self.client.get(reverse("resume-list-create"))
        items = (
            response.data["results"]
            if isinstance(response.data, dict)
            else response.data
        )
        self.assertGreaterEqual(items[0]["analysis"]["overall_score"], 70)

    def test_get_analysis_returns_404_until_generated(self):
        resume_id = self.upload_full_resume()
        # Simulate a resume that has no review yet (for example, analysis
        # was unavailable when it was uploaded).
        ResumeAnalysis.objects.filter(resume_id=resume_id).delete()

        response = self.client.get(reverse("resume-analysis", args=[resume_id]))

        self.assertEqual(response.status_code, 404)

    def test_get_analysis_returns_saved_report(self):
        resume_id = self.upload_full_resume()
        created = self.client.post(
            reverse("resume-analyze", args=[resume_id])
        ).data

        response = self.client.get(reverse("resume-analysis", args=[resume_id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], created["id"])
        self.assertEqual(
            response.data["overall_score"], created["overall_score"]
        )

    def test_analysis_never_returns_resume_text_or_file(self):
        resume_id = self.upload_full_resume()

        response = self.client.post(reverse("resume-analyze", args=[resume_id]))

        self.assertNotIn("extracted_text", response.data)
        self.assertNotIn("file", response.data)
        self.assertNotIn("ravi.kumar@example.com", json.dumps(response.data))

    def test_other_user_cannot_analyze_or_view_analysis(self):
        resume_id = self.upload_full_resume()
        self.client.force_authenticate(self.bob)

        post = self.client.post(reverse("resume-analyze", args=[resume_id]))
        get = self.client.get(reverse("resume-analysis", args=[resume_id]))

        self.assertEqual(post.status_code, 404)
        self.assertEqual(get.status_code, 404)
        # Only Alice's automatic upload review exists; Bob added nothing.
        self.assertEqual(
            ResumeAnalysis.objects.filter(resume_id=resume_id).count(), 1
        )

    def test_anonymous_user_cannot_analyze(self):
        resume_id = self.upload_full_resume()
        self.client.force_authenticate(None)

        response = self.client.post(reverse("resume-analyze", args=[resume_id]))

        self.assertEqual(response.status_code, 401)

    def test_replacing_resume_generates_a_new_analysis(self):
        resume_id = self.upload_full_resume()
        old_analysis = ResumeAnalysis.objects.get(resume_id=resume_id)

        response = self.client.patch(
            reverse("resume-detail", args=[resume_id]),
            {"file": upload("new.docx", make_docx("Skills: SQL and React"))},
            format="multipart",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.data["analysis"])
        self.assertEqual(ResumeAnalysis.objects.count(), 1)
        new_analysis = ResumeAnalysis.objects.get(resume_id=resume_id)
        self.assertNotEqual(new_analysis.pk, old_analysis.pk)
        self.assertEqual(new_analysis.overall_score, response.data["analysis"]["overall_score"])

    def test_renaming_resume_keeps_analysis(self):
        resume_id = self.upload_full_resume()
        self.client.post(reverse("resume-analyze", args=[resume_id]))

        response = self.client.patch(
            reverse("resume-detail", args=[resume_id]),
            {"title": "Renamed"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.data["analysis"])
        self.assertGreaterEqual(
            response.data["analysis"]["overall_score"], 70
        )

    def test_gemini_provider_result_is_saved(self):
        resume_id = self.upload_full_resume()

        class FakeAnalyzer:
            name = "gemini"

            def analyze(self, resume):
                return valid_payload()

        with override_settings(
            RESUME_ANALYSIS_PROVIDER="gemini", GEMINI_API_KEY="test-key"
        ), patch(
            "resumes.analysis.get_resume_analyzer",
            return_value=FakeAnalyzer(),
        ):
            response = self.client.post(
                reverse("resume-analyze", args=[resume_id])
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["provider"], "gemini")
        self.assertEqual(response.data["overall_score"], 82)
        self.assertEqual(response.data["missing_keywords"], ["Redis", "PostgreSQL"])

    def test_provider_failure_returns_503_and_keeps_previous_report(self):
        resume_id = self.upload_full_resume()
        first = self.client.post(
            reverse("resume-analyze", args=[resume_id])
        ).data

        class FailingAnalyzer:
            name = "mock"

            def analyze(self, resume):
                raise ResumeAnalysisError(
                    "Resume analysis failed. Please try again."
                )

        with patch(
            "resumes.analysis.get_resume_analyzer",
            return_value=FailingAnalyzer(),
        ):
            response = self.client.post(
                reverse("resume-analyze", args=[resume_id])
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("Please try again", response.data["detail"])
        self.assertEqual(ResumeAnalysis.objects.count(), 1)
        self.assertEqual(
            ResumeAnalysis.objects.get(resume_id=resume_id).overall_score,
            first["overall_score"],
        )

    def test_invalid_provider_result_returns_503_and_saves_nothing(self):
        resume_id = self.upload_full_resume()
        previous = ResumeAnalysis.objects.get(resume_id=resume_id)

        class InvalidAnalyzer:
            name = "gemini"

            def analyze(self, resume):
                return valid_payload(overall_score=150)

        with patch(
            "resumes.analysis.get_resume_analyzer",
            return_value=InvalidAnalyzer(),
        ):
            response = self.client.post(
                reverse("resume-analyze", args=[resume_id])
            )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(ResumeAnalysis.objects.count(), 1)
        self.assertEqual(
            ResumeAnalysis.objects.get(resume_id=resume_id).overall_score,
            previous.overall_score,
        )

    @override_settings(RESUME_ANALYSIS_PROVIDER="gemini", GEMINI_API_KEY="")
    def test_gemini_without_key_returns_clear_503(self):
        resume_id = self.upload_full_resume()

        response = self.client.post(reverse("resume-analyze", args=[resume_id]))

        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.data["detail"])


class ResumeAnalysisValidationTests(SimpleTestCase):

    def test_valid_payload_is_normalized(self):
        result = validate_resume_analysis(
            valid_payload(
                overall_score="85",
                summary="  Good resume.  ",
                strengths=["  Clear layout  "],
                improvements=["Add metrics"],
                suggested_roles=["Django Developer"],
                missing_keywords=["Redis"],
            )
        )

        self.assertEqual(result["overall_score"], 85)
        self.assertEqual(result["summary"], "Good resume.")
        self.assertEqual(result["strengths"], ["Clear layout"])

    def test_rejects_non_object_and_missing_fields(self):
        with self.assertRaises(ValueError):
            validate_resume_analysis([])

        payload = valid_payload()
        del payload["summary"]
        with self.assertRaises(ValueError):
            validate_resume_analysis(payload)

    def test_rejects_bad_scores(self):
        for score in (True, "abc", -1, 101, None):
            with self.subTest(score=score):
                with self.assertRaises(ValueError):
                    validate_resume_analysis(valid_payload(overall_score=score))

    def test_rejects_empty_summary_and_bad_lists(self):
        with self.assertRaises(ValueError):
            validate_resume_analysis(valid_payload(summary="   "))

        for field in (
            "strengths",
            "improvements",
            "suggested_roles",
            "missing_keywords",
        ):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    validate_resume_analysis(valid_payload(**{field: "not a list"}))

                with self.assertRaises(ValueError):
                    validate_resume_analysis(
                        valid_payload(**{field: ["ok", "   "]})
                    )

    def test_large_lists_are_capped(self):
        result = validate_resume_analysis(
            valid_payload(strengths=[f"Strength {index}" for index in range(20)])
        )

        self.assertLessEqual(len(result["strengths"]), 8)


class GeminiResumeAnalyzerTests(SimpleTestCase):

    def make_resume(self):
        resume = Resume(
            title="CV",
            extracted_text=FULL_RESUME,
            extracted_skills=["Python", "Django"],
        )
        return resume

    @override_settings(
        RESUME_ANALYSIS_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_parses_valid_json_response(self, client_class):
        client = MagicMock()
        client.models.generate_content.return_value = SimpleNamespace(
            text=json.dumps(valid_payload())
        )
        client_class.return_value = client

        result = GeminiResumeAnalyzer().analyze(self.make_resume())

        self.assertEqual(result["overall_score"], 82)
        self.assertEqual(result["suggested_roles"], ["Python Backend Developer"])
        call = client.models.generate_content.call_args
        self.assertIn("Ravi Kumar", call.kwargs["contents"])

    @override_settings(
        RESUME_ANALYSIS_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_invalid_json_raises_safe_error(self, client_class):
        client_class.return_value.models.generate_content.return_value = (
            SimpleNamespace(text="not json")
        )

        with self.assertRaises(ResumeAnalysisError) as caught:
            GeminiResumeAnalyzer().analyze(self.make_resume())

        self.assertIn("invalid response", str(caught.exception))

    @override_settings(
        RESUME_ANALYSIS_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_provider_exception_is_wrapped(self, client_class):
        client_class.return_value.models.generate_content.side_effect = (
            RuntimeError("secret upstream detail")
        )

        with self.assertRaises(ResumeAnalysisError) as caught:
            GeminiResumeAnalyzer().analyze(self.make_resume())

        self.assertNotIn("secret upstream detail", str(caught.exception))

    @override_settings(RESUME_ANALYSIS_PROVIDER="gemini", GEMINI_API_KEY="")
    def test_missing_key_raises_clear_error(self):
        with self.assertRaises(ResumeAnalysisError) as caught:
            GeminiResumeAnalyzer()

        self.assertIn("not configured", str(caught.exception))


class AnalyzeResumeServiceTests(SimpleTestCase):

    def test_unknown_provider_is_rejected(self):
        resume = Resume(title="CV", extracted_text="Python", extracted_skills=[])

        with override_settings(RESUME_ANALYSIS_PROVIDER="other"):
            with self.assertRaises(ResumeAnalysisError):
                analyze_resume(resume)
