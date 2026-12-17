from django.test import SimpleTestCase

from resumes.matching import (
    PREFERRED_WEIGHT,
    TITLE_WEIGHT,
    score_match,
    weigh_job_skills,
)


def score(resume_skills, title, description="", job_level="not_specified",
          candidate_level="fresher", source=""):
    return score_match(
        resume_skills, title, description, job_level, candidate_level, source
    )


def names(items):
    return [item["skill"] for item in items]


class WeightTests(SimpleTestCase):

    def test_title_skills_weigh_more_than_body_skills(self):
        weights = weigh_job_skills("Django Developer", "Experience with Git.")

        self.assertEqual(weights["Django"], TITLE_WEIGHT)
        self.assertEqual(weights["Git"], 1.0)

    def test_preferred_skills_weigh_less(self):
        weights = weigh_job_skills(
            "Backend Developer",
            "You know Python and SQL. Docker is a plus. Knowledge of AWS is preferred.",
        )

        self.assertEqual(weights["Python"], 1.0)
        self.assertEqual(weights["Docker"], PREFERRED_WEIGHT)
        self.assertEqual(weights["AWS"], PREFERRED_WEIGHT)

    def test_skill_in_required_and_preferred_sentences_is_required(self):
        weights = weigh_job_skills(
            "Developer", "Python is required. Python is a plus too."
        )

        self.assertEqual(weights["Python"], 1.0)

    def test_no_skills_gives_empty_weights(self):
        self.assertEqual(weigh_job_skills("Sales Manager", "Meet targets."), {})


class SkillsScoreTests(SimpleTestCase):

    def test_resume_with_every_job_skill_scores_full_skills(self):
        result = score(["Python", "Django", "Git"], "Python Developer", "Django and Git")

        self.assertEqual(result["skills_score"], 100.0)
        self.assertEqual(result["missing_skills"], [])

    def test_resume_with_no_job_skills_scores_zero(self):
        result = score(["Excel"], "Python Developer", "Django and Git")

        self.assertEqual(result["skills_score"], 0.0)

    def test_missing_a_title_skill_costs_more_than_missing_a_body_skill(self):
        description = "We use Git."
        has_title_skill = score(["Django"], "Django Developer", description)
        has_body_skill = score(["Git"], "Django Developer", description)

        self.assertGreater(
            has_title_skill["skills_score"], has_body_skill["skills_score"]
        )

    def test_drf_covers_django_python_and_rest_api(self):
        result = score(
            ["Django REST Framework"], "Python Developer", "Django and REST API"
        )

        self.assertEqual(result["skills_score"], 100.0)
        covered = {m["skill"]: m["covered_by"] for m in result["matched_skills"]}
        self.assertEqual(covered["Django"], "Django REST Framework")

    def test_mysql_covers_sql(self):
        result = score(["MySQL"], "Data Analyst", "Strong SQL skills")

        self.assertEqual(result["skills_score"], 100.0)

    def test_generic_sql_only_partly_covers_mysql(self):
        result = score(["SQL"], "Support Engineer", "MySQL experience")

        self.assertEqual(names(result["similar_skills"]), ["MySQL"])
        self.assertEqual(result["skills_score"], 50.0)

    def test_close_alternative_gets_half_credit(self):
        result = score(["PostgreSQL"], "Developer", "MySQL required")

        self.assertEqual(result["similar_skills"][0]["similar_to"], "PostgreSQL")
        self.assertEqual(result["skills_score"], 50.0)

    def test_unrelated_skill_gets_no_credit(self):
        result = score(["Photoshop"], "Developer", "MySQL required")

        self.assertEqual(result["skills_score"], 0.0)
        self.assertEqual(names(result["missing_skills"]), ["MySQL"])

    def test_additional_skills_are_listed(self):
        result = score(["Python", "React"], "Python Developer", "")

        self.assertEqual(result["additional_skills"], ["React"])


class ExperienceAndOverallTests(SimpleTestCase):

    def test_overall_combines_skills_and_experience(self):
        result = score(
            ["Python"], "Python Developer", "", job_level="mid",
            candidate_level="fresher",
        )

        # 100 * 0.8 + 50 * 0.2
        self.assertEqual(result["score"], 90.0)

    def test_unknown_job_level_uses_skills_only(self):
        result = score(["Python"], "Python Developer", "", job_level="not_specified")

        self.assertIsNone(result["experience_score"])
        self.assertEqual(result["score"], result["skills_score"])

    def test_senior_job_lowers_score_for_a_fresher(self):
        junior = score(["Python"], "Python Developer", "", "entry")
        senior = score(["Python"], "Python Developer", "", "senior")

        self.assertGreater(junior["score"], senior["score"])

    def test_invalid_candidate_level_is_rejected(self):
        with self.assertRaises(ValueError):
            score(["Python"], "Python Developer", "", candidate_level="wizard")

    def test_no_skills_in_job_gives_no_score_not_zero(self):
        result = score(["Python"], "Sales Executive", "Meet monthly targets.")

        self.assertIsNone(result["score"])
        self.assertEqual(result["confidence"], "none")

    def test_score_is_always_between_0_and_100(self):
        for resume in ([], ["Python"], ["Python", "Django", "Git", "SQL"]):
            result = score(resume, "Python Developer", "Django SQL Git Docker AWS")
            self.assertGreaterEqual(result["score"], 0)
            self.assertLessEqual(result["score"], 100)

    def test_scoring_is_deterministic(self):
        first = score(["Python"], "Python Developer", "Django SQL")
        second = score(["Python"], "Python Developer", "Django SQL")

        self.assertEqual(first, second)

    def test_confidence_levels(self):
        self.assertEqual(score([], "Developer", "Python").get("confidence"), "low")
        self.assertEqual(
            score([], "Developer", "Python Django Git").get("confidence"), "medium"
        )
        self.assertEqual(
            score([], "Developer", "Python Django Git SQL Docker AWS").get("confidence"),
            "high",
        )

    def test_preview_flag_is_set_for_provider_jobs(self):
        self.assertTrue(score([], "Developer", "Python", source="jooble")["based_on_preview"])
        self.assertFalse(score([], "Developer", "Python", source="manual")["based_on_preview"])

    def test_disclaimer_and_method_are_returned(self):
        result = score([], "Developer", "Python")

        self.assertIn("estimate", result["disclaimer"].lower())
        self.assertIn("80%", result["method"])


class RecommendationTests(SimpleTestCase):

    def test_recommendations_follow_priority(self):
        result = score([], "Docker Engineer", "Git is needed. AWS is a plus.")

        priorities = [item["priority"] for item in result["recommendations"]]
        self.assertEqual(priorities, sorted(priorities, key=["High", "Medium", "Low"].index))
        self.assertEqual(result["recommendations"][0]["skill"], "Docker")

    def test_prerequisite_comes_before_the_skill_built_on_it(self):
        result = score([], "Django Developer", "Python experience.")

        order = names(result["recommendations"])
        self.assertLess(order.index("Python"), order.index("Django"))

    def test_recommendations_include_topics_and_project(self):
        result = score([], "Linux Support Engineer", "")

        item = result["recommendations"][0]
        self.assertEqual(item["skill"], "Linux")
        self.assertTrue(item["topics"])
        self.assertTrue(item["project"])


class SupportSkillTests(SimpleTestCase):

    def test_support_role_skills_are_detected(self):
        from resumes.skill_extraction import extract_skills

        found = extract_skills(
            "Debugging, root-cause identification, Jira tickets, Linux and Postman."
        )

        for skill in ("Debugging", "Root Cause Analysis", "Jira", "Linux", "Postman"):
            self.assertIn(skill, found)


class SupportSimilarityTests(SimpleTestCase):

    def test_troubleshooting_gets_partial_credit_for_technical_support(self):
        result = score(["Troubleshooting"], "Technical Support Engineer", "")

        self.assertEqual(names(result["similar_skills"]), ["Technical Support"])
        self.assertEqual(result["skills_score"], 50.0)
