from django.core.management.base import BaseCommand
from django.db import transaction

from assessments.models import Assessment, Question
from assessments.question_bank import prepared_assessments


class Command(BaseCommand):
    help = (
        "Load or update the practice-test question bank. Safe to run again: "
        "tests and questions are updated in place, and nobody's attempt "
        "history is deleted."
    )

    @transaction.atomic
    def handle(self, *args, **options):

        created_tests = 0
        updated_tests = 0
        questions_written = 0

        for definition, questions in prepared_assessments():

            assessment, created = Assessment.objects.update_or_create(
                title=definition["title"],
                defaults={
                    "description": definition["description"],
                    "skill": definition["skill"],
                    "category": definition["category"],
                    "difficulty": definition["difficulty"],
                    "duration_minutes": definition["duration_minutes"],
                    "is_active": True,
                },
            )

            created_tests += int(created)
            updated_tests += int(not created)

            for item in questions:
                Question.objects.update_or_create(
                    assessment=assessment,
                    order=item["order"],
                    defaults={
                        "question_text": item["text"],
                        "topic": item["topic"],
                        "difficulty": item["difficulty"],
                        "options": item["options"],
                        "correct_answer": item["correct_answer"],
                        "explanation": item["explanation"],
                        "points": 1,
                    },
                )
                questions_written += 1

            extra = assessment.questions.filter(
                order__gt=len(questions)
            ).count()

            if extra:
                self.stdout.write(self.style.WARNING(
                    f"{assessment.title}: {extra} extra question(s) not in "
                    "the bank were left untouched."
                ))

        self.stdout.write(self.style.SUCCESS(
            f"{created_tests} test(s) created, {updated_tests} updated, "
            f"{questions_written} questions loaded."
        ))
