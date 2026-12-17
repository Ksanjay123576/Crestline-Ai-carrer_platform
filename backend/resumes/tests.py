from django.test import TestCase

# Create your tests here.

from django.contrib.auth import get_user_model

from rest_framework import status
from rest_framework.test import APITestCase

from .models import Resume, SkillGapAnalysis
from .skill_extraction import extract_skills
from jobs.models import Job
from jobs.services import analyze_skill_gap


User = get_user_model()


class SkillExtractionTests(APITestCase):

    def test_multiple_career_skills(self):

        text = """
        Java Spring Boot Hibernate SQL Server
        React JavaScript Python Django Power BI
        """

        skills = extract_skills(text)

        expected = [
            "Java",
            "Spring Boot",
            "Hibernate",
            "SQL Server",
            "React",
            "JavaScript",
            "Python",
            "Django",
            "Power BI"
        ]

        for skill in expected:
            self.assertIn(skill, skills)

    def test_java_is_not_detected_inside_javascript(self):

        skills = extract_skills("Experienced JavaScript developer")

        self.assertIn("JavaScript", skills)
        self.assertNotIn("Java", skills)

    def test_empty_text(self):

        self.assertEqual(extract_skills(""), [])
        self.assertEqual(extract_skills(None), [])


class SkillGapEngineTests(APITestCase):

    def test_java_developer_recommendations(self):

        result = analyze_skill_gap(
            ["Java"],
            "Java Spring Boot Hibernate"
        )

        self.assertEqual(
            result["matched_skills"],
            ["Java"]
        )

        self.assertIn(
            "Spring Boot",
            result["missing_skills"]
        )

        spring_recommendation = next(
            item for item in result["learning_recommendations"]
            if item["skill"] == "Spring Boot"
        )

        self.assertIn(
            "Dependency Injection",
            spring_recommendation["topics"]
        )

    def test_data_analyst_recommendations(self):

        result = analyze_skill_gap(
            ["Excel"],
            "Excel Power BI Tableau"
        )

        self.assertEqual(
            result["match_percentage"],
            33.33
        )

        power_bi_recommendation = next(
            item for item in result["learning_recommendations"]
            if item["skill"] == "Power BI"
        )

        self.assertIn(
            "DAX",
            power_bi_recommendation["topics"]
        )


class SkillGapAnalysisAPITests(APITestCase):

    def setUp(self):

        self.user = User.objects.create_user(
            username="crestline_test",
            email="crestline_test@example.com",
            password="TestPassword@123"
        )

        self.other_user = User.objects.create_user(
            username="another_test",
            email="another_test@example.com",
            password="TestPassword@123"
        )

        self.client.force_authenticate(user=self.user)

        self.resume = Resume.objects.create(
            user=self.user,
            title="Developer Resume",
            file="resumes/test_resume.pdf",
            extracted_text="Python Django MySQL Git",
            extracted_skills=[
                "Python",
                "Django",
                "MySQL",
                "Git"
            ]
        )

        self.url = "/api/resumes/skill-gap/"

    def test_external_job_analysis(self):

        response = self.client.post(
            self.url,
            {
                "resume_id": self.resume.id,
                "target_title": "Python Developer",
                "job_description": (
                    "Python Django PostgreSQL React Git"
                )
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(
            float(response.data["match_percentage"]),
            60.00
        )

        self.assertEqual(
            SkillGapAnalysis.objects.count(),
            1
        )

    def test_internal_job_analysis(self):

        job = Job.objects.create(
            source="adzuna",
            external_id="test-job-001",
            title="Java Developer",
            company_name="Test Company",
            description="Java Spring Boot Hibernate",
            apply_url="https://example.com/apply"
        )

        response = self.client.post(
            self.url,
            {
                "resume_id": self.resume.id,
                "job_id": job.id
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(
            response.data["target_title"],
            "Java Developer"
        )

    def test_cannot_analyze_another_users_resume(self):

        other_resume = Resume.objects.create(
            user=self.other_user,
            title="Other Resume",
            file="resumes/other_resume.pdf",
            extracted_skills=["Java"]
        )

        response = self.client.post(
            self.url,
            {
                "resume_id": other_resume.id,
                "job_description": "Java Spring Boot"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            SkillGapAnalysis.objects.count(),
            0
        )

    def test_analysis_history_is_user_specific(self):

        SkillGapAnalysis.objects.create(
            user=self.other_user,
            resume=Resume.objects.create(
                user=self.other_user,
                title="Other Resume",
                file="resumes/other.pdf",
                extracted_skills=["Java"]
            ),
            target_title="Java Developer",
            job_description="Java Spring Boot",
            required_skills=["Java", "Spring Boot"],
            matched_skills=["Java"],
            missing_skills=["Spring Boot"],
            additional_skills=[],
            match_percentage=50,
            learning_recommendations=[]
        )

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(len(response.data), 0)
